"""All possible real-valued per-record gate scores with the downstream map fixed."""
import experiment as e
from timing_oracle import gains,solve
from fractions import Fraction as Q
import csv,json,hashlib,itertools
import numpy as np
D=e.OUT
L=1<<192
def v(x):
    a,b=float(x).as_integer_ratio();assert L%b==0
    return a*(L//b)
def ints(x):return np.array([v(y) for y in x.flat],dtype=object).reshape(x.shape)
def max_scores(x,w,coeff):
    E=ints(x.e);O=ints(x.o);c=ints(coeff);M=L*L
    def head(name):return E@ints(w[name+'_1'])+L*ints(w[name+'_0'])[None,:]
    B=head('even')[:,0]-L*(ints(x.cost)+v(.1))
    scores=np.zeros((x.nt,2),dtype=object);tab=np.zeros((len(x.time),2),int)
    for j in range(4):
        future=head(str(j)+'_mean');hole=head(str(j)+'_hole')
        for r in (0,1):
            side=O@(c[0]+c[1+2*j+r])
            for i in np.flatnonzero(x.j==j):
                a=B[i]+future[i,r]+abs(side[i]);h=max(-8*M,min(0,hole[i,r]))
                y=v(.999)*a+(L-v(.999))*h
                scores[i,r]=y
                if y>0:tab[x.ix[i],r]=1 if side[i]>=0 else -1
    return tab,scores
def robust(x,table):
    result=[];total=1;y=e.pay(x)
    for h in range(x.hr):
        pts={}
        for bits in itertools.product((0,1),repeat=4):
            u=[];r=2
            for j in range(4):
                k=4*h+j;side=int(table[k,r-1]) if bits[j]and r else 0
                if side and not np.isfinite(y[k]).all():break
                u.append(side);r-=abs(side)
            if len(u)==4:pts[gains(y[4*h:4*h+4],u)]=u
        nd=[(a,b) for a,b in pts.items() if not any(z!=a and all(d>=c for c,d in zip(a,z))for z in pts)]
        total*=len(nd);result.append(nd)
    cuts=[tuple(int(i)for i in np.flatnonzero(~np.isin(x.h,u)))for u in itertools.combinations(np.unique(x.h),2)]
    return solve(result,cuts,total)
def run():
    w={k[5:]:v0 for k,v0 in np.load(e.ROOT/'R14/interaction/weights.npz').items()if k.startswith('edit_')}
    V=np.load(D/'patch.npz')
    # Independent sparse-norm replay. Read exact words on a different integer scale.
    sparse=json.loads((D/'gate_proof.json').read_text())
    assert e.sha(D/'gate_words.npz')==sparse['words']
    g=np.load(D/'gate_words.npz')
    rows=[];summary=[];cases=[];support=[]
    for k in 'NDYWXZ':
        x=e.read(k);e.decode(x,w);y=e.pay(x)[x.ix]
        F=np.c_[x.e,np.ones(x.nt)];f=ints(F);original=ints(g['parent']);base=f@original
        if k=='D':
            required=[]
            for i in range(x.nt):
                if x.day[i]!=20798 or not np.isfinite(y[i]).all():continue
                diff=L*v(.9)-base[i];assert diff>0
                norms=itertools.accumulate(sorted((a*a for a in f[i]),reverse=True))
                required.append([Q(diff**2,L**2*den) for den in norms])
            mins=list(map(min,zip(*required)))
            for j,t in enumerate(mins,1):
                proof=sparse['cases'][str(j)]
                assert t==Q(proof['exact_squared'])
                stored=sum((Q(b)-Q(a))**2 for a,b in zip(g['parent'],g['k'+str(j)]))
                assert t<=stored==Q(proof['stored_squared'])
        profitable=np.array([np.isfinite(slot).all() and any(all(a*v(u)-v(c)>L//2 for u,c in slot)for a in (-1,1))for slot in y])
        for j in range(1,131):
            proof=sparse['cases'][str(j)]
            G=g['k'+str(j)];changed=np.flatnonzero(G!=g['parent'])
            assert len(changed)<=j
            hit=f@ints(G)>=L*v(.9)
            assert len(set(x.day[hit&profitable]))>=3
        for label in ('parent','candidate'):
            tab,s=max_scores(x,w,V[label])
            for day in np.unique(x.day):
                m=x.day==day
                rows.append(dict(panel=k,arm=label,day=day,n=m.sum(),max_at_cap=float(s[m].max()/(L**3)),
                    count=(s[m].max(1)>0).sum(),max_second=float(s[m,1].max()/(L**3))))
            sel,lo,hi,kind,dual=robust(x,tab)
            summary.append(dict(panel=k,arm=label,method=kind,lower=float(lo),upper=float(hi),positive=int(lo>0)))
            if k=='D':assert hi==0
    e.save('gate_only_daily',rows);e.save('gate_only',summary)
    e.report('gate_readback',dict(verified_lower_bounds=130,stored_positive_date_checks=780,orientation_denominator=str(L**3),
           real_arithmetic=True,eligibility_only=True,stored_words_verified=True))
if __name__=='__main__':run()
