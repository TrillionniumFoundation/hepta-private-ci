"""Finite-scenario recourse for two anonymous requests and one total linear-MAC budget."""
from spend import g,np,STAGE,WIDTH,INCREMENT,IND,A,B,observe,advance,inputs
from control import obs
from time import perf_counter_ns

PAIRING=(412513,412514,412515)
INITIAL=54*32*2+32*1664+32*4+56*12+32*64
CAP=80000
assert INITIAL==59552
MIDDLE=np.array([IND[j,0] for j in range(1,5)])
REFINE=np.flatnonzero(B>0)
assert len(REFINE)==12 and len(INCREMENT)==17
PAIRS=np.indices((len(A),len(A))).reshape(2,-1).T
GROUP=5*A[PAIRS[:,0]]+A[PAIRS[:,1]]
TOTAL=2*INITIAL+INCREMENT[PAIRS].sum(1)


def bank(models,prep,policy,train):
    actors,x,_=g.packet(train)
    assert max(actors)<48 and len(actors)>=64
    z=inputs(prep,x)
    p=models["feedback"]
    hs=g.roll(p,"event",z)
    keys=hs[1][0]/32**.5
    late=obs(z,hs[2][0],2)
    idx=np.random.default_rng(412513).choice(len(keys),size=64,replace=False)
    memory=dict(first=policy["plan"][:,MIDDLE-1],offset=policy["offset"][MIDDLE-1],
                neighbors=keys[idx].T,norm=.5*np.sum(keys[idx]**2,axis=1))
    for clock in models:
        params=models[clock]
        coef=params["conditional"][A[REFINE]-1,:,B[REFINE]].T
        bias=params["intercept"][A[REFINE]-1,B[REFINE]]
        if clock=="committed":
            memory.update(early=coef,bias=bias)
        elif clock=="feedback":
            memory["continuations"]=late[idx]@coef+bias
    return memory


def forecast(memory,h,summary):
    mid=h/32**.5
    # Omitting the query norm leaves the same nearest neighbors.
    distance_score=mid@memory["neighbors"]-memory["norm"]
    neighbors=np.argsort(-distance_score,axis=1,kind="stable")[:,:8]
    reserve=np.c_[np.zeros(2),mid@memory["first"]+memory["offset"]]
    early=np.c_[mid,summary]@memory["early"]+memory["bias"]
    late=memory["continuations"][neighbors]
    values=np.broadcast_to(reserve[:,None,A],(2,8,len(A))).copy()
    values[:,:,REFINE]+=.5*(early[:,None,:]+late)
    current=np.zeros((2,len(A)))
    current[:,REFINE]=early
    return values,current


def solve(values,adaptive,strict,cap=CAP):
    """Return the precommitted first actions, then the menu for the later observation."""
    allowed=np.flatnonzero(TOTAL<=2*cap)
    if not len(allowed):
        raise ValueError("infeasible pair cap")
    mean=values.mean(1)
    expected=mean[0,PAIRS[:,0]]+mean[1,PAIRS[:,1]]
    base=allowed[np.argmax(expected[allowed])]
    if strict:
        allowed=allowed[TOTAL[allowed]==TOTAL[base]]
    initial=GROUP[base]
    group=initial
    premium=0.
    choice_gain=0.
    if adaptive:
        order=allowed[np.argsort(GROUP[allowed],kind="stable")]
        group_ids,starts=np.unique(GROUP[order],return_index=True)
        routes=PAIRS[order]
        # A row is one pair of full paths. A column is one joint future scenario.
        scenarios=(values[0].T[routes[:,0],:,None]+values[1].T[routes[:,1],None,:]).reshape(len(order),-1)
        continuation=np.maximum.reduceat(scenarios,starts,axis=0).mean(1)
        fixed=int(np.flatnonzero(group_ids==initial)[0])
        optimum=int(np.argmax(continuation))
        if continuation[optimum]>continuation[fixed]+1.e-13:
            group=group_ids[optimum]
        premium=float((continuation[fixed]-expected[base])/2)
        choice_gain=float((continuation[optimum]-continuation[fixed])/2)
        assert min(premium,choice_gain)>-1.e-11
    menu=PAIRS[allowed[GROUP[allowed]==group]]
    return A[menu[0]],menu,int(TOTAL[base]),premium,choice_gain


def choose(p,h,summary,active,first,menu,early):
    # For each active request only the conditional matrix of its own first action is run.
    benefits=np.zeros((2,5))
    if len(active):
        observation=np.c_[h/32**.5,summary]
        for i,j in enumerate(active):
            idx=first[j]-1
            benefits[j]=observation[i]@p["conditional"][idx]+p["intercept"][idx]
    score=early[0,menu[:,0]]+benefits[0,B[menu[:,0]]]+early[1,menu[:,1]]+benefits[1,B[menu[:,1]]]
    return menu[int(score.argmax())]


def deliver(p,prep,memory,words,a,v,adaptive,strict,cap=CAP):
    started=perf_counter_ns()
    if len(words)!=2 or a.shape!=(2,20,40) or v.shape!=(2,5,10,10):
        raise ValueError("two prefix records required")
    mac=np.zeros(2,int)
    words=np.asarray(words)
    z,image,_=observe(prep,words,a[:,:4],v[:,:1],0)
    h,ad=advance(p,"event",0,np.zeros((2,32)),np.zeros((2,32)),z)
    out=[g.raw(p,prep,h,image,j) for j in range(4)]
    mac+=54*32+32*sum(WIDTH)
    z,image,summary=observe(prep,words,a[:,:12],v[:,:3],1)
    h,ad=advance(p,"event",1,h,ad,z)
    mac+=54*32
    then=perf_counter_ns()
    forecasted,early=forecast(memory,h,summary)
    mac+=32*4+56*12+32*64
    first,menu,reserved,premium,choice_gain=solve(forecasted,adaptive,strict,cap)
    planning=perf_counter_ns()-then
    assert np.all(mac==INITIAL)
    active=np.flatnonzero(first)

    def revise(hidden,picture,actions):
        for j,d in enumerate(WIDTH):
            selected=actions[active]==j+1
            if selected.any():
                group=active[selected]
                out[j][group]=g.raw(p,prep,hidden[selected],picture[selected],j)
                mac[group]+=32*d

    if len(active):
        revise(h[active],image[active],first)
        z,image,summary=observe(prep,words[active],a[active],v[active],2)
        h,ad=advance(p,"event",2,h[active],ad[active],z)
        mac[active]+=54*32
    then=perf_counter_ns()
    paths=choose(p,h,summary,active,first,menu,early)
    planning+=perf_counter_ns()-then
    mac[active]+=56*5
    if len(active):
        revise(h,image,B[paths])
    for j in range(1,4):
        out[j]=np.rint(out[j].clip(0.,1.)*255.)/255.
    wall=perf_counter_ns()-started
    assert np.array_equal(mac,INITIAL+INCREMENT[paths])
    assert int(mac.sum())<=cap*2
    if strict:
        assert int(mac.sum())==reserved
    stats=dict(planning_ns=planning,wall_ns=wall,premium=premium,choice_gain=choice_gain,
               reserved=reserved)
    return out,paths,mac,stats
