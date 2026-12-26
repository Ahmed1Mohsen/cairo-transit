"""Corrected harvest: page until the day is exhausted.

The API caps one response at timesCount departures per (direction, headsign)
group but still appends that group's remaining short-turn trips, so a page's
last row is not the end of service. Resume at the earliest last-time among the
groups that hit the cap, dedupe by tripId, and stop only when a page adds
nothing new.
"""
import json, time, urllib.parse, urllib.request, os, re, sys, collections

BASE = "https://orchestra-api.ratpdev.com/v3"
OUT = os.environ.get("TRANSIT_OUT", "/workspace/transit/harvest3")
TC = 50
DATES = [("weekday", "2026-12-27"), ("friday", "2026-12-25"), ("saturday", "2026-12-26")]
# the scheduled refresh passes the dates it worked out in TRANSIT_DATES
if os.environ.get("TRANSIT_DATES"):
    DATES = [tuple(x) for x in json.loads(os.environ["TRANSIT_DATES"])]
ORDER = ["LRT-14", "L3-57"]
stats = {"req": 0, "err": 0, "r429": 0}

def get(params):
    url = BASE + "/next-departures?" + urllib.parse.urlencode(params)
    for a in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                stats["req"] += 1
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            stats["err"] += 1
            if e.code == 429:
                stats["r429"] += 1
                m = re.search(r"Retry after (\d+)", body)
                time.sleep(int(m.group(1)) if m else 10)
                continue
            if e.code == 422:
                return {"__err": 422}
            time.sleep(1.5)
        except Exception:
            stats["err"] += 1
            time.sleep(1.5)
    return {"__err": "fail"}

def add_min(t, m):
    h, mi = t.split(":")[:2]
    tot = int(h) * 60 + int(mi) + m
    return f"{(tot // 60) % 24:02d}:{tot % 60:02d}"

def harvest_stop(rid, date, stop):
    seen = {}
    statuses = None
    reqs = 0
    at = "04:50"
    for i in range(16):
        j = get({"networkId": "cairo", "routeId": rid, "stopId": stop,
                 "atDate": date, "atTime": at, "timesCount": TC})
        reqs += 1
        time.sleep(0.3)
        if "__err" in j:
            return {"departures": list(seen.values()), "statuses": statuses, "err": j, "reqs": reqs}
        statuses = j.get("routeStatuses", statuses)
        deps = j.get("departures") or []
        if not deps:
            break
        groups = collections.defaultdict(list)
        added = 0
        for d in deps:
            groups[(d["direction"], d["headsign"])].append(d)
            k = (d["tripId"], d["stopId"], d["direction"])
            if k not in seen:
                seen[k] = d
                added += 1
        capped = [max(x["departureTime"] for x in lst) for lst in groups.values() if len(lst) >= TC]
        if not capped:
            break                      # every group is complete for the day
        nxt = min(capped)              # earliest point any capped group stopped
        if added == 0:
            nxt = add_min(nxt, 1)      # nothing new, step past it
        if nxt <= at:
            nxt = add_min(at, 1)
        at = nxt
    return {"departures": list(seen.values()), "statuses": statuses, "err": None, "reqs": reqs}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 100
    done = False
    for rid in ORDER:
        stops = [x for x in json.load(open(f"{OUT}/stops_{rid}.json")) if not x["stopId"].startswith("place_")]
        for label, date in DATES:
            fn = f"{OUT}/d_{rid}_{date}.json"
            if os.path.exists(fn):
                continue
            if time.time() - t0 > budget:
                print("budget stop"); done = True; break
            jl = f"{OUT}/j_{rid}_{date}.jsonl"
            res = {}
            if os.path.exists(jl):
                for line in open(jl):
                    o = json.loads(line); res[o["stop"]] = o["data"]
            for s in stops:
                if s["stopId"] in res:
                    continue
                if time.time() - t0 > budget:
                    break
                d = harvest_stop(rid, date, s["stopId"])
                res[s["stopId"]] = d
                with open(jl, "a") as fh:
                    fh.write(json.dumps({"stop": s["stopId"], "data": d}) + "\n")
            if len(res) == len(stops):
                errs = {k: v.get("err") for k, v in res.items() if v.get("err")}
                if errs:
                    print(f"ERROR {rid} {date}: {len(errs)} of {len(stops)} stops returned an API error, "
                          f"e.g. {list(errs.items())[:2]}. Refusing to write {fn} - an empty day is not a timetable.",
                          flush=True)
                    raise SystemExit(3)
                json.dump(res, open(fn, "w"), ensure_ascii=False)
                os.remove(jl)
                print(f"done {rid} {date} deps={sum(len(v['departures']) for v in res.values())} t={time.time()-t0:.0f}s req={stats['req']} err={stats['err']} 429={stats['r429']}", flush=True)
            else:
                print(f"partial {rid} {date} stops={len(res)}/{len(stops)}", flush=True)
        if done:
            break
    print("stats", stats)
