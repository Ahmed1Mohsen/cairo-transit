#!/usr/bin/env python3
"""One scheduled refresh: harvest -> build -> pack -> src/timetable.json.

Runs on GitHub Actions on a cron (see .github/workflows/refresh.yml). It works
out the three sample dates itself, harvests them, and only writes the timetable
when every day it harvested came back whole.

Rules carried over from docs/RUNBOOK.md:
  * the operator refuses an atTime in the past for today, so every sample date
    is at least one day out;
  * the feed only publishes a limited window of dates (it refused 2027-01-01
    with HTTP 422 on 2026-12-26). A date the feed will not serve is carried
    from the last good timetable instead of being re-harvested, and if the
    weekday itself cannot be served the run fails loudly;
  * pulled (the data date) only moves when the timetable actually changes,
    checked (the check date) moves on every run.

Test the build half without 600 API calls:
  TRANSIT_OFFLINE_HARVEST=pipeline/sample-harvest python3 pipeline/refresh.py
"""
import hashlib, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "work")
HARVEST = os.path.join(OUT, "harvest")
APP_DATA = os.path.join(OUT, "app-data.json")
TARGET = os.path.join(ROOT, "src", "timetable.json")
OFFLINE = os.environ.get("TRANSIT_OFFLINE_HARVEST")
# routes.json and stops_<route>.json describe the network, not a day. They are
# committed with the source and seeded into each run's harvest folder: the run
# only ever re-fetches departures.
SEED = os.path.join(HERE, "sample-harvest")
# one line per check, committed whether or not the timetable moved
HISTORY = os.path.join(ROOT, "TIMETABLE_HISTORY.md")
HISTORY_HEADER = """# Timetable history

One line per scheduled check of the operator's feed, oldest first, appended by
`pipeline/refresh.py` and committed by `.github/workflows/refresh.yml`.

- **checked**: the date the check ran.
- **data date**: the date the timetable content was last pulled (`meta.pulled`).
- **hash**: sha256 of the timetable payload (times, layout, stops, lines,
  headsigns) with the check dates stripped, so it changes only when the
  timetable itself does.
- **LRT / GL3**: departures in the weekday / Friday / Saturday sample, in that
  order.
- **what changed**: compared with the previous line.

| checked | data date | hash | LRT wd/fri/sat | GL3 wd/fri/sat | what changed |
| --- | --- | --- | --- | --- | --- |
"""

BASE = "https://orchestra-api.ratpdev.com/v3"
LABELS = [("weekday", "أيام الأسبوع"), ("friday", "الجمعة"), ("saturday", "السبت")]

# A whole day for these two lines, from every run since 2026-12-19.
FLOORS = {"L3-57": 8000, "LRT-14": 700}
# How far ahead to look for a served date of each kind.
LOOKAHEAD_DAYS = 21


def today_cairo():
    # TRANSIT_TODAY is for testing the date logic (e.g. against a 2027 date);
    # the workflow never sets it.
    override = os.environ.get("TRANSIT_TODAY")
    if override:
        return date.fromisoformat(override)
    return datetime.now(timezone(timedelta(hours=2))).date()


def label_of(d):
    if d.weekday() == 4:
        return "friday"
    if d.weekday() == 5:
        return "saturday"
    return "weekday"


def probe_stop():
    for rid in ("LRT-14", "L3-57"):
        for base in (HARVEST, os.path.join(HERE, "sample-harvest")):
            p = os.path.join(base, f"stops_{rid}.json")
            if os.path.exists(p):
                stops = [x for x in json.load(open(p)) if not x["stopId"].startswith("place_")]
                if stops:
                    return rid, stops[0]["stopId"]
    raise SystemExit("no stops_*.json to probe the feed with")


def served(rid, stop, d):
    """Does the feed publish a timetable for this date?

    It says no two ways: HTTP 422 (until 2026-12-26) and HTTP 200 with an empty
    departures list (from 2026-12-26, for every date past the published window).
    Only a 200 that actually carries departures counts as served.
    """
    q = urllib.parse.urlencode({"networkId": "cairo", "routeId": rid, "stopId": stop,
                                "atDate": d.isoformat(), "atTime": "04:50", "timesCount": 1})
    req = urllib.request.Request(BASE + "/next-departures?" + q, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                body = json.loads(r.read().decode())
                return bool(body.get("departures"))
        except urllib.error.HTTPError as e:
            if e.code == 422:
                return False
            # the feed throttles bursts with 429 and a Retry-After
            wait = int(e.headers.get("Retry-After") or 0) or 2 + attempt * 3
            time.sleep(min(wait, 30))
        except Exception:
            time.sleep(2 + attempt * 3)
    raise SystemExit(f"could not reach the operator API to check {d} after 6 attempts")


def pick_dates(today, rid, stop):
    """Next served weekday / Friday / Saturday, each at least a day out."""
    picked, missing = {}, []
    for label, _ in LABELS:
        d = today + timedelta(days=1)
        for _ in range(LOOKAHEAD_DAYS):
            if label_of(d) == label:
                if served(rid, stop, d):
                    picked[label] = d
                    break
                time.sleep(0.4)          # do not burst the operator's API
            d += timedelta(days=1)
        else:
            missing.append(label)
    return picked, missing


def _count(v):
    """A departure count, for both shapes times comes in: a list of {t,h} (from
    app-data.json) or the packed "minutes:headsign,..." string (from the file
    the site serves)."""
    if isinstance(v, str):
        return 0 if not v else v.count(",") + 1
    return len(v)


def decode(times, heads):
    """Normalise either shape to {(day, line, stop, dir): [(minutes, headsign), ...]}.

    `times` is a list of {"t", "h"} in app-data.json and a packed
    "minutes:headsignIndex" string in the file the site serves.
    """
    out = {}
    for day, per_line in times.items():
        for rid, per_stop in per_line.items():
            for sid, dirs in per_stop.items():
                for dn, v in dirs.items():
                    if isinstance(v, str):
                        pairs = [(int(a), heads[rid][int(b)])
                                 for a, b in (x.split(":") for x in v.split(","))] if v else []
                    else:
                        pairs = [(int(x["t"][:2]) * 60 + int(x["t"][3:5]), x["h"]) for x in v]
                    out[(day, rid, sid, dn)] = pairs
    return out


def unpack_day(packed, label):
    """One day of the packed timetable, back in app-data.json's shape."""
    out = {}
    for (_day, rid, sid, dn), pairs in decode({label: packed["times"][label]},
                                              packed["heads"]).items():
        out.setdefault(rid, {}).setdefault(sid, {})[dn] = [
            {"t": f"{m // 60:02d}:{m % 60:02d}", "h": h} for m, h in pairs]
    return out


def payload_hash(packed):
    """sha256 of the timetable itself, with the check dates left out."""
    body = {k: packed.get(k) for k in ("times", "layout", "stops", "lines", "heads")}
    blob = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _per_day(totals_map, rid):
    return "/".join(str(totals_map.get(f"{d}/{rid}", 0)) for d in ("weekday", "friday", "saturday"))


def history_row(checked, pulled, digest, totals_map, note):
    return (f"| {checked} | {pulled} | `{digest[:8]}` | {_per_day(totals_map, 'LRT-14')} "
            f"| {_per_day(totals_map, 'L3-57')} | {note} |")


def change_note(previous, packed, totals_map):
    """What actually moved, in one cell."""
    if not previous:
        return "first record"
    before = totals(previous["times"])
    parts = []
    moved = [f"{rid} {day} {totals_map.get(k, 0) - before.get(k, 0):+d}"
             for day in ("weekday", "friday", "saturday")
             for rid in ("LRT-14", "L3-57")
             for k in (f"{day}/{rid}",) if totals_map.get(k, 0) != before.get(k, 0)]
    if moved:
        parts.append(", ".join(moved))

    def names(stops, ids):
        return ", ".join(stops[i]["ar"] for i in ids[:3])

    new_stops = sorted(set(packed["stops"]) - set(previous["stops"]))
    gone_stops = sorted(set(previous["stops"]) - set(packed["stops"]))
    if new_stops:
        parts.append(f"stops +{len(new_stops)} ({names(packed['stops'], new_stops)})")
    if gone_stops:
        parts.append(f"stops -{len(gone_stops)} ({names(previous['stops'], gone_stops)})")

    for rid in packed["heads"]:
        a, b = set(packed["heads"][rid]), set(previous["heads"].get(rid, []))
        if a - b:
            parts.append(f"{rid} headsigns +{len(a - b)} ({', '.join(sorted(a - b)[:2])})")
        if b - a:
            parts.append(f"{rid} headsigns -{len(b - a)} ({', '.join(sorted(b - a)[:2])})")

    return "**changed**: " + "; ".join(parts) if parts else "**changed** (encoding only)"


def append_history(checked, pulled, digest, totals_map, note):
    if not os.path.exists(HISTORY):
        with open(HISTORY, "w", encoding="utf-8") as fh:
            fh.write(HISTORY_HEADER)
    with open(HISTORY, "a", encoding="utf-8") as fh:
        fh.write(history_row(checked, pulled, digest, totals_map, note) + "\n")
    print(f"history: {note}")


def totals(times):
    return {f"{day}/{rid}": sum(_count(v) for dirs in per_stop.values() for v in dirs.values())
            for day, per_line in times.items()
            for rid, per_stop in per_line.items()}


def run(cmd, env=None, cwd=HERE):
    return subprocess.run(cmd, env=env, cwd=cwd).returncode


def main():
    today = today_cairo()
    os.makedirs(HARVEST, exist_ok=True)
    previous = json.load(open(TARGET)) if os.path.exists(TARGET) else None

    if OFFLINE:
        # Build from an existing harvest folder, using the dates it contains.
        src = os.path.abspath(os.path.join(ROOT, OFFLINE))
        dates = {}
        for fn in os.listdir(src):
            if fn.startswith("d_") and fn.endswith(".json"):
                d = date.fromisoformat(fn.rsplit("_", 1)[1][:-5])
                dates[label_of(d)] = d
        for fn in os.listdir(src):
            if fn.endswith(".json"):
                dst = os.path.join(HARVEST, fn)
                if not os.path.exists(dst):
                    with open(os.path.join(src, fn), "rb") as f, open(dst, "wb") as g:
                        g.write(f.read())
        picked, missing = dates, [l for l, _ in LABELS if l not in dates]
        print(f"offline build from {src}: {sorted((k, str(v)) for k, v in dates.items())}")
    else:
        rid, stop = probe_stop()
        picked, missing = pick_dates(today, rid, stop)
        print("served sample dates:", sorted((k, str(v)) for k, v in picked.items()),
              "carried:", missing)

    if not picked:
        # Nothing to sample. The feed is quiet past its published window, which
        # is normal at the turn of a timetable. Keep the last good timetable and
        # pass: a red run every morning would only say the same thing again.
        print(f"::warning::the operator feed published no date we can sample "
              f"(looked {LOOKAHEAD_DAYS} days ahead from {today}); "
              f"keeping the current timetable unchanged.")
        if previous:
            # the record matters most on the quiet days: it is how we see that
            # the operator has stopped republishing
            append_history(today.isoformat(), previous["meta"]["pulled"],
                           payload_hash(previous), totals(previous["times"]),
                           "no date sampled")
        return 0
    if "weekday" not in picked:
        print("::error::the feed serves no weekday we can sample, and the layout "
              "is built from one; not touching the timetable.")
        return 1
    carried = [l for l in missing if previous and l in previous["meta"]["dateMap"]]
    if len(carried) != len(missing):
        print(f"::error::no sample date for {missing} and nothing to carry it from.")
        return 1

    days = [(l, (picked.get(l) or date.fromisoformat(previous["meta"]["dateMap"][l])).isoformat(), ar)
            for l, ar in LABELS]

    env = dict(os.environ)
    env["TRANSIT_OUT"] = HARVEST
    env["TRANSIT_DATES"] = json.dumps([[l, d] for l, d, _ in days if l in picked])

    if not OFFLINE:
        seeded = 0
        for fn in sorted(os.listdir(SEED)):
            if fn == "routes.json" or fn.startswith("stops_"):
                dst = os.path.join(HARVEST, fn)
                if not os.path.exists(dst):
                    with open(os.path.join(SEED, fn), "rb") as f, open(dst, "wb") as g:
                        g.write(f.read())
                    seeded += 1
        print(f"seeded {seeded} network file(s) into {HARVEST}")
        if not any(fn.startswith("stops_") for fn in os.listdir(HARVEST)):
            print("::error::no stops_*.json to harvest from; the network map is missing.")
            return 1

        deadline = datetime.now() + timedelta(minutes=45)
        for attempt in range(12):
            rc = run([sys.executable, os.path.join(HERE, "fetch3.py"), "1200"], env=env)
            left = sorted({d for l, d, _ in days if l in picked
                           for rid in ("LRT-14", "L3-57")
                           if not os.path.exists(os.path.join(HARVEST, f"d_{rid}_{d}.json"))})
            if rc == 0 and not left:
                break
            if datetime.now() > deadline:
                print(f"::error::harvest did not finish; missing {left}")
                return 1
            print(f"resuming; still missing {left}", flush=True)

    env2 = dict(env)
    env2.update({"TRANSIT_HARVEST": HARVEST, "TRANSIT_APP_DATA": APP_DATA,
                 "TRANSIT_DAYS": json.dumps(days), "TRANSIT_CHECKED": today.isoformat()})
    env2.pop("TRANSIT_PULLED", None)
    if run([sys.executable, os.path.join(HERE, "build_dataset.py")], env=env2, cwd=OUT) != 0:
        print("::error::build_dataset.py failed")
        return 1

    fresh = json.load(open(APP_DATA))
    fresh["meta"]["dateMap"] = {l: d for l, d, _ in days}
    fresh["meta"]["days"] = {l: ar for l, ar in LABELS}
    for label in carried:
        # The feed will not serve this day, so keep the last good sample of it.
        # previous is the packed file, so decode it back to app-data's shape and
        # let the packer re-encode it with this run's heads.
        fresh["times"][label] = unpack_day(previous, label)
        fresh["meta"]["dateMap"][label] = previous["meta"]["dateMap"][label]

    json.dump(fresh, open(APP_DATA, "w"), ensure_ascii=False)

    # Pack first, then decide the dates: the comparison has to be against the
    # shape the site serves (packed strings), not app-data.json's lists.
    tmp = TARGET + ".new"
    run([sys.executable, os.path.join(HERE, "make_api_json.py"), tmp, APP_DATA], cwd=HERE)
    packed = json.load(open(tmp))
    new_totals = totals(packed["times"])
    old_totals = totals(previous["times"]) if previous else {}
    for key, n in new_totals.items():
        rid = key.split("/")[1]
        if n < FLOORS.get(rid, 1):
            os.remove(tmp)
            print(f"::error::{key} came back with {n} departures, under the floor of "
                  f"{FLOORS[rid]}. Refusing to publish a partial day.")
            return 1
        if old_totals.get(key) and n < old_totals[key] * 0.7:
            os.remove(tmp)
            print(f"::error::{key} fell from {old_totals[key]} to {n} departures. Not publishing.")
            return 1

    # Compare what the timetable says, not how it is encoded: a new headsign can
    # renumber the packed strings without changing a single departure.
    unchanged = bool(previous) and all(packed.get(k) == previous.get(k)
                                       for k in ("layout", "stops", "lines")) \
        and decode(packed["times"], packed["heads"]) == decode(previous["times"], previous["heads"])
    packed["meta"]["pulled"] = previous["meta"]["pulled"] if unchanged else today.isoformat()
    packed["meta"]["checked"] = today.isoformat()
    json.dump(packed, open(tmp, "w"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, TARGET)

    digest = payload_hash(packed)
    append_history(today.isoformat(), packed["meta"]["pulled"], digest, new_totals,
                   "unchanged" if unchanged else change_note(previous, packed, new_totals))

    print(f"timetable: {'unchanged' if unchanged else 'CHANGED'} · pulled {packed['meta']['pulled']}"
          f" · checked {today} · dates {packed['meta']['dateMap']} · hash {digest[:8]}")
    print("totals:", json.dumps(new_totals, sort_keys=True))
    if unchanged:
        print("::notice::no timetable change; only the checked date moved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Triggered by hand on 2026-12-27 because the scheduled run did not fire.
