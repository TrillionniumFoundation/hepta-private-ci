"""Independent LP on the original 7 components, plus finite logit-odds limits."""
from sharp import Q, Path, G, FEE, M, law, sys, build, json
import numpy as np
from scipy.optimize import linprog

def high(row,odds):
    x,y=row
    v=sorted([max(-4,min(4,m-x)) for m in M],reverse=True)
    if odds is None:
        return v[0]
    return max((sum(v,Q(0))+(odds-1)*sum(v[:i],Q(0)))/(7+(odds-1)*i) for i in range(8))

def direct(b,a,rows,odds=None):
    highv=[high(row,odds) for row in rows]
    p=[float(i) for i in b]
    I=np.eye(7)
    A=[*np.c_[I,-I],*np.c_[-I,-I]]
    R=p+[-q for q in p]
    for (x,y),u in zip(rows,highv):
        for s in [1,-1]:
            w=[min(4,max(-4,s*m-x)) for m in M]
            A.append([-float(v) for v in w]+[0.]*7)
            R.append(float(a*u-y))
    result=linprog(np.r_[np.zeros(7),np.ones(7)/2],A_ub=A,b_ub=R,
                 A_eq=[np.r_[np.ones(7),np.zeros(7)]],b_eq=[float(sum(b))],bounds=(0,None),
                 options={'dual_feasibility_tolerance':1.e-10,'primal_feasibility_tolerance':1.e-10})
    central=b[2]+b[3]+b[4]
    D=abs(sum(t*max(-4,min(m,4)) for t,m in zip(b,M)))
    v=[a*u-y for u,(_,y) in zip(highv,rows)]
    if min(v)<=0:
        if min(v)<0: assert result.status==2
        return None
    r=max([Q(0)]+[central-l/x for l,(x,_) in zip(v,rows)])
    H=max([Q(0)]+[D-l+x*central for l,(x,_) in zip(v,rows)])
    delta=max(r,(D+2*r)/8) if r else H/8
    assert result.success and abs(result.fun-float(delta))<1.e-9
    # Check existence of the explicit extremizer for these beta masses.
    assert b[1]>D/8 and D/6<b[2] and abs(2*b[4]-2*b[2])/central<4-D/b[2]
    return dict(lp_error=abs(result.fun-float(delta)),inf=float(delta),r=float(r))

def run(archive,ticks):
    d=law.load(archive)
    b=[Q(float(t)) for t in d['beta']]
    a=Q(float(d['alpha']))
    day,meta=build(ticks/'2026/11/14','2026-12-14')
    rec=json.loads((Path(__file__).parent/'reach.json').read_text())
    allrows=[]
    err=[]
    for name in 'YWXZA':
        t=day[name]
        rows=[]
        for j,c in zip(t['ix'],t['cost'],strict=True):
            for n in [1,2]:
                v=d['V'][int(j)%4]
                row=Q(float(c))+FEE-G*Q(float(v[n-1])),G*Q(float(v[n]))
                assert min(row)>=0
                rows.append(row)
                err.append(direct(b,a,[row])['lp_error'])
        w=direct(b,a,rows)
        assert w['inf']==rec['clocks'][name]['shared']['inf']
        err.append(w['lp_error'])
        allrows.extend(rows)
    w=direct(b,a,allrows)
    err.append(w['lp_error'])
    assert len(err)==248 and w['inf']==rec['total']['shared']['inf']
    # Finite ratio cap, validated by an LP over probabilities for every
    # distinct row at four representative caps.
    diffs=[]
    records={}
    for K in [1,2,3,4,8,16,32,128,1024]:
        v=direct(b,a,allrows,K)
        for row in set(allrows):
            x,y=row
            if K not in (1,2,4,32):continue
            w=np.clip(np.array(M)-float(x),-4,4)
            F=np.eye(7)
            ans=linprog(-w,A_ub=[i-K*j for i in F for j in F],b_ub=np.zeros(49),
                        A_eq=[np.ones(7)],b_eq=[1.],bounds=(0,None))
            assert ans.success
            diffs.append(abs(-ans.fun-float(high(row,K))))
        records[str(K)]=dict(possible_rows=sum(a*high(row,K)>row[1] for row in allrows),shared=v)
    # Solve for the least K over all allowed beta. At the limit central
    # mass vanishes and the tails balance. The strict domain is above it.
    def cut(row):
        x,y=row
        u=sorted([max(-4,min(4,m-x)) for m in M],reverse=True)
        s=sum(u,Q(0))
        q=y/a
        ratios=[1+(7*q-s)/(sum(u[:i],Q(0))-q*i) for i in range(1,7) if sum(u[:i],Q(0))>q*i]
        k=min(ratios)
        assert a*high(row,k)==y
        return k
    cutoffs=list(map(cut,allrows))
    assert max(diffs)<1.e-9
    return dict(rows=len(allrows),free_lp=len(err),max_free_error=max(err),
                probability_lp=len(diffs),max_probability_error=max(diffs),
                K_inf_any=float(min(cutoffs)),K_inf_all=float(max(cutoffs)),odds=records)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
