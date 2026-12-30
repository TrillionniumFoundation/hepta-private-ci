from collections import Counter,defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_future_input import prepare,b,p
from mq_future import color_masks

def tasks(source,seal):
    D,E,base,env,starts,old,colors=prepare(source,seal)
    prior=p.shadows(base,old,colors)
    expanded=[b.union(y,env.requirements(i,s,4)[0]) for i,(s,y) in enumerate(zip(starts,old))]
    yield 'all',base,expanded
    for j,mask in enumerate(color_masks(colors)):
        ids=list(b.bits(mask))
        yield 'line'+str(j),{**base,**prior[colors[ids[0]]]},[expanded[i] for i in ids]

def encode(base,rows):
    # Only one non-base value per key in these read-only snapshot contexts.
    index={};owners=[]
    for i,r in enumerate(rows):
        for k,v in r.items():
            if v!=base.get(k):
                if k not in index:index[k]=(len(index),v);owners.append(0)
                j,x=index[k];b.check(v==x,'nonbinary')
                owners[j]|=1<<i
    must=[];avoid=[]
    for i,r in enumerate(rows):
        must.append(sum(1<<index[k][0] for k,v in r.items() if k in index and v!=base.get(k)))
        avoid.append(sum(1<<index[k][0] for k,v in r.items() if k in index and v==base.get(k)))
    return owners,must,avoid

