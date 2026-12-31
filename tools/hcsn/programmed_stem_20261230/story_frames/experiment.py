from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import controller as c
import develop
import semantic,refined
from fractions import Fraction
from collections import Counter
from split import h,pack
def compare(base):
    data=develop.data(base)
    reports={}
    for name,reader,fn in [('early',semantic.extract,semantic.rule),('current',refined.refine,refined.rule2)]:
        ids=c.labels(fn);w=c.assign(ids)
        out,params=c.run(w)
        assert np.array_equal(ids,out)
        reports[name]={'params':params}
        for tag,rows in data.items():
            counts=Counter();buckets={};events=Counter();masks=[]
            for s,y in rows:
                p=reader(s)
                a=develop.process(p,out)
                if a is not None and name=='current':
                    i,j,x,z=p.events[-1]
                    if not refined.admissible(i,j,'0.1' if a.denominator!=1 else '1'):a=None
                status='-' if a==None else 'Y' if a==y else 'X'
                counts[status]+=1;masks.append(status)
                buckets.setdefault(p.name,Counter())[status]+=1
                if status!='-':
                    i,j,x,z=p.events[-1]
                    key=str((i,j))
                    events[key,status]+=1
            reports[name][tag]=dict(total=develop.report(counts),state=h(pack(masks)),
                groups={k:develop.report(v) for k,v in buckets.items()},
                events={k:[events[k,'Y'],events[k,'X']] for k,z in events})
    return reports
if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1])),indent=1,sort_keys=True))
