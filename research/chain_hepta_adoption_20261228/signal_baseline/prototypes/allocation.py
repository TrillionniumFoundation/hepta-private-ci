"""A finite lower bound for uniform input-independent mixtures on the retained panels."""
import json,sys
from pathlib import Path
from fractions import Fraction as Q

def need(ok,k):
    if not ok:raise ValueError(k)
D=Path(sys.argv[1])
rows={}
means={}
for name in ['sports','motion']:
    x=[r for f in json.loads((D/(name+'_joint.json')).read_bytes())for r in f['counts']]
    for i,what in enumerate(('user','class')):
        block=[]
        for ix in sorted(set(r[i]for r in x)):
            cell=[r[3:]for r in x if r[i]==ix]
            n=sum(sum(a)for a in cell)
            b,s,m,z=(sum(c for a in cell for hit,c in enumerate(a)if hit&bit) for bit in (4,1,2,8))
            key=name+'_'+what+str(ix)
            change=[Q(s-b,n),Q(m-b,n),Q(z-b,n)]
            rows[key]=change
            block.append(change)
        if i==0:means[name]=[sum(c)/len(c)for c in zip(*block)]

def dot(x,y):return sum(a*b for a,b in zip(x,y,strict=True))
g=means['sports']
one=[-t for t in rows['sports_class1']]
eleven=[-t for t in rows['sports_class11']]
target=Q(1,100)
v=[Q(0),Q(38),Q(141)]
u=[t*target/dot(g,v)for t in v]
need(min(u)>=0 and sum(u)<=1,'distribution')
need(all(dot(u,gain)>=target for gain in means.values()),'both gains')
worst=max(-dot(vv,u)for vv in rows.values())
need(worst==dot(u,one)==dot(u,eleven),'primal')
rate=worst/target
alpha=(rate*g[1]-eleven[1])/(one[1]-eleven[1])
need(0<alpha<1,'dual weight')
slack=[alpha*a+(1-alpha)*b-rate*c for a,b,c in zip(one,eleven,g)]
need(min(slack)>=0 and dot(u,slack)==0,'support inequality')
need(len(rows)==49,'all people and classes')
limit=target/sum(u)
for side in ('sports','motion'):need(dot(u,means[side])>=target,'targets')
blocked={k:list(map(str,p))for k,p in rows.items()if max(p)<0}
need(len(blocked)>0,'strict decline')
print(json.dumps(dict(rows=len(rows),directions='S,M,N relative to B',
   coefficients={k:list(map(str,v)) for k,v in dict(gain=g,loss1=one,loss11=eleven).items()},
   target=str(target),alpha=str(alpha),slope=str(rate),slack=list(map(str,slack)),
   worst=str(worst),worst_pp=100*float(worst),threshold_limit=str(limit),
   distribution=dict(zip('BSMN',map(str,[1-sum(u)]+u))),
   means={k:str(dot(u,v))for k,v in means.items()},strict=blocked),sort_keys=True,indent=1))
