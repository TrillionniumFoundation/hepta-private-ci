from pathlib import Path
from statistics import median
import json

HERE = Path(__file__).resolve().parent


def rows(timing,key,begin=1,end=17):
    selected = timing["rows"][key][begin:end]
    events = [q for panel in timing["waits"][key][begin:end] for q in panel]
    wall = [v[2] for v in events]
    cpu = [v[3] for v in events]
    unit = lambda x: round(x/1e6,4) if x is not None else None
    middle = lambda seq: unit(median(seq)) if seq else None
    stages = {f:middle([row[j] for row in selected]) if f!="instrumentation"
              else median([row[j] for row in selected]) for j,f in enumerate(timing["fields"])}
    return dict(calls=len(events),append=sum(v[1] for v in events),
                later=sum(max(0,v[1]-1) for v in events),
                wait_ms=middle(wall),max_ms=unit(max(wall)) if wall else None,
                cpu_ms=middle(cpu),root=sum(v[0]%8==0 for v in events),stage_ms=stages)


def paired(timing,key):
    first,second = [timing["waits"][key+"_"+v][1:] for v in ("deferred","early")]
    savings = [(a[2]-b[2])/1e6 for p,q in zip(first,second,strict=True)
               for a,b in zip(p,q,strict=True)]
    return dict(faster=sum(v>0 for v in savings),n=len(savings),sum_ms=sum(savings),
                median_ms=median(savings),min_ms=min(savings),max_ms=max(savings))


def report():
    for f in ("time.json","time_repeat.json"):
        data = json.loads((HERE/f).read_bytes())
        kids = 0
        for role in ("original","exchanged"):
            section = data[role]
            for k,values in section["rows"].items():
                print(f,role,k,rows(section,k))
                print("prior",rows(section,k,0,1))
                kids += sum(v[7] for v in values)
            for k in ("gate","rolling2","learn2"):
                print("paired",k,paired(section,k))
        a,b = data["total"]
        print("wall, parent CPU, worker CPU and sum CPU in s",a/1e9,b/1e9,kids/1e9,(b+kids)/1e9)


if __name__=="__main__":
    report()
