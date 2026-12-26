"""Can any seven-sign slot rule survive deletion of any two old dates?
Strict positivity on each of three dates is necessary and sufficient.
"""
from slots import *


def daily_options(key,p,model,emit=None):
    sequence=[]
    for frame in ('N','C','F'):
        if frame+key not in p:
            continue
        x=p[frame+key]
        for j,d in enumerate(np.unique(x.dates)):
            part=x.sub(np.array([d]))
            sequence.append((frame+str(j+1),observe(part,model)))
    counts=[0]*len(sequence)
    for first in FIRST:
        valid=[[(-np.inf,np.inf,-np.inf,np.inf)] for _ in LAST]
        for j,(_,ob) in enumerate(sequence):
            rects=all_seconds(tables(ob,first,1))
            valid=[intersect(a,b) for a,b in zip(valid,rects)]
            counts[j]+=sum(bool(r) for r in valid)
            if not any(valid):
                break
        if emit is not None:
            for last,regions in zip(LAST.tolist(),valid):
                rule=Slots(first+tuple(last))
                emit.extend((rule,r) for r in regions)
    return {name:v for (name,_),v in zip(sequence,counts)}


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    return {key:daily_options(key,p,model) for key in CLOCKS}


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
