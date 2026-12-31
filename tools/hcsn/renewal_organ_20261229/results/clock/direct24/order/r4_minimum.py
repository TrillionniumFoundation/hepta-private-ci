"""Pairwise distinguishing continuations for live transition memory."""
from pathlib import Path
import sys,itertools,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r4_exact import boxes
from r4_live import load,feed,act

def word(c,d,last):
    runs=[last*(-1)**(d-j)for j in range(d+1)]
    assert 0<runs.count(1)<=c and 0<runs.count(-1)<=24-c
    x=runs[:]
    for sign,count in ((1,c),(-1,24-c)):
        j=x.index(sign);x[j:j]=[sign]*(count-runs.count(sign))
    assert len(x)==24 and x.count(1)==c and x[-1]==last
    assert sum(u!=v for u,v in zip(x,x[1:]))==d
    return x
def run(x):
    y=0
    for s in x:y=feed(y,s)
    return y
def check():
    weights=load()
    mask=57
    assert boxes()[0][mask]==1
    tail=[1 if (mask>>j)&1 else -1 for j in range(15,-1,-1)]
    prefix=[(d,s,word(12,d,s))for d in range(4,23)for s in (-1,1)]
    assert len(set(run(x)for d,s,x in prefix))==38
    pairs=0
    for (d,s,x),(e,t,y) in itertools.combinations(prefix,2):
        z=word(10,23-d,s)[::-1]
        assert e>=d and z[0]==s
        u,v=run(x+z+tail),run(y+z+tail)
        assert u^v==1<<14
        assert act(u,1,weights)!=act(v,1,weights)
        pairs+=1
    return dict(cut=24,prefix_count=12,prefixes=len(prefix),pairs=pairs,
           opposite_actions=pairs,tail16=mask,final_first48_positive=22,
           extra_bits=(len(prefix)-1).bit_length())
if __name__=='__main__': print(json.dumps(check(),indent=1,sort_keys=True))
