"""Compute crossed component gains from every one of the nine assignments."""
import json
from math import fsum,isfinite

from memory_verify import SEEDS,KEYS,TAGS,digest,check,TRIAL,read,audit as initial

FACT = "101b0733278b6264a4c68fccd9ebb9c8ee862eba3b9d909950e78a152bcc8949"
PLAN = "63b15952131dc02d056592e81279f181d334bc6e"


def audit():
    initial()
    prev = read("memory_trial.json",TRIAL)
    prior = {(v["key"],v["seed"]):v for v in prev["rows"]}
    q = read("memory_factor.json",FACT)
    check(q["plan"]==PLAN and q["previous"]==TRIAL and q["error"]<1.e-12 and
          q["seeds"]==list(SEEDS) and q["arms"]==list(KEYS) and not q["settlement"])
    check(len(q["evidence"])==len(q["means"])==24 and set(dict(q["evidence"]))==set(q["means"]))
    for k,h in q["scripts"].items():
        check(digest(k)==h)
    result = {}
    for arm in KEYS:
        gaps = [[],[],[],[]]
        pooled = [[],[],[],[]]
        for group in TAGS:
            n = prev["groups"][group]["n"]
            per = q["pooled"][arm+"_"+group]
            for u in (1,2):
                for j in (0,1):
                    values = []
                    for s in SEEDS:
                        m = q["means"][arm+"_"+str(s)+"_"+group]
                        check(len(m)==9 and all(len(v)==2 and min(v)>0 for v in m))
                        r = prior[arm,s][group+"_mix"][j+2]
                        a,b,c = [m[i][j]-m[0][j] for i in (3*u,u,4*u)]
                        check(abs(r[0]-m[0][j])<1.e-12 and abs(c-r[1 if u==1 else 6])<1.e-12)
                        values.append((a,b,c,c-a-b))
                    for i,(v,record) in enumerate(zip(zip(*values,strict=True),
                                                     per[u-1][j],strict=True)):
                        mean,w,l,lo,hi = record
                        check(abs(mean-fsum(v)/3)<1.e-12 and lo-1.e-12<=mean<=hi+1.e-12
                              and 0<=w<=n and 0<=l<=n-w and all(map(isfinite,record)))
                        gaps[i].extend(v)
                        pooled[i].append(record)
        result[arm] = {}
        for k,v,w in zip(q["labels"],gaps,pooled,strict=True):
            check(len(v)==24 and len(w)==8)
            result[arm][k] = dict(positive=sum(a>0 for a in v),negative=sum(a<0 for a in v),
                min=min(v),max=max(v),mean=fsum(v)/24,min_deleted=min(a[3] for a in w),
                pooled_positive=sum(a[0]>0 for a in w),pass_all=min(v)>0)
    return dict(plan=PLAN,original=TRIAL,factor=FACT,arms=result,
                primary=[k for k in KEYS if result[k]["neural"]["pass_all"]],
                production=False,settlement=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
