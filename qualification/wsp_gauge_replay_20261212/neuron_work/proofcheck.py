"""Read back mixed_proof.json without the proposer, SciPy or matrix-square shortcuts."""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from itertools import combinations
import hashlib, json, os
import numpy as np
D=Path(os.environ.get('OUTPUT',str(Path(__file__).resolve().parent/'results')))
BASE=Path(os.environ.get('DATA_ROOT','/mnt/data'))
proof=json.loads((D/'mixed_proof.json').read_text())
pin=json.loads((D/'freeze.json').read_text())
label='WSP12/quality/panel.npz'
for fp,s in [(D/'archive.npz',pin['predictions_sha']),(BASE/label,pin['inputs'][label])]:
    assert hashlib.sha256(fp.read_bytes()).hexdigest()==s
db=np.load(BASE/label);inp=np.load(D/'archive.npz')
B=proof['grid'];assert B==2**80
names=['full','mlp0','mlp1','mlp2','no_PRICE','no_first','no_reset','no_belief','clock_spread']
assert proof['arms']==names
summary=proof['signed_simplex']
w=list(map(F,summary['w']));assert len(w)==9 and sum(map(abs,w))<=1
def dot(u,v):return sum(x*y for x,y in zip(u,v,strict=True))
all_days={};total=0;days={}
for k in 'YWXZ':
    stats={};all_days[k]=stats
    stamps=db[k+'_t'][db[k+'_id']]//86400000
    use=stamps>=20788
    side=db[k+'_path'][use,0]
    selected=(db[k+'_lab'][use]>=0)&(side!=0)
    t=stamps[use]
    days[k]=sorted(set(map(int,t)))
    mats=[inp['path_'+k+'_'+key] for key in names]
    for day in days[k]:
        pairs=[]
        for i in np.flatnonzero((t==day)&selected):
            vals=[]
            for m in mats:
                # integer conversion on a per-row common denominator via power-of-two scaling.
                q=[float(x).as_integer_ratio() for x in m[i][1:13]];d=max(x[1]for x in q)
                v=[u*(d//r) for u,r in q];assert min(v)>0
                e=B*(sum(v[6:])-sum(v[:6]))//sum(v)
                vals.append(F(e,B))
            pairs.append((int(side[i]),vals))
        n=len(pairs);assert n>0;total+=n
        means=[sum(col)/n for col in zip(*(x for _,x in pairs))]
        ym=F(sum(y for y,_ in pairs),n)
        g=[F(0)]*9;c=[F(0)]*9;gain=F(0)
        for y,x in pairs:
            dx=[a-b for a,b in zip(x,means)]
            value=dot(dx,w);err=y-ym-value
            gain+=(y-ym)**2-err**2
            for i,a in enumerate(dx):
                g[i]+=2*a*err
                c[i]+=a*(y-ym)
        stats[day]=(n,gain,c,g)
assert total==680
@lru_cache(None)
def scenarios(r):
    out=[]
    for k in 'YWXZ':
        for gone in combinations(days[k],r):
            grp=[all_days[k][d] for d in days[k]if d not in gone]
            n=sum(a for a,_,_,_ in grp)
            gain=sum(b for _,b,_,_ in grp)/n
            c=[sum(v)/n for v in zip(*(cv for _,_,cv,_ in grp))]
            g=[sum(v)/n for v in zip(*(gr for _,_,_,gr in grp))]
            out.append(([k,list(gone),n],gain,c,g))
    return out
s=scenarios(2);d=[F(summary['dual'].get(str(i),'0'))for i in range(len(s))]
assert len(s)==144 and sum(d)==1 and min(d)>=0
floor=min(b for _,b,_,_ in s)-F(16,B)
grad=[dot(d,v) for v in zip(*(g for _,_,_,g in s))]
ceiling=dot(d,[b for _,b,_,_ in s])-dot(grad,w)+max(abs(v)for v in grad)+F(16,B)
assert floor==F(summary['lower']) and ceiling==F(summary['upper'])
assert 0<floor<=ceiling and ceiling-floor<F(1,10**8)
assert min(b for r in [0,1]for _,b,_,_ in scenarios(r))-F(16,B)>=floor
a,b=scenarios(1)[19],scenarios(1)[27]
assert [a[0],b[0]]==proof['nonnegative_scenarios']
upper=max((7*x+3*y)/10 for x,y in zip(a[2],b[2]))+F(2,B)
assert upper<-F(263,100000)
def solve(A,b):
    aug=[row+[rhs] for row,rhs in zip(A,b)]
    n=len(aug)
    for j in range(n):
        p=max(range(j,n),key=lambda i:abs(aug[i][j]));aug[j],aug[p]=aug[p],aug[j]
        x=aug[j][j];assert x
        for i in range(j+1,n):
            factor=aug[i][j]/x;aug[i]=[v-factor*u for v,u in zip(aug[i],aug[j])]
    r=[F(0)]*n
    for i in range(n-1,-1,-1):r[i]=(aug[i][-1]-dot(aug[i][:n],r))/aug[i][i]
    return r
for depth,item in enumerate(proof['signed_duals'],1):
    K=item['n'];s=[scenarios(depth)[i] for i in item['indices']]
    assert len(s)==K+1 and [it[0]for it in s]==item['scenes']
    A=[list(row)for row in zip(*(z[2][:K]+[F(1)]for z in s))]
    inv=list(zip(*(solve(A,[F(i==j)for i in range(K+1)])for j in range(K+1))))
    norm=max(sum(abs(x) for x in r)for r in inv)
    vals=[r[-1]for r in inv]
    assert vals==list(map(F,item['weights'])) and sum(vals)==1 and min(vals)>0
    eta=F(2*(K+1),B)*norm
    assert eta<1 and min(vals)*(1-eta)>eta*max(vals)
res=dict(hits=total,checked_scenarios=sum(len(scenarios(d))for d in range(4)),bound_lower=float(floor),
         bound_upper=float(ceiling),gap=float(ceiling-floor),max_positive_mix_covariance=float(upper),
         negative_at_three=sum(b+F(16,B)<0 for _,b,_,_ in scenarios(3)),verified=True)
print(res)
(D/'proofcheck.json').write_text(json.dumps(res,indent=2)+'\n')
