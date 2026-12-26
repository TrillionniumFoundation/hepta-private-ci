"""Primal-dual assignment and causal inference with hard per-batch branch quotas."""
from control import g,np,WIDTH,A,B,IND,BRANCHES,MAC
from deployment import observe,advance
from time import perf_counter_ns

BALANCED=np.array([int((min(a,b),max(a,b)) in ((1,2),(1,4),(2,3),(3,4))) for a,b in BRANCHES])
assert BALANCED.sum()==8


def allocate(n,weights):
    weights=np.asarray(weights)
    if n<=0 or weights.shape!=A.shape or np.any(weights<0) or not weights.sum():
        raise ValueError("nonnegative path weights and positive batch required")
    if weights.dtype.kind not in "iu":
        raise ValueError("expected integral counts")
    floors,remainder=np.divmod(n*weights,weights.sum())
    order=np.lexsort((np.arange(len(A)),-remainder))
    floors[order[:int(n-floors.sum())]]+=1
    assert floors.sum()==n
    return floors.astype(int)


def assignment(scores,counts):
    """Maximize sum of logits with exact column multiplicities, verify both dual inequalities."""
    n,m=scores.shape
    if counts.shape!=(m,) or counts.dtype.kind not in "iu" or counts.sum()!=n or np.any(counts<0):
        raise ValueError("infeasible assignment")
    if not n or not np.isfinite(scores).all():
        raise ValueError("nonempty finite scores required")
    slots=np.repeat(np.arange(m),counts)
    costs=-scores[:,slots]
    # One-based Hungarian algorithm. Column zero is a temporary unmatched root.
    u=[0.]*(n+1)
    v=[0.]*(n+1)
    owner=[0]*(n+1)
    parent=[0]*(n+1)
    table=costs.tolist()
    for row in range(1,n+1):
        owner[0]=row
        current=0
        best=[float("inf")]*(n+1)
        used=[False]*(n+1)
        while owner[current]:
            used[current]=True
            source=owner[current]
            dist=table[source-1]
            step=float("inf")
            for j in range(1,n+1):
                if not used[j]:
                    cost=dist[j-1]-u[source]-v[j]
                    if cost<best[j]:
                        best[j]=cost
                        parent[j]=current
                    if best[j]<step:
                        step=best[j]
                        dest=j
            for j in range(n+1):
                if used[j]:
                    u[owner[j]]+=step
                    v[j]-=step
                else:
                    best[j]-=step
            current=dest
        while current:
            previous=parent[current]
            owner[current]=owner[previous]
            current=previous
    ix=np.array(owner[1:])-1
    assert np.array_equal(np.sort(ix),np.arange(n))
    choices=np.empty(n,int)
    choices[ix]=slots
    assert np.array_equal(np.bincount(choices,minlength=m),counts)
    reduced=costs-np.array(u[1:])[:,None]-np.array(v[1:])[None,:]
    primal=float(costs[ix,np.arange(n)].sum())
    dual=float(sum(u[1:])+sum(v[1:]))
    gap=max(abs(primal-dual),float(-reduced.min()),float(abs(reduced[ix,np.arange(n)]).max()))
    assert gap<1.e-9
    return choices,gap


def execute_quota(p,prep,mode,clock,words,a,v,quotas):
    words=np.asarray(words)
    n=len(words)
    if a.shape!=(n,20,40) or v.shape!=(n,5,10,10) or quotas.shape!=A.shape:
        raise ValueError("prefix or quota shape")
    if quotas.sum()!=n or np.any(quotas<0) or quotas.dtype.kind not in "iu":
        raise ValueError("infeasible quotas")
    if clock not in ("feedback","committed"):
        raise ValueError(clock)
    table=np.zeros((5,5),int)
    table[A,B]=quotas
    width=len(p["threshold"])
    assert width==32
    adapt=np.zeros((n,width))
    z,image,_=observe(prep,words,a[:,:4],v[:,:1],0)
    h,adapt=advance(p,mode,0,np.zeros_like(adapt),adapt,z)
    outputs=[g.raw(p,prep,h,image,j) for j in range(4)]
    mac=np.full(n,54*width+width*sum(WIDTH),int)
    z,image,aux=observe(prep,words,a[:,:12],v[:,:3],1)
    h,adapt=advance(p,mode,1,h,adapt,z)
    policy=np.c_[h/width**.5,aux]
    first_logits=policy@p["first"]+p["prior"]
    mac+=54*width+5*policy.shape[1]
    now=perf_counter_ns()
    first,gap=assignment(first_logits,table.sum(1))
    ns=perf_counter_ns()-now
    rows=np.flatnonzero(first)
    second=np.zeros(n,int)

    def choose(obs):
        nonlocal ns,gap
        if "conditional" in p:
            logits=np.empty((len(rows),5))
            for j in range(4):
                active=first[rows]==j+1
                if active.any():
                    logits[active]=obs[active]@p["conditional"][j]+p["intercept"][j]
        else:
            logits=obs@p["second"]+p["bias"][first[rows]-1]
        mac[rows]+=5*obs.shape[1]
        now=perf_counter_ns()
        for k in range(1,5):
            selected=first[rows]==k
            if selected.any():
                act,delta=assignment(logits[selected],table[k])
                second[rows[selected]]=act
                gap=max(gap,delta)
        ns+=perf_counter_ns()-now

    def revise(hidden,picture,actions):
        for j,d in enumerate(WIDTH):
            selected=actions[rows]==j+1
            if selected.any():
                outputs[j][rows[selected]]=g.raw(p,prep,hidden[selected],picture[selected],j)
                mac[rows[selected]]+=width*d

    if len(rows):
        revise(h[rows],image[rows],first)
        if clock=="committed":
            choose(policy[rows])
        z,image,aux=observe(prep,words[rows],a[rows],v[rows],2)
        h,adapt=advance(p,mode,2,h[rows],adapt[rows],z)
        mac[rows]+=54*width
        if clock=="feedback":
            choose(np.c_[h/width**.5,aux])
        revise(h,image,second)
    for j in range(1,4):
        outputs[j]=np.rint(outputs[j].clip(0.,1.)*255.)/255.
    paths=IND[first,second]
    assert np.all(paths>=0)
    assert np.array_equal(np.bincount(paths,minlength=len(A)),quotas)
    assert np.array_equal(mac,MAC[paths]) and mac.sum()==MAC@quotas
    return outputs,paths,mac,gap,ns
