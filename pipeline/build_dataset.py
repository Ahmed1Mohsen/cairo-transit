"""Turn the raw harvest into app-data.json (the dataset the page is built from).

Input:  harvest/routes.json, harvest/stops_<routeId>.json, harvest/d_<routeId>_<date>.json
Output: app-data.json

Layout logic: a direction's station list is the stop sequence of its longest trip
(terminals have no departure, so the far terminal is appended from the opposite
direction's origin). Stops served only by a branch are ordered from the longest
trip of the main direction that serves them, and shown as a branch in the app.
"""
import json, collections, os
from datetime import datetime, timezone, timedelta


def _today():
    return datetime.now(timezone(timedelta(hours=2))).strftime("%Y-%m-%d")

DAYS = [("weekday", "2026-12-27", "أيام الأسبوع"),
        ("friday", "2026-12-25", "الجمعة"),
        ("saturday", "2026-12-26", "السبت")]
if os.environ.get("TRANSIT_DAYS"):
    DAYS = [tuple(x) for x in json.loads(os.environ["TRANSIT_DAYS"])]
HARVEST = os.environ.get("TRANSIT_HARVEST", "harvest")
APP_DATA = os.environ.get("TRANSIT_APP_DATA", "app-data.json")
LINE_AR = {"LRT-14": "قطار العاصمة", "L3-57": "الخط الأخضر الثالث"}
AR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stop_names_ar.json")))

routes = {r["routeId"]: r for r in json.load(open(f"{HARVEST}/routes.json"))}
stops = {}
for rid in routes:
    for s in json.load(open(f"{HARVEST}/stops_{rid}.json")):
        if s["stopId"].startswith("place_"):
            continue
        stops[s["stopId"]] = {"id": s["stopId"], "en": s["stopName"],
                              "ar": AR.get(s["stopId"], s["stopName"]),
                              "city": s.get("city", ""),
                              "lat": s["stopLat"], "lon": s["stopLon"]}

times = {}
for label, date, _ in DAYS:
    times[label] = {}
    for rid in routes:
        path = f"{HARVEST}/d_{rid}_{date}.json"
        if not os.path.exists(path):
            # a day the feed no longer serves is carried from the last good
            # timetable by refresh.py, not rebuilt here
            continue
        d = json.load(open(path))
        t = collections.defaultdict(lambda: collections.defaultdict(list))
        for sid, v in d.items():
            for x in v["departures"]:
                t[sid][str(x["direction"])].append({"t": x["departureTime"], "h": x["headsign"]})
        for sid in t:
            for dn in t[sid]:
                t[sid][dn].sort(key=lambda z: z["t"])
        times[label][rid] = {sid: dict(dirs) for sid, dirs in t.items()}

layout = {}
for rid in routes:
    d = json.load(open(f"{HARVEST}/d_{rid}_{DAYS[0][1]}.json"))
    trips = collections.defaultdict(dict)
    for sid, v in d.items():
        for x in v["departures"]:
            trips[x["tripId"]][sid] = (x["departureTime"], str(x["direction"]))
    seqs = {}
    for dn in ["0", "1"]:
        ts = [t for t in trips.values() if any(v[1] == dn for v in t.values())]
        spine = max(ts, key=len)
        seqs[dn] = [sid for sid, _ in sorted(spine.items(), key=lambda kv: kv[1][0])]
    main = list(seqs["0"])
    if seqs["1"][0] not in main:
        main.append(seqs["1"][0])
    tw = times["weekday"][rid]
    b0 = set(s for s in tw if "0" in tw[s] and s not in main)
    b1 = set(s for s in tw if "1" in tw[s] and s not in main)
    cand = [t for t in trips.values() if any(s in b0 and v[1] == "0" for s, v in t.items())]
    if cand:
        best = max(cand, key=len)
        seq = [sid for sid, _ in sorted(best.items(), key=lambda kv: kv[1][0])]
        branch0 = [s for s in seq if s in b0]
    else:
        branch0 = []
    for s in sorted(b1 - b0):
        if s not in branch0:
            branch0.append(s)
    layout[rid] = {"main": main, "branch": {"0": branch0, "1": list(reversed(branch0))}}

data = {
    "meta": {
        # pulled = the date the timetable content was last pulled (carried forward on no-change checks)
        "pulled": os.environ.get("TRANSIT_PULLED") or _today(),
        # checked = the date of the latest full check (moves every daily run)
        "checked": os.environ.get("TRANSIT_CHECKED") or _today(),
        "source": "orchestra-api.ratpdev.com (Mobility Cairo / RATP Dev)",
        "sourcePage": "https://www.mobilitycairo.com/en/travel-information/lines",
        "days": {label: dlabel for label, _, dlabel in DAYS},
        "dateMap": {label: date for label, date, _ in DAYS},
    },
    "lines": [{"id": rid, "code": r["routeShortName"], "nameEn": r["routeLongName"],
               "nameAr": LINE_AR[rid], "color": "#" + r["routeColor"],
               "directions": {str(x["directionId"]): x["directionName"] for x in r["directions"]}}
              for rid, r in routes.items()],
    "stops": stops,
    "layout": layout,
    "times": times,
}
json.dump(data, open(APP_DATA, "w"), ensure_ascii=False)
print(APP_DATA, len(open(APP_DATA, "rb").read()), "bytes")
