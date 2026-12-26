import json,sys,collections
old=json.load(open('/workspace/transit/build3/app-data.json'))
new=json.load(open(sys.argv[1]))
print("old keys",len(old),"new keys",len(new))
ko=set(old); kn=set(new)
print("removed",len(ko-kn),"added",len(kn-ko))
for k in list(ko-kn)[:5]: print("  -",k)
for k in list(kn-ko)[:5]: print("  +",k)
diffkeys=[k for k in (ko&kn) if old[k]!=new[k]]
print("keys whose value differs:",len(diffkeys))
for k in diffkeys[:10]:
    print("  ~",k,"\n    old:",json.dumps(old[k],ensure_ascii=False)[:300],"\n    new:",json.dumps(new[k],ensure_ascii=False)[:300])
# field-by-field on a sample key
if ko&kn:
    k=sorted(ko&kn)[0]
    o,n=old[k],new[k]
    if isinstance(o,dict):
        for f in sorted(set(o)|set(n)):
            print("   field",f,"same" if o.get(f)==n.get(f) else "DIFF",json.dumps(o.get(f),ensure_ascii=False)[:80],"|",json.dumps(n.get(f),ensure_ascii=False)[:80])
    elif isinstance(o,list):
        print("   sample list lens",len(o),len(n),"equal",o==n)
