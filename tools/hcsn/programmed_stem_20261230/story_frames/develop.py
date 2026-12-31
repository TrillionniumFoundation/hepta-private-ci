"""Only the two used sources, explicitly labeled development and diagnostics."""
from pathlib import Path
import sys,json,re
from fractions import Fraction
from collections import defaultdict,Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'story_revise')]
from frames import structure,norm,split,quantities
from controller import labels,assign,run,OPS
from grade_new import answer,rows
from split import capture

def data(root):
    a=root/'sv/SVAMP.json'
    capture(a)
    xs=[[z['Body']+' '+z['Question'],Fraction(str(z['Answer']))] for z in json.loads(a.read_bytes())]
    ys=[]
    for z in rows(root/'revise/ASDiv.xml'):
        s=z.findtext('Body','')+' '+z.findtext('Question','')
        label=answer(z.findtext('Answer',''))
        ys.append([s,Fraction(label) if label is not None else None])
    return {'SV':xs,'AS':ys}
def decimal(x):
    n=x.denominator
    while n%2==0:n//=2
    while n%5==0:n//=5
    return x if n==1 else None
def opfunc(op,a,b):
    if op=='stop' or None in (a,b):return None
    if op=='diff':return abs(a-b)
    if op=='add':return a+b
    if op=='mul':return a*b
    if op=='div':return decimal(max(a,b)/min(a,b)) if min(a,b) else None
    raise RuntimeError
def process(plan,ids):
    if not plan.events:return None
    v=list(map(Fraction,plan.values))
    for r,j,x,y in plan.events:
        v.append(opfunc(OPS[ids[r,j]],v[x],v[y]))
    return v[-1]
def report(a):
    return [a['Y'],a['X'],a['-'],a['Y']-4*a['X']]
def score(raw,ids):
    groups=defaultdict(Counter)
    kinds=defaultdict(Counter)
    total=Counter();bylen=defaultdict(Counter)
    for s,y in raw:
        p=structure(s)
        u=process(p,ids)
        flag='-' if u is None else 'Y' if u==y else 'X'
        total[flag]+=1
        kinds[p.name][flag]+=1
        bylen[len(p.events)][flag]+=1
        if p.events:
            r,j,_,_=p.events[-1]
            groups[(r,j) if len(p.events)==1 else p.name][flag]+=1
    return dict(total=report(total),by_length={str(k):report(v) for k,v in bylen.items()},
       names={k:report(v) for k,v in kinds.items()},
       addresses={str(k):report(v) for k,v in groups.items()})
def main(root):
    ids=labels();out,params=run(assign(ids))
    assert np.array_equal(out,ids)
    print(json.dumps(dict(params=params,panels={k:score(v,out) for k,v in data(root).items()}),indent=1,sort_keys=True))
if __name__=='__main__':main(Path(sys.argv[1]))
