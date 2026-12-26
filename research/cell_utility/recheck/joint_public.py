"""Use the pinned public inverse to verify every session and each aggregate."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from .hedge import load,PINS,need

HASH="490e21de5d243b33371556409008c738cf820f905e028d736a178c8d16b0785a"


def audit(mod,folder,report):
    n=0
    for domain,ids in PINS.items():
        keys=[]
        for split,oid in zip(("development","test"),ids,strict=True):
            r=report[domain][split]
            rows=load(folder,oid)["summary"]
            nodes=set(map(int,rows[0]["nodes"]))
            s=mod.Space(i for i in nodes if 2*i in nodes)
            need(len(s.trees)==r["trees"])
            all_tables=[s.grades(v["items"]) for v in rows]
            total=tuple(map(sum,zip(*all_tables,strict=True)))
            per=[s.coefficients(u) for u in (total,*all_tables)]
            check=[(k,*(v.get(k,0) for v in per)) for k in sorted(set().union(*per))]
            need(check==[(tuple(group),*z) for group,*z in r["coefficients"]])
            freq=Counter()
            used=set()
            for row in rows:
                for m,count in row["items"]:
                    f=s.coefficients(s.grades([(m,1)]))
                    freq[str(max(map(len,f),default=0))]+=count
                    used.update(f.keys())
            n+=sum(freq.values())
            need(dict(freq)==r["by_order"])
            need(used==set().union(*per))
            keys.append(used)
            w=s.witness(total)
            need(list(w["maxima"])==r["widest"]["group"] and
                 [w["even"],w["odd"]]==r["widest"]["scores"])
        need(sorted(set(per[0])-keys[0]-{()})==list(map(tuple,report[domain]["missing_totals"])))
    return n


if __name__=="__main__":
    p=Path(sys.argv[1])
    need(p.name=="route_moments.py" and sha256(p.read_bytes()).hexdigest()==HASH)
    sys.path.insert(0,str(p.resolve().parent))
    import route_moments as mod
    need(Path(mod.__file__).resolve()==p.resolve())
    print(audit(mod,Path(sys.argv[2]),json.loads(Path(__file__).with_name("joint_counts.json").read_bytes())))
