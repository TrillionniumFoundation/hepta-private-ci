"""Build public outcome sufficient statistics for a post-hoc permutation diagnostic."""
from collections import Counter
import json
from pathlib import Path
import sys

from lineage_rule import predict
from lineage_source import GEN,check,digest,wire
from metro_mix import SUPPORT,ZERO,advance,distribute,mass
from nyc_update import session
from reg47_score import readlock
from reg47_source import SITES,records,events


def run(ab,c,mask,lock,scores):
    spot={(r["site"],r["g"]):r for r in json.loads(scores.read_bytes())}
    info,items=readlock(lock)
    l=[]
    for s in SITES:
        past=prev=ZERO
        for g in GEN:
            sample=records(ab,mask,s,g,c)
            phase,_=events(sample,False,False,True)
            r=items["full",s,g]
            data={k:phase[k] for k in "AB"}
            check(digest(data)==r["ab"])
            model,groups,item=session(data)
            used=item["used"].tolist()
            check(not item["empty"] and digest(used)==r["audit"]["actions"])
            now=distribute(past,mass)
            check(digest(now)==r["audit"]["mass"])
            if g>1:
                count=Counter(x for v in phase["C"] for x in v)
                rows=[[count[k+(0,)],count[k+(1,)],*predict(model,k)] for k in SUPPORT]
                q=spot[s,g]
                check(sum(n+m for n,m,*_ in rows)==q["n"])
                hashes=[q["loss"][k] for k in ("new","reset","previous","shuffle","pure")]
                l.append([used,now,list(distribute(prev,mass)),rows,hashes])
            prev,past=past,advance(past,item)
            check(digest(past)==r["audit"]["exit"])
    check(len(l)==18)
    return dict(cases=l)


if __name__=="__main__":
    import base64,zlib
    raw=wire(run(*map(Path,sys.argv[1:])))
    sys.stdout.buffer.write(wire(dict(payload=base64.b64encode(zlib.compress(raw,9)).decode(),
                                      size=len(raw),digest=digest(json.loads(raw)))))
