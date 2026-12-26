"""E6 terminal interventions with identical evidence, no held-out simulator."""
from pathlib import Path
import copy
import itertools
import math
import sys
import os
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"innovation_e6"))
from edits import (BASE, CTX, MODEL, OWN, PIN, BASE_WORDS, NONE, FAIL, LABELS, tree,
                   inputs, write_rows, codec, context, np, json, F, sha256,
                   time, Counter, worlds, next_state)

assert "nominal_raw" not in MODEL
D=worlds.DOMAIN
RADIUS=(5/8)*(1-2.**-40)
RIDGE=2.**-10
STATIC = {}
NVAR = 27
BASE_NAMES=("e6","half_gap","common","one_bias","two_channels","raw_mean",
            "agreement","bank","direct","gradient")
NAMES = BASE_NAMES+("clock_only","whole","whole_grad")
DYNAMIC = copy.copy(BASE)
DYNAMIC.network=dict(BASE.network,b2=BASE.network["b2"].copy())


def orbit(p, stress):
    def rotate(name, q, delta):
        return D[name][(D[name].index(q)+delta)%3]
    for a,b,c in itertools.product(range(3),repeat=3):
        prices=[rotate("read_price",v,a) for v in p["read_price"]]
        yield dict(p,
          read_price=[y*1.5 for y in prices] if stress else prices,
          latency_price=.03 if stress else rotate("latency_price",p["latency_price"],a),
          repair_price=.1 if stress else rotate("repair_price",p["repair_price"],a),
          reliability=[rotate("reliability",r,b if i%2==0 else c)
                       for i,r in enumerate(p["reliability"])],
          failure_probability=.4 if stress else p["failure_probability"],
          read_delay=[2]*6 if stress else p["read_delay"])


def evidence(state):
    return tuple((h["observation_tick"], h["reliability"], h["observation"])
                 for h in state["history"])


def weight(p, path):
    f=p["failure_probability"]
    return f**sum(e==FAIL for _,e in path)*(1-f)**sum(e in (0,1) for _,e in path)


def likelihoods(law, p, keys):
    """P(observed success sequence), P(Y=1 | sequence). Failure factors separate."""
    u=law.initial_mass(p["prior_distance"])
    matrices=[law.transition(dt,drive) for dt,drive in zip(p["duration"],p["drive"])]
    emission={}
    rows=[]
    for key in keys:
        observed={t:(r,y) for t,r,y in key}
        mass=u
        for t,matrix in enumerate(matrices,1):
            mass=mass@matrix
            if t in observed:
                r,y=observed[t]
                if r not in emission:
                    emission[r]=law.emission(r,MODEL["confusion"])
                mass=mass*emission[r][:,y]
        total=float(mass.sum())
        assert total>0.
        rows.append((total,float(mass[law.positive].sum()/total)))
    return np.array(rows)


def sigmoid(x):
    return BASE.sigmoid(x)


def logit(x):
    return np.log(x)-np.log1p(-x)


def project(z, p, w):
    """One interpolation factor for all members of an information class."""
    if w.sum()==0:
        return p.copy(),p.copy(),0.
    center=float(w@p/w.sum())
    target=np.full_like(p,center)
    d=target-p
    shifted=sigmoid(z+np.sign(d)*RADIUS)-p
    alpha=float(np.min(np.divide(shifted,d,out=np.ones_like(p),where=d!=0), initial=1.))
    assert 0<=alpha<=1
    after=p+alpha*d
    assert np.max(abs(logit(after)-z))<=RADIUS+1.e-13
    assert abs(w@(after-p))<2.e-13
    return target,after,alpha


def replay_observed(p, key):
    """Reconstruct the only path with exactly this successful-delivery history."""
    known={t:(r,y) for t,r,y in key}
    state=CTX.initial(p)
    path=[]
    while True:
        pred=BASE.predict(p,state)
        a=int(np.argmax(np.where(CTX.legal(p,state),pred["q"],-np.inf)))
        if a in LABELS:
            if evidence(state)!=key:
                return
            return tuple(path),pred["belief"],weight(p,path)
        assert a in (1,2,3)
        due=CTX.due_request(p,state,a)
        event=NONE
        if due is not None:
            if due in known:
                r,event=known[due]
                if p["reliability"][due-1]!=r:
                    return
            else:
                event=FAIL
        path.append((a,event))
        state=next_state(p,state,a,event)


def group_world(p, stress, check=False):
    public=list(orbit(p,stress))
    records=[]
    groups={}
    for j,q in enumerate(public):
        seen=set()
        for path, state, label, pred in tree(q):
            key=evidence(state)
            assert key not in seen
            seen.add(key)
            groups.setdefault(key,[]).append(len(records))
            records.append((j,path,state,pred,weight(q,path)))
            assert label==4+int(pred["belief"]>.5)
    z=np.array([r[3]["logit"] for r in records])
    prob=np.array([r[3]["belief"] for r in records])
    ws=np.array([r[4] for r in records])
    expected,after=prob.copy(),prob.copy()
    keyid=np.empty(len(records),dtype=int)
    counts=Counter()
    for i,(key,idx) in enumerate(groups.items()):
        keyid[idx]=i
        expected[idx],after[idx],alpha=project(z[idx],prob[idx],ws[idx])
        counts["classes"]+=1
        counts["positive_classes"]+=int(ws[idx].sum()>0)
        counts["shrunk_classes"]+=int(0.<alpha<1.)
        counts["multi_support"]+=int(np.count_nonzero(ws[idx])>1)
        if check:
            online={j:replay_observed(q,key) for j,q in enumerate(public)}
            online={j:v for j,v in online.items() if v is not None}
            offline={records[k][0]:(records[k][1],records[k][3]["belief"],records[k][4])
                     for k in idx}
            assert online==offline
            counts["online_compatible_paths"] += len(offline)
    return public, records, list(groups), keyid, ws, expected, after, counts


def example(args):
    p,stress=args
    pub,records,keys,indices,w,_,after,_=group_world(p,stress)
    likelihood=likelihoods(OWN,p,keys)
    mass=w*likelihood[indices,0]/NVAR
    assert abs(mass.sum()-1)<1.e-10
    x=np.array([inputs(pub[j],s,y) for j,path,s,y,_ in records])
    z=np.array([r[3]["logit"] for r in records])
    target=logit(after)-z
    return x.T@(mass[:,None]*x), x.T@(mass*target), mass@(target**2), len(records)


def fit(samples):
    # All 1176 two-coordinate subproblems contain the one-coordinate choices.
    G,b,C,n=[sum(items) for items in zip(*samples)]
    G=G/len(samples)+RIDGE*np.eye(49)
    b,C=b/len(samples),float(C/len(samples))
    sites=np.array(list(itertools.combinations(range(49),2)))
    blocks=G[sites[:,:,None],sites[:,None,:]]
    rhs=b[sites]
    result={}
    report=dict(rows=n,baseline_objective=C,supports=len(sites))
    start=time.process_time()
    values,V=np.linalg.eigh(blocks)
    assert values.min()>=RIDGE-1.e-13
    y=np.einsum('kij,ki->kj',V,rhs)
    def reconstruct(mu):
        return np.einsum('kij,kj->ki',V,y/(values+mu[:,None]))
    mu=np.zeros(len(sites))
    x=reconstruct(mu)
    outside=np.linalg.norm(x,axis=1)>RADIUS
    if outside.any():
        lo,hi=mu.copy(),np.ones_like(mu)*16.
        assert np.max(np.linalg.norm(reconstruct(hi),axis=1))<=RADIUS
        for _ in range(70):
            mid=(lo+hi)/2
            need=np.linalg.norm(reconstruct(mid),axis=1)>RADIUS
            lo=np.where(need,mid,lo)
            hi=np.where(need,hi,mid)
        mu=np.where(outside,hi,mu)
        x=reconstruct(mu)
    def record(name,x,start):
        grad=np.einsum("kij,kj->ki",blocks,x)-rhs
        loss=C+np.sum(x*(grad-rhs),axis=1)
        winner=int(np.argmin(loss))
        update=np.zeros((1,49))
        update[0,sites[winner]]=x[winner]
        elapsed=time.process_time()-start
        actor,receipt=write_rows(3,update)
        actual=np.r_[actor.network["w2"][3],actor.network["b2"][3]]-BASE_WORDS[3]
        assert np.linalg.norm(actual)<=5/8 and np.count_nonzero(actual)<=2
        assert abs(C+actual@(G@actual-2*b)-loss[winner])<1.e-12
        report[name]=dict(support=sites[winner].tolist(),delta=x[winner].tolist(),
            objective=float(loss[winner]),cpu_s=elapsed,receipt=receipt,
            multiplier=float(mu[winner]) if name=="direct" else None,
            residual=float(np.linalg.norm(grad[winner]+mu[winner]*x[winner])))
        result[name]=update
        return loss
    exact=record("direct",x,start)
    start=time.process_time()
    # Fixed Hessian bounds from |h_i|<=1 on two coordinates and sum of masses 1.
    m,L=RIDGE,2.001+RIDGE
    momentum=(np.sqrt(L)-np.sqrt(m))/(np.sqrt(L)+np.sqrt(m))
    current=np.zeros_like(rhs)
    prev=current.copy()
    for _ in range(2048):
        look=current+momentum*(current-prev)
        gradient=np.einsum("kij,kj->ki",blocks,look)-rhs
        nxt=look-gradient/L
        nxt*=np.minimum(1.,RADIUS/np.maximum(1.e-15,np.linalg.norm(nxt,axis=1)))[:,None]
        prev,current=current,nxt
    loss=record("gradient",current,start)
    assert np.min(loss-exact)>-1.e-12
    report["worst_support_objective_gap"]=float(max(abs(loss-exact)))
    return result,report


def initialize(proposals):
    global STATIC
    STATIC={k:write_rows(3,d)[0] for k,d in proposals.items()}


def bias_patch(public,state,pred,target):
    """One in-memory b2 word. Save, replay the actual actor, unconditionally restore."""
    old=float(BASE.network["b2"][3])
    if target==pred["belief"]:
        return target,0.
    delta=float(logit(target)-pred["logit"])
    word=float(json.loads(codec.canonical(old+delta)))
    assert abs(F(word)-F(old))<=F(5,8)
    try:
        DYNAMIC.network["b2"][3]=word
        out=DYNAMIC.predict(public,state)
        assert out["q"][:4]==pred["q"][:4]
        assert abs(out["belief"]-target)<2.e-14
        return out["belief"], word-old
    finally:
        DYNAMIC.network["b2"][3]=old
        assert np.array_equal(DYNAMIC.network["b2"], BASE.network["b2"])


def dual_patch(pred, belief):
    # Two decoder offsets, separate from the existing network.
    delta=2*(belief-pred["belief"])
    d0,d1=json.loads(codec.canonical([-delta,delta]))
    assert F(d0)**2+F(d1)**2<=F(25,64)
    rates=np.asarray(pred["q"][4:])+np.array([d0,d1])
    assert np.argmax(rates)==int(belief>.5)
    assert np.argmax(np.asarray(pred["q"][4:])+.25)==int(pred["belief"]>.5)
    return .5+(rates[1]-rates[0])/4


def changed_tree(p, actor):
    def visit(s,path):
        pred=actor.predict(p,s)
        action=int(np.argmax(np.where(CTX.legal(p,s),pred["q"],-np.inf)))
        if action in LABELS:
            yield path,s,pred["belief"]
            return
        assert action in (1,2,3)
        due=CTX.due_request(p,s,action)
        for event in ((NONE,) if due is None else (FAIL,0,1)):
            yield from visit(next_state(p,s,action,event),path+((action,event),))
    return visit(CTX.initial(p),())


def plan(args):
    idx,p,stress=args
    pub,records,keys,ids,w,means,targets,counts=group_world(p,stress,idx<2)
    table={key:i for i,key in enumerate(keys)}
    rows,design,paths=[],[],[]
    for i,(v,path,state,pred,wt) in enumerate(records):
        raw=pred["belief"]
        local,amount=bias_patch(pub[v],state,pred,targets[i])
        dual=dual_patch(pred,local)
        teacher=pred["bank"][7]
        gated=local if (local>.5)==(teacher>.5) else raw
        last=[a.predict(pub[v],state)["belief"] for a in STATIC.values()]
        assert tuple(STATIC)==("direct","gradient")
        probs=(raw,.5+.5*(raw-.5),raw,local,dual,means[i],gated,teacher,*last)
        assert len(probs)==len(BASE_NAMES)
        assert all((probs[j]>.5)==(raw>.5) for j in (1,2))
        assert (probs[3]>.5)==(probs[4]>.5)
        rows.append((v,int(ids[i]),wt,len(path)+1,state["charges"],*probs))
        design.append(np.r_[inputs(pub[v],state,pred),pred["logit"]])
        paths.append((v,path))
        counts["leaves"]+=1
        counts["single_word_writes"]+=int(amount!=0.)
        counts["single_word_flips"]+=int((local>.5)!=(raw>.5))
        counts["agreement_flips"]+=int((gated>.5)!=(raw>.5))
        counts["largest_step_micro"]=max(counts["largest_step_micro"],round(abs(amount)*1.e6))
    arrays=[np.asarray(rows)]
    histories=[paths]
    for method in ("direct","gradient"):
        altered,actions=[],[]
        for v,q in enumerate(pub):
            for path,state,rate in changed_tree(q,STATIC[method]):
                key=evidence(state)
                if key not in table:
                    table[key]=len(keys)
                    keys.append(key)
                base=BASE.predict(q,state)["belief"]
                altered.append((v,table[key],weight(q,path),len(path)+1,state["charges"],base,rate))
                actions.append((v,path))
        arrays.append(np.asarray(altered))
        histories.append(actions)
    assert sha256(codec.canonical(MODEL["network"])).hexdigest()==PIN
    digest=sha256(context.canonical([p,stress,keys,histories]).encode())
    for a in arrays:
        digest.update(a.astype("<f8").tobytes())
    return dict(p=p,stress=stress,keys=keys,arrays=arrays,design=np.asarray(design),
                paths=histories if idx<2 else None,sha=digest.hexdigest(),counts=counts)
