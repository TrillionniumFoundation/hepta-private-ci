"""Static tests over all installed slot subsets, with two independent engines."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys
import argument_field as f
import argument_score as score
import hia_q38 as h

def check(x):
    if not x:
        raise ValueError("readout check")

def test(eng):
    a=date(2019,3,1)
    for k,v in [
      ("today","2019-03-01"),("thursday","2019-03-07"),("this Friday","2019-03-01"),
      ("coming Friday","2019-03-08"),("day after tomorrow","2019-03-03"),("next Monday","2019-03-04"),
      ("FebrUary 29th, 2020","2020-02-29"),("the 7th of March","2019-03-07"),("2019-02-29",None),
      ("someday",None),("February 29",None),("next week",None),("tomorrow","2019-03-02")]:
        check(f.day(k,a)==v)
    for k,v in [("00:00","00:00"),("12am","00:00"),("12:15 PM","12:15"),("1pm","13:00"),
                ("23:59","23:59"),("01:60",None),("24:00",None),("00pm",None),("7",None)]:
        check(f.clock(k)==v)
    passed=0
    accept=0
    for id,(s,m,fields,req) in enumerate(f.OLD):
        names=fields.split()
        for mask in range(1<<len(names)):
            args={k:"val"+str(i) for i,k in enumerate(names) if mask & (1<<i)}
            obj=dict(service=s,method=m,parameters=args)
            valid=set(names[:req])<=args.keys()
            for version in range(2):
                got=f.apply(obj,eng,version,False)
                if not version:
                    check(got==(obj if valid else None))
                else:
                    old,alt,_,_=score.REGISTRY[id]
                    check(old==s+"."+m)
                    if alt:
                        inv={b:a for a,b in score.RENAMES.get(old,{}).items()}
                        expected={inv.get(k,k):v for k,v in args.items()}
                        pair=tuple(alt.split("."))
                        ok=valid and expected.keys()<=score.ROUTES["dev"][pair] and "device" not in args
                        ref=dict(service=pair[0],method=pair[1],parameters=expected)
                        check(got==(ref if ok else None))
                    else:
                        check(got is None)
                passed+=1
                accept+=int(got is not None)
    return dict(accepted=accept,subsets=passed,engine=eng.backend,calls=eng.calls)

if __name__=="__main__":
    specs=Path(sys.argv[1])
    counts=score.schema_check(specs)
    for j,split in enumerate(("test","dev")):
        src=json.loads((specs/split/"schema.json").read_bytes())
        methods={(s["service_name"],i["name"]):i for s in src for i in s["intents"]}
        for row in (f.OLD,f.NEW)[j]:
            if row is None:
                continue
            s,m,keys,r=row
            check(score.ROUTES[split][(s,m)]==set(keys.split()))
            check(set(methods[s,m]["required_slots"])==set(keys.split()[:r]))
            if s in ("Weather_1","Restaurants_2"):
                check(methods[s,m]["optional_slots"]["date"]==f.ANCHOR.isoformat())
    report=dict(schemas=counts,suites=[test(e) for e in (h.CarryNative(),h.CarryAssembly())])
    weights=[[f.projection(k,v) for k in range(len(f.OLD))] for v in range(2)]
    report["coefficients_sha256"]=sha256(json.dumps(weights,separators=(",",":")).encode()).hexdigest()
    print(json.dumps(report,sort_keys=True,indent=2))
