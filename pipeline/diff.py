import json, sys
def key(d):
    return {(day, line, sid, dn, x["t"], x["h"])
            for day, lines in d["times"].items()
            for line, stops in lines.items()
            for sid, dirs in stops.items()
            for dn, lst in dirs.items()
            for x in lst}
old = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "/downloads/transit-handover/transit-handover/data/app-data.json"))
new = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "/workspace/transit/build2/app-data.json"))
o, n = key(old), key(new)
print("keys old/new:", len(o), len(n))
print("removed:", len(o - n), "added:", len(n - o))
for x in sorted(o - n)[:30]: print("  -", x)
for x in sorted(n - o)[:30]: print("  +", x)
for k in ("layout", "stops", "lines"):
    print(f"{k} equal:", old[k] == new[k])
