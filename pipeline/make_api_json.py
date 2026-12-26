"""app-data.json -> src/timetable.json, the timetable the app and the API serve.

Same packing as make_data_ts.py (each stop/direction becomes a string of
"minutesFromMidnight:headsignIndex" pairs) but written as plain JSON, so the
build imports it and the site can serve it at api/timetable.json.
Usage: python3 make_api_json.py <out.json> [app-data.json]
"""
import json, sys

src = sys.argv[2] if len(sys.argv) > 2 else "app-data.json"
out_path = sys.argv[1] if len(sys.argv) > 1 else "../src/timetable.json"

d = json.load(open(src))
times = d["times"]
heads = {}
for line in times["weekday"]:
    hs = []
    for day in times:
        for sid, dirs in times[day][line].items():
            for dn, lst in dirs.items():
                for x in lst:
                    if x["h"] not in hs:
                        hs.append(x["h"])
    heads[line] = hs

compact = {}
for day in times:
    compact[day] = {}
    for line in times[day]:
        idx = {h: i for i, h in enumerate(heads[line])}
        compact[day][line] = {}
        for sid, dirs in times[day][line].items():
            compact[day][line][sid] = {
                dn: ",".join(f"{int(x['t'][:2]) * 60 + int(x['t'][3:5])}:{idx[x['h']]}" for x in lst)
                for dn, lst in dirs.items()
            }

out = {"meta": d["meta"], "lines": d["lines"], "stops": d["stops"],
       "layout": d["layout"], "times": compact, "heads": heads}
with open(out_path, "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
print(out_path, len(open(out_path, "rb").read()), "bytes")
