"""After point replay. Conservative coupled first-layer and output audit."""
from real_front import *
from full_rank import exclude,verify_radius
from directional import Support,range_at
from dense_solver import effective
from dense import audited_truth

# Upper bounds in decoded real units.
LOCAL=2.**-41
EXEC=2.**-36


def lift(X):
    return np.column_stack((X,np.ones(len(X))))


def rounding(x):
    a=dyadic(x[:,43:76])
    return abs(a.sum(axis=1)-D) # exact integer with denominator D


def validate_front(cfg,x,y,bits):
    t=joined(cfg['network'])
    assert np.max(abs(t))<=1.
    diff=abs(dyadic(x)@dyadic(t.T)-D*dyadic(y))
    tol=D*D*((3<<(44-bits))+16)//(1<<45)
    assert np.all(np.sum(diff>tol,axis=0)<=1)


def perturbed(K):
    # Conversion from dyadic integers on grid 1 / D^2. All values nonnegative.
    assert np.min(K)>=0
    return np.asarray(K,dtype=np.float64)/(float(D)**2)*(1.+1.e-10)+1.e-18


class Lifted:
    def __init__(self,X):
        H=X[:,KEEP]
        h=dyadic(H)
        n,d=h.shape
        null=np.linalg.qr(H,mode='complete')[0][:,d:]
        P=dyadic(null@null.T)
        assert np.all(np.diag(P)>0)
        residual=abs(P@h).sum(axis=1)
        assert np.all(residual*10**8<D**2)
        A=dyadic(np.linalg.pinv(H,rcond=1.e-17))
        for _ in range(3):
            R=np.eye(d,dtype=object)*D**2-A@h
            A=A+(R@A+D**2//2)//(D**2)
        assert norm(A@h-np.eye(d,dtype=object)*D**2)*10**25<D**2
        # Each output of a matrix product by A has at most 84 signed
        # products of the size of the largest absolute column sum of A.
        assert norm(A.T)<=2**38*D
        self.A=np.asarray(A,dtype=float)/float(D)
        self.h=h
        self.P=P
        self.residual=residual
        self.mass=rounding(X)

    def intervals(self,y,t,j,bits):
        # Per-channel gross error at j is proposed, not assumed.
        assert np.max(abs(t))<=2.
        radius=self.mass+D*((3<<(44-bits))+16)//(1<<45)
        p=self.P
        exact=dyadic(y)
        r=p@exact
        slack=abs(p)@radius+2*self.residual
        dev=abs(self.h@dyadic(t.T)-D*exact)+D*radius[:,None]
        for u,k in enumerate(j):
            v=np.arange(len(p))!=k
            q=np.diag(p)[v]
            a=p[k,v]
            # If v were the sole outlier, row k minus row v at
            # the appropriate scale would eliminate its contribution.
            lhs=abs(q*r[k,u]-a*r[v,u])
            rhs=q*slack[k]+abs(a)*slack[v]
            if np.any(lhs<=rhs):return None
            bound=abs(p[k,v])@dev[v,u]+4*D*self.residual[k]
            dev[k,u]=(bound+p[k,k]-1)//p[k,k]
        self.delta=perturbed(dev)
        return True

    def range(self,x):
        # Error allowance 1/50 per product coefficient. With column norm
        # <=2^38, 84 products and nearest FP64, 200*2^-53*2^38<0.007.
        assert np.max(abs(x))<=1
        terms=abs(x[:,KEEP]@self.A)+.02
        nominal=terms@self.delta
        defect=np.asarray(rounding(x),dtype=float)/float(D)
        # Includes error of fitted and latent FP64 dot/tanh, and the
        # left inverse residual times 4 * ||x||_1.
        return (nominal+defect[:,None])*(1.+1.e-9)+EXEC


def actions(held,policy):
    states=[]
    def visit(i,p,s):
        result=policy.predict(p,s)
        x=np.r_[CTX.public_features(p,s),result['mass'],result['bank'],1.]
        legal=CTX.legal(p,s)
        score=np.where(legal,result['q'],-np.inf)
        a=int(np.argmax(score))
        states.append((i,x,legal,a))
        if a in (0,4,5):return
        due=CTX.due_request(p,s,a)
        choices=([None]if due is None else [dict(observation_tick=due,failure=True),
                 dict(observation_tick=due,observation=0),dict(observation_tick=due,observation=1)])
        for event in choices:visit(i,p,CTX.successor(p,s,a,event))
    for i,p in enumerate(held):visit(i,p,CTX.initial(p))
    ids,x,legal,act=zip(*states)
    return np.asarray(ids),np.stack(x),np.stack(legal),np.asarray(act)


def bounds(obs,net,guard):
    t=effective(net)
    matrices=design(net,obs.x)
    sources=[];sizes=[];coeff=[]
    for k,h in enumerate(matrices):
        z=guard.range(lift(obs.x[k]))
        y,r=data(obs.y[k],obs.bits,k)
        radius=r+4*(1+1.e-9)*z.sum(1)+1.e-11
        viable=exclude(h,y,radius)
        if not viable:return None
        upper=[]
        choices=[]
        for j in viable:
            used=(np.arange(len(h))!=j)
            upper.append(verify_radius(h[used],y[used],radius[used],t[k]))
            choices.append(Support(h[used],y[used],radius[used]))
        sources.append(choices)
        sizes.append(len(choices))
        coeff.append(max(upper))
    return sources,sizes,np.asarray(coeff)


def evaluate_bounds(held,net,guard,check,caps=None):
    sources,sizes,coef=check
    ids,x,L,choice=actions(held,actor(net))
    dh=guard.range(x)
    H=design(net['network'],[x[:,:85]])[0]
    u=effective(net['network'])
    z=H@u.T
    a,b,c,d=z.T
    pivot=np.tanh(a/2)
    q=np.stack([a*0,b,c-b,d-b,-pivot,pivot],axis=1)
    assert np.array_equal(choice,np.argmax(np.where(L,q,-np.inf),axis=1))
    delta=4*dh.sum(axis=1)*(1.+1.e-9)+2.e-11
    breadth=abs(H).sum(axis=1)[:,None]*coef[None,:]*(1.+1.e-9)
    aa,bb,cc,dd=breadth.T
    widths=np.stack([a*0,bb,cc+bb,dd+bb,aa*.5,aa*.5],axis=1)
    extra=delta[:,None]*[0.,1.,2.,2.,.5,.5]+1.e-10
    if caps is not None:
        e=(dh@caps[:,:48].T)*(1.+1.e-9)+2.e-11
        u0,u1,u2,u3=e.T
        extra=np.stack([a*0,u1,u2+u1,u3+u1,u0*.5,u0*.5],axis=1)+1.e-10
    widths+=extra
    row=np.arange(len(choice))
    winners=(q-widths)[row,choice]
    other=np.where(L,q+widths,-np.inf)
    other[row,choice]=-np.inf
    margin=winners-other.max(axis=1)
    failures=np.flatnonzero(margin<=1.e-10)
    for i in failures:
        lo,hi=range_at(sources,H[i])
        a=choice[i]
        lo-=extra[i];hi+=extra[i]
        hi[a]=-np.inf
        margin[i]=lo[a]-max(hi[L[i]])
    blocked=set(ids[margin<=1.e-10].tolist())
    return dict(states=len(x),worlds=len(held)-len(blocked),coarse=len(held)-len(set(ids[failures])),
                refine=len(failures),gaps=int(sum(margin<=1.e-10)),
                min_gap=float(min(margin)),max_h=float(dh.max()),
                max_head=coef.tolist(),surviving=sizes)


def verify(ref,index,Q,X,held,bits,guard,builder=bounds,test=evaluate_bounds):
    y,kept,bad=log_front(ref,Q,X,index,bits)
    estimate,j=decode_front(X[kept][:,KEEP],y,bits)['ridge']
    ok=guard.intervals(y,estimate,j,bits)
    if not ok:return dict(worlds=0,reason='possible outlier ambiguity')
    t=np.zeros((48,86))
    t[:,KEEP]=estimate
    blank=mapping(t[:,:85],t[:,85],np.zeros((4,48)),np.zeros(4))
    front=reload_cfg(dict(ref,network=blank))
    plans=probes(SEEDS[0],52)
    x=inputs(ref,plans)
    obs=noisy(x,measure(ref,plans,x),SEEDS[1]+index,24)
    recovered=head(front,obs)
    check=builder(obs,recovered['network'],guard)
    result=(dict(worlds=0,reason='empty output fit')if check is None else
            test(held,recovered,guard,check))
    # Evaluator side only. Verify the source belongs to the assumed set.
    validate_front(ref,X[kept],y,bits)
    audited_truth(ref['network'],design(ref['network'],obs.x),obs)
    assert np.array_equal(j,bad)
    assert np.max(abs(joined(ref['network'])))<=1
    return result


def main():
    held=worlds.sample(SECOND,96,'new-real-front')
    ref=make_parent(0)[0]
    q=all_designs(ref)['early128']
    x=columns(ref,q)[1]
    table={}
    for index,name in enumerate(NAMES):
        ref=make_parent(index)[0]
        table[name]={}
        keep=log_front(ref,q,x,index,24)[1]
        guard=Lifted(x[keep])
        for bits in reversed(BUDGETS):
            assert np.array_equal(keep,log_front(ref,q,x,index,bits)[1])
            z=verify(ref,index,q,x,held,bits,guard)
            print(name,bits,z,flush=True)
            table[name][str(bits)]=z
    save('guard.json',table)


if __name__=='__main__':main()
