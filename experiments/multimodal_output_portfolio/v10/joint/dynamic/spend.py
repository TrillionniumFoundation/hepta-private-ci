"""Batch planning under one aggregate cap. Costs counted only on purchased matrix paths."""
from control import g,np,STAGE,BASE,MAC,COST,WIDTH,IND,A,B,inputs,emit_all,balanced
from deployment import observe,advance
from symmetry import RIDGE,regress
from knapsack import frontier,exact,relaxation
from time import perf_counter_ns

CAPS=(64000,80000,92000)
START=2*54*32+32*1664+32*16
INCREMENT=MAC-BASE
LANE=32*COST
assert START==57216 and max(START+INCREMENT)==93144


def planner(p,prep,train,dev):
    if max(train[0])>=48 or min(dev[0])<48 or max(dev[0])>=64:
        raise ValueError("actor boundary")
    def example(row):
        actors,x,y=g.packet(row)
        z=inputs(prep,x)
        hs=g.roll(p,"event",z)
        moments=np.exp(g.ETA*emit_all(p,prep,z,hs,y,True)[-1])
        target=moments[:,0:1]-moments[:,1:]
        return hs[1][0]/32**.5,target,balanced(actors)
    x,y,w=example(train)
    u,v,wt=example(dev)
    best=np.inf
    scores=[]
    for lam in RIDGE:
        coef,intercept=regress(x,y,w,lam)
        mse=float(wt@((u@coef+intercept-v)**2).mean(1))
        scores.append(mse)
        if mse<best:
            best=mse
            selected=lam
            policy=dict(plan=coef,offset=intercept)
    return policy,dict(penalty=selected,dev_mse=scores,digest=g.hash_model(policy))


def run(p,prep,plan,clock,words,a,v,cap,strict):
    n=len(words)
    if (not n or a.shape!=(n,20,40) or v.shape!=(n,5,10,10)
            or clock not in ("feedback","committed") or cap<START):
        raise ValueError("invalid prefix, clock or cap")
    words=np.asarray(words)
    mac=np.zeros(n,int)
    z,image,_=observe(prep,words,a[:,:4],v[:,:1],0)
    h,ad=advance(p,"event",0,np.zeros((n,32)),np.zeros((n,32)),z)
    out=[g.raw(p,prep,h,image,j) for j in range(4)]
    mac+=54*32+32*sum(WIDTH)
    z,image,summary=observe(prep,words,a[:,:12],v[:,:3],1)
    h,ad=advance(p,"event",1,h,ad,z)
    scores=np.c_[np.zeros(n),h/32**.5@plan["plan"]+plan["offset"]]
    mac+=54*32+32*16
    assert np.all(mac==START)
    limit=n*(cap-START)
    now=perf_counter_ns()
    provisional,reserved,value=frontier(scores,INCREMENT,limit)
    start_ns=perf_counter_ns()-now
    gap1=relaxation(scores,INCREMENT,limit)-value
    assert gap1>=-1.e-9
    first=A[provisional]
    indices=np.flatnonzero(first)
    second=np.zeros(n,int)
    extra=reserved if strict else limit
    remaining=extra-int(np.sum(LANE[first]))-len(indices)*STAGE
    assert remaining>=0
    next_ns=0
    gap2=0.

    def revise(hidden,picture,actions):
        for j,width in enumerate(WIDTH):
            take=actions[indices]==j+1
            if take.any():
                group=indices[take]
                out[j][group]=g.raw(p,prep,hidden[take],picture[take],j)
                mac[group]+=32*width

    def decide(hidden,aux):
        nonlocal next_ns,gap2
        obs=np.c_[hidden/32**.5,aux]
        values=np.zeros((len(indices),5))
        for j in range(4):
            active=first[indices]==j+1
            if active.any():
                values[active]=obs[active]@p["conditional"][j]+p["intercept"][j]
        mac[indices]+=56*5
        values[IND[first[indices]]<0]=-np.inf
        now=perf_counter_ns()
        pick,spent,benefit=exact(values,LANE,remaining,strict)
        next_ns=perf_counter_ns()-now
        gap2=relaxation(values,LANE,remaining,strict)-benefit
        assert gap2>=-1.e-9
        second[indices]=pick

    if len(indices):
        revise(h[indices],image[indices],first)
        if clock=="committed":
            decide(h[indices],summary[indices])
        z,image,summary=observe(prep,words[indices],a[indices],v[indices],2)
        h,ad=advance(p,"event",2,h[indices],ad[indices],z)
        mac[indices]+=54*32
        if clock=="feedback":
            decide(h,summary)
        revise(h,image,second)
    paths=IND[first,second]
    for j in range(1,4):
        out[j]=np.rint(out[j].clip(0.,1.)*255.)/255.
    assert np.all(paths>=0) and np.array_equal(mac,START+INCREMENT[paths])
    assert int(mac.sum())<=n*cap
    if strict:
        assert int(mac.sum())==n*START+reserved
    metrics=dict(start_ns=start_ns,next_ns=next_ns,gap1=gap1,gap2=gap2,
                 remaining=remaining,reserved=reserved)
    return out,paths,mac,provisional,metrics
