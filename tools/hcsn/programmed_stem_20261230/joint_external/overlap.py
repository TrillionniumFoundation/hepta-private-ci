"""Post-opening sensitivity only. The preregistered row split is unchanged."""
from collections import Counter
from hashlib import sha256
import json
import numpy as np
from measure import trial,collect,summary,check,gated,tally
from split import subset
from signs import Layer


def run():
    front,images,y,hits,_=trial('held')
    hits.update(collect(Layer(front),images))
    dev,target=subset('dev')
    def key(m):
        return sha256(m.tobytes()).digest()
    a,b=[key(m) for m in dev],[key(m) for m in images]
    seen=set(a)
    overlap=seen.intersection(b)
    times=Counter(b)
    classes={}
    for k,d in zip(a+b,np.r_[target,y]):
        classes.setdefault(k,set()).add(int(d))
    blocked=np.array([k not in seen and times[k]==1 for k in b])
    def totals(h):
        first=np.asarray([int(v.name) if v.name in tuple('0123456789') else -1 for v in h])
        return dict(first=tally(y[blocked],first[blocked]),gated=tally(y[blocked],gated(h)[blocked]))
    return dict(unique_dev=len(set(a)),unique_held=len(set(b)),distinct_overlap=len(overlap),
                overlap_rows_held=sum(k in seen for k in b),
                inconsistent=sum(len(v)>1 for v in classes.values()),
                n=int(blocked.sum()),scores={name:totals(h) for name,h in hits.items()})


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
