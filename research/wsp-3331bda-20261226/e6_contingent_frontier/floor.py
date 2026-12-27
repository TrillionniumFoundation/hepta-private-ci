"""A rational lower bound on unavoidable clean losses, even for an unlimited mask."""
from front import F,np,Ordered,integer,linprog,OptimizeWarning,warnings

def adverse(s,prior,target):
    seeds=set()
    oracle=Ordered(s)
    def add(key):
        w,k,f=key
        seeds.add(((1,w,f),))
    for w in range(len(s.g.words)):
        add((w,0,0))
        add((w,0,2**(2*len(s.g.branch))-1))
    add(s.separate(-s.A[:,:,:,prior])[1])
    for j in range(s.n):
        ok,ev=oracle.fixed(s.A[:,:,:,j],target)
        if not ok:
            if ev['kind']=='one':
                seeds.add(((1,*ev['scenario']),))
            else:
                v=F(ev['weight'])
                seeds.add(((v.numerator,*ev['left']),(v.denominator-v.numerator,*ev['right'])))
        add(s.separate(s.A[:,:,:,j]-s.A[:,:,:,prior])[1])
    return sorted(seeds)

def prices(s,sc):
    # Re-use the exact pure J routines while putting the common offset back.
    count=sum(m for m,w,f in sc)
    initial=integer([0]*s.g.T)
    change=np.zeros((s.g.T,s.n),dtype=object)
    for m,w,f in sc:
        assert type(m) is int and m>0 and 0<=w<len(s.g.words)
        assert type(f) is int and 0<=f<1<<(2*len(s.g.branch))
        q=m*integer(s.proc.masses(w,f))
        y=s.g.signs[w]
        initial+=s.origin[y]@q
        change+=s.A[y].transpose(0,2,1)@q
    original=4*initial-integer(s.knots)*count*s.proc.d
    gains=(original[:,None]+4*change).max(axis=0)-max(original)
    return gains,4*count*s.d

def verify(s,clean,goal,proof):
    n=sum(proof['v'])
    assert n>0 and all(type(x) is int and x>=0 for x in proof['v'])
    scores=[F(0)]*s.n
    for q,H in zip(proof['v'],clean,strict=True):
        for j in range(s.n):
            scores[j]+=q*(H.pure[j]-H.base)
    for v,scenario in proof['u']:
        assert type(v) is int and v>0
        gain,d=prices(s,scenario)
        scores=[score+v*(F(x,d)-goal) for score,x in zip(scores,gain,strict=True)]
    return max(F(0),-max(scores)/n)

def propose(s,clean,prior,target):
    options=adverse(s,prior,target)
    costs=[]
    for group in options:
        vec,d=prices(s,group)
        costs.append([float(F(v,d)) for v in vec])
    base=[[float(z-h.base) for z in h.pure] for h in clean]
    def bound(goal):
        mat=np.column_stack((np.array(costs).T-float(goal),np.array(base).T,-np.ones(s.n)))
        m=len(options)+len(clean)
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            result=linprog(np.r_[np.zeros(m),1.],A_ub=mat,b_ub=np.zeros(s.n),
                 A_eq=np.r_[np.zeros(len(options)),np.ones(len(clean)),0.][None,:],b_eq=np.ones(1),
                 bounds=[(0,None)]*m+[(None,None)],method='highs-ds',
                 options=dict(threads=1,dual_feasibility_tolerance=1.e-10,
                              primal_feasibility_tolerance=1.e-10))
        assert result.success,result.message
        v=[max(0,round(float(a)*(1<<42))) for a in result.x[:-1]]
        proof=dict(v=v[len(options):],u=[[x,g] for x,g in zip(v[:len(options)],options,strict=True) if x])
        lower=verify(s,clean,goal,proof)
        return lower,proof
    return bound
