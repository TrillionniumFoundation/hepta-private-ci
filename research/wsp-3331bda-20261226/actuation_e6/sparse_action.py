"""Sparse dynamic actuation for robust early submission on the original E6."""
from functools import lru_cache
from certificate import (MARGIN, choose, interval, possible, action, RADIUS, LABELS,
                         F, BASE, CTX, NONE, FAIL, MODEL, next_state, PIN,
                         codec, np, sha256, math, json, Counter, evidence, weight, orbit)
from policy import context, inputs, copy, time
import random

SIZES=(1,2,4)
SOLVERS=("direct","gradient")
NAMES=("e6","positive","mix","belief_2")+tuple(f"{s}_{k}" for s in SOLVERS for k in SIZES)


def bernoulli(q,bit):
    """Compare an iid stream of fair bits with a rational threshold, without rounding."""
    if not isinstance(q,F) or not 0<=q<=1:
        raise ValueError("expected exact probability")
    a,b=q.numerator,q.denominator
    if a==b:
        return 1
    while a:
        high,a=divmod(2*a,b)
        u=bit()
        if type(u) is not int or u not in (0,1):
            raise ValueError("expected one fair bit")
        if u!=high:
            return high
    return 0


@lru_cache(None)
def allocations(k,legal):
    if len(legal)==1:
        return ((k if legal[0] else 0,),) if legal[0] or k==0 else ()
    return tuple((i,)+extra for i in range(k+1) if legal[0] or i==0
                 for extra in allocations(k-i,legal[1:]))


def scalar(sz,qs,counts,S,solver):
    """Convex epigraph solution, counts gives word budgets for Q1,Q2,Q3,z."""
    factors=[(v,1./S[k]) for v,k in zip(qs,counts[:3]) if k]
    lower=max([0.]+[v for v,k in zip(qs,counts[:3]) if not k])
    b=counts[3]
    upper=min(max(qs),math.tanh(.5*(sz+RADIUS*math.sqrt(S[b])))-MARGIN)
    if lower>upper:
        return
    if not b:
        t=upper
    elif lower==upper:
        t=lower
    else:
        def derivative(t):
            x=t+MARGIN
            return (max(0.,2*math.atanh(x)-sz)*2/(1-x*x)/S[b]
                    -sum(max(v-t,0.)*c for v,c in factors))
        if solver=="direct":
            lo,hi=lower,upper
            for _ in range(60):
                mid=(lo+hi)/2
                if derivative(mid)>0:
                    hi=mid
                else:
                    lo=mid
            t=(hi+lo)/2
        else:
            assert solver=="gradient"
            x=upper+MARGIN
            L=(4+max(0.,2*math.atanh(x)-sz)*4*x)/((1-x*x)**2*S[b])
            L+=sum(c for _,c in factors)
            t=upper
            for _ in range(128):
                t=max(lower,min(upper,t-derivative(t)/L))
    gaps=[max(v-t,0.) if k else 0. for v,k in zip(qs,counts[:3])]
    gaps.append(max(2*math.atanh(t+MARGIN)-sz,0.) if b else 0.)
    cost=sum(g*g/S[k] for g,k in zip(gaps,counts) if k)
    return cost,counts,gaps


def support(public,state,pred,classes,k,solver):
    legal=tuple(CTX.legal(public,state)[1:4])+(True,)
    qs=tuple(v if ok else -1. for v,ok in zip(pred["q"][1:4],legal[:3]))
    assert max(qs)>=0.
    h=inputs(public,state,pred)
    idx=np.argsort(-abs(h),kind="stable")[:k]
    ss=np.r_[0.,np.cumsum(h[idx]**2)].tolist()
    assert ss[1]==1.
    out={}
    for y in classes:
        sign=2*y-1
        best=None
        for counts in allocations(k,legal):
            trial=scalar(sign*pred["logit"],qs,counts,ss,solver)
            if trial is not None and (best is None or trial[0]<best[0]):
                best=trial
            if counts[-1]==k and trial is not None:
                out[("belief",y)]=trial
        if best is not None:
            out[("joint",y)]=best
    proposals={}
    for (kind,y),trial in out.items():
        cost,counts,gaps=trial
        if cost>RADIUS**2:
            continue
        d=[]
        for row,(count,gap) in enumerate(zip(counts,gaps)):
            if gap:
                sign=(2*y-1) if row==3 else -1
                for j in idx[:count]:
                    d.append((row,int(j),float(sign*gap*h[j]/ss[count])))
        proposals[kind,y]=(d,cost)
    return proposals


def actuate(public,state,proposal,y):
    """A private actor copy. Every changed word is restored, even on exception."""
    d,cost=proposal
    actor=copy.copy(BASE)
    actor.network=dict(BASE.network,w2=BASE.network["w2"].copy(),b2=BASE.network["b2"].copy())
    original=[]
    receipt=[]
    total=F(0)
    try:
        for row,j,delta in d:
            name,loc=("b2",row) if j==48 else ("w2",(row,j))
            arr=actor.network[name]
            old=float(arr[loc])
            word=float(json.loads(codec.canonical(old+delta)))
            total+=(F(word)-F(old))**2
            original.append((arr,loc,old))
            arr[loc]=word
            receipt.append((row,j,word))
        if total>F(25,64):
            return
        assert abs(float(total)-cost)<1.e-13
        pred=actor.predict(public,state)
        legal=CTX.legal(public,state)
        gap=pred["q"][4+y]-max(v for v,k in zip(pred["q"][:4],legal) if k)
        if gap<MARGIN/2 or action(public,state,pred)!=4+y:
            return
        return receipt
    finally:
        for arr,loc,old in reversed(original):
            arr[loc]=old
        for name in ("w2","b2"):
            assert np.array_equal(actor.network[name].view("u8"),BASE.network[name].view("u8"))


def options(public,state,pred,leaves,stats,solvers=SOLVERS,budgets=SIZES):
    positive={y for path,y,_ in leaves if weight(public,path)>0}
    out={}
    if len(positive)==1:
        q=F(next(iter(positive)))
        out["positive"]=(q,None)
    else:
        lo,hi=interval(public,state,leaves,stats)
        q=choose(lo,hi,pred["belief"])
        if q is None:
            return out
    out["mix"]=(q,None)
    stats["certificates"]+=1
    cls=possible(q)
    stats["random_certificates"]+=int(len(cls)==2)
    for solver in solvers:
        chosen=None
        belief=None
        for k in range(1,max(budgets)+1):
            if chosen is None or (k<=2 and solver=="direct" and belief is None):
                start=time.process_time_ns()
                sets=support(public,state,pred,cls,k,solver)
                stats[solver+"_time_ns"]+=time.process_time_ns()-start
                for kind in ("joint","belief"):
                    if kind=="belief" and (solver!="direct" or belief is not None or k>2):
                        continue
                    if kind=="joint" and chosen is not None:
                        continue
                    if all((kind,y) in sets for y in cls):
                        trials={y:sets[kind,y] for y in cls}
                        if all(actuate(public,state,trial,y) is not None for y,trial in trials.items()):
                            if kind=="joint":
                                chosen=trials
                            else:
                                belief=trials
            if k in budgets and chosen is not None:
                out[f"{solver}_{k}"]=(q,chosen)
            if solver=="direct" and k==2 and belief is not None:
                out["belief_2"]=(q,belief)
    return out


def descendants(public,state,prefix,hook,terminal):
    pred=BASE.predict(public,state)
    a=action(public,state,pred)
    if a in LABELS:
        terminal.append((prefix,state,a-4))
        return [((),a-4,F(0))]
    assert a in (1,2,3)
    due=CTX.due_request(public,state,a)
    rows=[]
    for e in ((NONE,) if due is None else (FAIL,0,1)):
        child=next_state(public,state,a,e)
        step=(a,e)
        cost=F(child["charges"])-F(state["charges"])
        assert cost>=0
        for suffix,y,fee in descendants(public,child,prefix+(step,),hook,terminal):
            rows.append(((step,)+suffix,y,cost+fee))
    if hook is not None:
        hook(prefix,state,pred,rows)
    return rows


def online(public,state,k=2,bit=None):
    """Use only the supplied prefix. The return value is the action id."""
    if k not in SIZES:
        raise ValueError("unsupported budget")
    pred=BASE.predict(public,state)
    original=action(public,state,pred)
    if original in LABELS:
        return original
    leaves=descendants(public,state,(),None,[])
    choice=options(public,state,pred,leaves,Counter(),("direct",),(k,)).get(f"direct_{k}")
    if choice is None:
        return original
    q,trials=choice
    if bit is None:
        rng=random.SystemRandom()
        bit=lambda:rng.getrandbits(1)
    y=bernoulli(q,bit)
    assert actuate(public,state,trials[y],y) is not None
    return 4+y


def create(args):
    i,p,stress=args
    public=next(orbit(p,stress))
    stats=Counter()
    plans={}
    audit=[]
    def hook(prefix,state,pred,leaves):
        out=options(public,state,pred,leaves,stats)
        plans[prefix]=(state["charges"],out)
        if out:
            audit.append((prefix,[(name,str(q),obj) for name,(q,obj) in out.items()]))
        for k in SIZES:
            u,v=f"direct_{k}",f"gradient_{k}"
            stats[f"eligibility_diff_{k}"]+=int((u in out)!=(v in out))
            if u in out and v in out:
                for y,(_,value) in out[u][1].items():
                    diff=out[v][1][y][1]-value
                    assert diff>=-1.e-12
                    stats["largest_cost_gap"]=max(stats["largest_cost_gap"],abs(diff))
        if i<3 or ("mix" in out and len(possible(out["mix"][0]))==2):
            for forced in (0,1):
                got=online(public,state,2,lambda:forced)
                if "direct_2" in out:
                    q=out["direct_2"][0]
                    expected=4+bernoulli(q,lambda:forced)
                else:
                    expected=action(public,state,pred)
                assert got==expected
                stats["online_checks"]+=1
    terminal=[]
    descendants(public,CTX.initial(public),(),hook,terminal)
    keys,rows=[],[]
    for path,state,y in terminal:
        keys.append(evidence(state))
        row=[weight(public,path)]
        choices={}
        for end in range(len(path)):
            fee,opts=plans[path[:end]]
            for name,(q,trials) in opts.items():
                if name not in choices:
                    cost=max([len(d) for d,_ in trials.values()]) if trials else 0
                    choices[name]=(end+1,fee,float(q),cost)
        for name in NAMES:
            row.extend(choices.get(name,(len(path)+1,state["charges"],float(y),0)))
        rows.append(row)
    assert sha256(codec.canonical(MODEL["network"])).hexdigest()==PIN
    digest=sha256(context.canonical([public,keys,rows,audit]).encode()).hexdigest()
    return dict(i=i,public=public,keys=keys,rows=rows,stats=stats,sha=digest)
