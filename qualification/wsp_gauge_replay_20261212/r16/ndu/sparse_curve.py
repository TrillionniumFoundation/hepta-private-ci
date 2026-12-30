"""Sharp sparse L-infinity limits on the unexpanded odd row and shared gate.
The oracle here is historical and has no role in the frozen forecasts.
"""
from odd_pair import *
from fractions import Fraction as Q
from reference import encode,forward,walk,literal
def rational(k,rough):
    # Preserve the exact binary64 readouts b, d and features, treating the .999 slope as stored.
    W=parent();W['gate_0'].fill(1.);W['gate_1'].fill(0.)
    x=features(read('D'),W);_,_,p,b,d=evaluate(x,W)
    _,_,dates=rows();first,last=dates[0],dates[-1]
    A={};H={}
    for i in np.r_[first,last]:
        sign=1 if i in first else -1
        A[i]=[sign*Q(p[i])*Q(z)for z in x.base[i]]
        H[i]=-Q(b[i,1])-sign*Q(d[i,1])
    scale=max([q.denominator for v in A.values()for q in v]+[q.denominator for q in H.values()])
    A={i:[int(scale*q)for q in v]for i,v in A.items()};H={i:int(scale*q)for i,q in H.items()}
    # A generous upper cap only prunes subsets provably worse than the eventual optimum.
    cap=Q(float(rough+1.e-7));best=cap;winner=None;n=0;alive=0
    for support in combinations(range(60),k):
        n+=1
        for i in first:
            ai=[A[i][q]for q in support]
            if H[i]*cap.denominator>=sum(map(abs,ai))*cap.numerator:continue
            alive+=1
            for j in last:
                aj=[A[j][q]for q in support]
                # Nonnegative dual weights alpha,beta. Endpoints and cancellation points
                # suffice because the denominator is affine on each common sign interval.
                options=[(1,0),(0,1)]+[(abs(v),abs(u))for u,v in zip(ai,aj)if u*v<0]
                maximum=Q(0);proof=None
                for alpha,beta in options:
                    top=alpha*H[i]+beta*H[j]
                    if top<=0:continue
                    bot=sum(abs(alpha*u+beta*v)for u,v in zip(ai,aj))
                    if bot==0:maximum=cap;break
                    z=Q(top,bot)
                    if z>maximum:maximum=z;proof=(alpha,beta)
                if maximum<best:best=maximum;winner=(i,j,support,proof)
    assert best<cap and abs(float(best)-rough)<1.e-10
    i,j,support,proof=winner
    return dict(exact=str(best),lower=float(best),support=support,first=int(i),last=int(j),
                proof=list(map(str,proof)),tested=n,kept=alive)
def linf(A,b):
    n=A.shape[1]
    r=linprog(np.r_[np.zeros(n),1.],A_ub=np.vstack([np.c_[-A,np.zeros(len(A))],np.c_[np.eye(n),-np.ones(n)],np.c_[-np.eye(n),-np.ones(n)]]),
              b_ub=np.r_[-b,np.zeros(2*n)],bounds=(None,None))
    assert r.success
    return r.x[:-1]
def test_endpoints(w,z,sol,states):
    # Positive signs and negative signs yield affine constraints throughout the segment.
    # Absence of activation is the conjunction of two affine inequalities at an open gate.
    g=np.r_[w['gate_0'],w['gate_1'][:,0]]+sol['delta'];u={k:v.copy()for k,v in w.items()}
    u['gate_0']=g[:1];u['gate_1']=g[1:,None]
    limit={k:v.copy()for k,v in u.items()};limit['odd_1'][:,0]-=z*.0001
    weak=[];floor=[]
    for k,(x,y,target)in states.items():
        rr=(1-abs(target.reshape(-1,4)).cumsum(1)+abs(target.reshape(-1,4))).ravel()[x.ix]
        _,_,p,b,d=evaluate(x,limit)
        for i,r in enumerate(rr):
            a=int(target[x.ix[i]])
            if p[i]<.9:assert not a;continue
            margin=b[i,r]+a*d[i,r] if a else -b[i,r]-abs(d[i,r])
            if a:assert a*d[i,r]>0
            if margin<=1.e-9:weak.append((k,int(i),int(r),float(margin)))
            assert margin>-1.e-10
        x=encode(x,parent(),mids(x)[0]);a=walk(x,forward(x,u)[0][None])[0];assert np.array_equal(a,target)
        v=literal(x,y,a[None],.5)[0]
        for n in range(3):
            for m in combinations(x.days,n):
                ans=v[~np.isin(x.days,m)].sum(0)
                assert not ans[:,3].any()and np.all(ans[:,:2]>0)
                floor.append(ans[:,:2].min()/(~np.isin(x.h,m)).sum())
    assert weak and all(h[0]=='D'for h in weak)
    return weak,float(min(floor))
def main():
    sealed();doc={};summary=[]
    for k in (1,2,3,60):
        q=best(k)[0];lower=rational(k,q['lower']);X,h,dates=rows()
        z=np.zeros(60);z[q['columns']]=q['coefs']
        if k==60:
            ix=[q['first'],19,q['last']];z=linf(X[ix],h[ix])
        assert abs(abs(z).max()-lower['lower'])<1.e-10
        w=parent();w['odd_1'][:,0]+=1.0001*z
        parts=pred(w);g=np.r_[w['gate_0'],w['gate_1'][:,0]];passes={}
        for mode in ('return','gate','novel'):
            data,states,sel=design(parts,mode);E,s,t=data
            dense=linf(s[:,None]*E,s*(t-E@g)+.001)
            candidates={'bounded':dict(delta=dense)}
            if k in (2,3):
                sol=project(data,g);sparse=sparsify(data,g,sol)
                for qname,coeff in [('sparse',sparse),('l1',sol)]:
                    if abs(coeff['delta']).max()<lower['lower']:candidates[qname]=coeff
            for n,coeff in candidates.items():
                label=f'{mode}_{n}';assert abs(coeff['delta']).max()<lower['lower']
                rr=verify(coeff,data,states,w,label)
                weak,floor=test_endpoints(w,z,coeff,states)
                passes[label]=dict(selected=sel,gate=coeff['delta'],weak=weak)
                summary.append(dict(k=k,variant=label,odd_infimum=lower['lower'],gate_max=max(abs(coeff['delta'])),
                                    odd_actual=max(abs(z))*1.0001,words=np.count_nonzero(coeff['delta'])+np.count_nonzero(z),
                                    worst=floor,f64_pass=sum(r['passed']for r in rr if r['dtype']=='f8'),
                                    f32_pass=sum(r['passed']for r in rr if r['dtype']=='f4')))
        doc[str(k)]=dict(lower=lower,odd=z*1.0001,programs=passes)
        print(k,lower['lower'],len(passes),flush=True)
    js('sparse_curve.json',doc);save('sparse_curve.csv',summary)
if __name__=='__main__':main()
