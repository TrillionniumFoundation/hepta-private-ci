"""First opportunity to stop, with a distribution-free conditional loss bound.

Only a known observation channel and the public, unedited E6 are used. The
external sign path is universally quantified. It is not an argument to decide().
"""
from functools import lru_cache
from policy import (F, BASE, DYNAMIC, CTX, NONE, FAIL, MODEL, RADIUS, LABELS, codec,
                    PIN, next_state, sha256, np, math, itertools, Counter, json, context,
                    orbit, evidence, weight)
from edits import action

NAMES=("e6","suffix","unanimous","positive","det","mix","common","channel",
       "bias_det","bias","gradient")
MARGIN=2.**-16


@lru_cache(maxsize=32)
def channel(r):
    mat=np.asarray([[r,1-r],[1-r,r]])@np.asarray(MODEL["confusion"])
    out=[]
    for a,b in mat:
        v,w=F(float(a)),F(float(b))
        assert v>0 and w>0 and abs(v+w-1)<1.e-12
        out.append((v/(v+w),w/(v+w)))
    return tuple(out)


def cap(losses,prob):
    """Maximum admissible probability of immediate error, on one latent path."""
    assert sum(prob)==1 and min(losses)>=-1
    knots={F(-1)}|{l for l in losses if l<1}
    return min([F(1)]+[sum(p*max(l-t,0) for l,p in zip(losses,prob))/(1-t)
                     for t in knots])


def interval(public,state,leaves,stats):
    """Leaf = (local path, terminal 0/1, remaining fee)."""
    end=state["tick"]
    failure=F(public["failure_probability"])
    rows=[]
    ticks={6}
    for path,label,fee in leaves:
        w=F(1)
        emissions=[]
        for i,(_,e) in enumerate(path,end+1):
            if e==NONE:
                continue
            if e==FAIL:
                w*=failure
            else:
                w*=1-failure
                table=channel(public["reliability"][i-1])
                emissions.append((i,(table[0][e],table[1][e])))
                ticks.add(i)
        rows.append((label,fee,w,emissions))
    lo,hi=F(0),F(1)
    ticks=sorted(ticks)
    for sign in itertools.product((0,1),repeat=len(ticks)):
        word=dict(zip(ticks,sign))
        label=word[6]
        losses,prob=[],[]
        for y,fee,w,terms in rows:
            for i,data in terms:
                w*=data[word[i]]
            prob.append(w)
            losses.append(fee+(-1 if y==label else 1))
        bound=cap(losses,prob)
        if label:
            lo=max(lo,1-bound)
        else:
            hi=min(hi,bound)
        stats["latent_paths_checked"]+=1
    return lo,hi


def choose(lo,hi,p):
    """For q=P(submit 1), prefer no auxiliary randomization when possible."""
    if lo>hi:
        return
    if not lo and hi==1:
        return F(int(p>.5))
    if lo==0:
        return F(0)
    if hi==1:
        return F(1)
    return max(lo,min(F(p),hi))


def possible(q):
    return (0,1) if 0<q<1 else (int(q),)


def inverse(z,sign,threshold):
    if threshold>=1.:
        return sign*RADIUS
    return sign*min(RADIUS,max(0.,2*math.atanh(threshold)-sign*z))


def gradient(z,sign,threshold):
    d=0.
    for _ in range(256):
        t=math.tanh(.5*(z+d))
        u=min(0.,sign*t-threshold)
        # Step 2 on .5 * min(0, s*t - threshold)^2.
        d=max(-RADIUS,min(RADIUS,d-u*sign*(1-t*t)))
    return d


def probe_bias(public,state,pred,sign,target,solver):
    d=solver(pred["logit"],sign,target)
    old=float(BASE.network["b2"][3])
    word=float(json.loads(codec.canonical(old+d)))
    assert abs(F(word)-F(old))<=F(5,8)
    try:
        DYNAMIC.network["b2"][3]=word
        out=DYNAMIC.predict(public,state)
        assert out["q"][:4]==pred["q"][:4]
        achieved=out["q"][4+int(sign>0)]
        error=max(0.,target-achieved)
        if achieved>=target-MARGIN/2 and action(public,state,out)==4+int(sign>0):
            return word-old,error,True
        return word-old,error,False
    finally:
        DYNAMIC.network["b2"][3]=old
        assert np.array_equal(BASE.network["b2"],DYNAMIC.network["b2"])


def external(public,state,pred,sign,target,shared):
    index=4+int(sign>0)
    gap=max(0.,target-pred["q"][index])
    if shared:
        if (sign>0)!=(pred["belief"]>.5):
            return
        delta=[gap,gap]
    else:
        delta=[0.,0.]
        delta[index-4]=gap
    delta=json.loads(codec.canonical(delta))
    if sum(F(x)**2 for x in delta)>F(25,64):
        return
    scores=list(pred["q"])
    scores[4]+=delta[0]
    scores[5]+=delta[1]
    if scores[index]>=target-MARGIN/2 and action(public,state,dict(q=scores))==index:
        return tuple(delta)


def decide(public,state,pred,leaves,stats):
    """All candidate actions available at this prefix. No sampled future outcomes."""
    labels={row[1] for row in leaves}
    positive={row[1] for row in leaves if weight(public,row[0])>0}
    if len(positive)==1:
        # Every positive outcome has the same label. It's trivially safe to submit.
        q=F(next(iter(positive)))
        lo=hi=q  # sufficient subset, not asserted necessary in this case
        stats["positive_unanimous"]+=1
    else:
        lo,hi=interval(public,state,leaves,stats)
        q=choose(lo,hi,pred["belief"])
        if q is None:
            stats["blocked_nodes"]+=1
            return {},None
        stats["constant_nodes" if q in (0,1) else "random_nodes"]+=1
    assert lo<=q<=hi
    out=dict(mix=q)
    if q in (0,1):
        out["det"]=q
    if len(positive)==1:
        out["positive"]=q
    if len(labels)==1:
        out["unanimous"]=q
    if len(leaves)==1:
        out["suffix"]=q
    legal=CTX.legal(public,state)
    maximum=max(v for v,k in zip(pred["q"][:4],legal) if k)
    target=maximum+MARGIN
    receipts={}
    for shared,name in [(True,"common"),(False,"channel")]:
        words=[external(public,state,pred,2*y-1,target,shared) for y in possible(q)]
        if None not in words:
            out[name]=q
            receipts[name]=words
    before=0.
    for name,solver in (("bias",inverse),("gradient",gradient)):
        trials=[probe_bias(public,state,pred,2*y-1,target,solver) for y in possible(q)]
        loss=.5*sum(error**2 for _,error,_ in trials)
        stats["trials_"+name]+=len(trials)
        stats["loss_"+name]+=loss
        if name=="bias":
            before=loss
        else:
            assert loss>=before-2.e-13
            stats["max_loss_gap"]=max(stats["max_loss_gap"],abs(loss-before))
        if all(t[2] for t in trials):
            out[name]=q
            receipts[name]=[d for d,_,_ in trials]
            if name=="bias" and q in (0,1):
                out["bias_det"]=q
    stats["bias_gradient_discrepancies"]+=int(("bias" in out)!=("gradient" in out))
    return out,dict(lo=str(lo),hi=str(hi),q=str(q),words=receipts)


def create(inputs):
    idx,p,stress=inputs
    public=next(orbit(p,stress))
    stats=Counter()
    proofs=[]
    options={}
    terminal=[]
    witness={}
    def visit(state,prefix):
        pred=BASE.predict(public,state)
        a=action(public,state,pred)
        if a in LABELS:
            terminal.append((prefix,state,a-4))
            return [((),a-4,F(0))]
        assert a in (1,2,3)
        due=CTX.due_request(public,state,a)
        rows=[]
        for event in ((NONE,) if due is None else (FAIL,0,1)):
            child=next_state(public,state,a,event)
            fee=F(child["charges"])-F(state["charges"])
            assert fee>=0
            for suffix,label,extra in visit(child,prefix+((a,event),)):
                rows.append((((a,event),)+suffix,label,fee+extra))
        stats["visited"]+=1
        out,receipt=decide(public,state,pred,rows,stats)
        options[prefix]=(state["charges"],out)
        if receipt is not None:
            proofs.append((prefix,receipt))
            if "positive" not in out and weight(public,prefix)>0:
                typ="constant" if "det" in out else "random"
                if typ not in witness:
                    witness[typ]=dict(idx=idx,prefix=prefix,certificate=receipt,
                        paths=[(p,y,float(fee)) for p,y,fee in rows])
        return rows
    visit(CTX.initial(public),())
    keys,rows=[],[]
    for path,state,label in terminal:
        keys.append(evidence(state))
        result={}
        for end in range(len(path)):
            fee,available=options[path[:end]]
            for name,q in available.items():
                if name not in result:
                    result[name]=(end+1,fee,float(q))
        baseline=(len(path)+1,state["charges"],float(label))
        row=[weight(public,path)]
        for name in NAMES:
            calls,fee,q=result.get(name,baseline)
            assert calls<=baseline[0] and 0<=fee<=baseline[1]
            row.extend((calls,fee,q))
        rows.append(row)
    assert sha256(codec.canonical(MODEL["network"])).hexdigest()==PIN
    digest=sha256(context.canonical([public,keys,rows,proofs]).encode()).hexdigest()
    return dict(idx=idx,public=public,keys=keys,rows=rows,stats=stats,witness=witness,sha=digest)
