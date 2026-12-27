"""Finite adaptation game. All deployment choices precede release of the test panels."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import time

import numpy as np

S = 2**32
L = 3865470566
U = 2**17
GRID = np.array(list(product((-L,-S//16,0,S//16,L),repeat=2)),dtype=np.int64)
ZERO = 12
G = 4
N = 4096
SEED = 1628107
PENALTY = (0,1,4)
RULES = tuple(product(range(3),repeat=2))
BASE = 4
MOVING = "local_change"
FIXED = ["fixed_"+str(PENALTY[a])+str(PENALTY[b]) for a,b in RULES]
OTHERS = ["full_search","random","tied","pooled","maximin","only_b","hold"]
METHODS = [MOVING]+FIXED+OTHERS
MASK = np.array([[a==x or b==y for x,y in RULES] for a,b in RULES])


def check(ok):
    if not ok:
        raise ValueError("split comparison")


def packed(array):
    return np.ascontiguousarray(array,dtype="<i8").tobytes()


def inputs(n,seed,gen,section):
    # Stable latent common and contrast preferences. The common/contrast noise
    # scales stay fixed within a lineage, while each generation shifts both means.
    rng = np.random.Generator(np.random.PCG64(seed))
    def draw(b,s=1,w=1):
        return rng.integers(-b,b+1,size=(n,w,s),dtype=np.int64)
    group = np.arange(n).reshape(n,1,1)%4
    common = draw(22)
    contrast = draw(22)
    base = draw(40,2)
    center = 512+draw(144,2)
    delta = draw(136,2)
    gamma = np.where(np.arange(n).reshape(n,1,1)%8<4,-0.125,0.125)
    rng = np.random.Generator(np.random.PCG64(seed+100+gen))
    common += draw(4)
    contrast += draw(4)
    rng = np.random.Generator(np.random.PCG64(seed+500+gen*10+section))
    w = (12,12,32,32)[section]
    ec = np.where(group<2,draw(56,1,w),draw(10,1,w))
    ed = np.where(group%2==0,draw(56,1,w),draw(10,1,w))
    p = common+ec+(contrast+ed)*np.array([1,-1])+draw(3,2,w)
    r = base+draw(16,2,w)
    q = center+draw(60,2,w)
    d = delta+draw(36,2,w)
    terminal = draw(112,2,w)
    prior = 512+draw(320,1,w)
    check(np.min(q-abs(d))>=0 and np.max(q+abs(d))<=1024)
    return [x[:,None,:,:]/1024 for x in (r,p,q,d,terminal,prior)]+[gamma[:,None,:,:]]


def panel(data,cuda):
    if cuda:
        import torch
        def cast(a):
            return torch.as_tensor(a,dtype=torch.float64,device="cuda")
    else:
        def cast(a):
            return a
    x = cast(GRID[None,:,None,:]/S)
    r,p,q,d,v,prior,gamma = map(cast,data)
    prob,reward = q+d*x,r+p*x
    for _ in range(10):
        z = v[...,1:2]+prob*(v[...,0:1]-v[...,1:2])
        v = reward+z*(0.625+gamma*z)
    result = (v[...,1]+prior[...,0]*(v[...,0]-v[...,1]))*U
    rounded = result.round()
    margin = abs(abs(result-rounded)-0.5).min()
    check(float(margin)>=0)
    if cuda:
        check(rounded.is_cuda)
        rounded = rounded.cpu().numpy()
    check(np.max(abs(rounded))<=U)
    return rounded.astype(np.int64)


def get(data,index):
    return data[np.arange(len(index)),index]


def rules(a,b,parent,native=None):
    change = a-get(a,parent)[:,None,:]
    pos = np.maximum(0,change).sum(2)
    neg = np.maximum(0,-change).sum(2)
    check(max(pos.max(),neg.max())<=4194304)
    delta = np.sign(GRID[None,:,:]-GRID[parent][:,None,:])
    common = delta[:,:,0]*delta[:,:,1]>0
    score = [np.maximum(0,pos-(1+k)*neg) for k in PENALTY]
    if native is not None:
        score = native(pos,neg,score)
    choices = []
    for shared,local in RULES:
        rank = np.where(common,score[shared],score[local])
        preferred = rank.argmax(1)
        choices.append(np.where(get(rank,preferred)>0,preferred,parent))
    choices = np.stack(choices,axis=1)
    selected = np.take_along_axis(b,choices,axis=1)
    advantage = selected-get(b,parent)[:,None]
    return np.where(advantage>0,choices,parent[:,None]),np.maximum(advantage,0)


def update(choices,benefit,active,neighborhood):
    scores = np.where(MASK[active],benefit,-1) if neighborhood else benefit
    top = scores.argmax(1)
    # A tie keeps the inherited rule. Never manufacture a mutation on a tie.
    chosen = np.where(get(scores,top)>get(scores,active),top,active)
    return get(choices,chosen),chosen


def compare(d,periods=1,width=1):
    count = len(d)
    total = int(d.sum())
    limit = 64*U*periods*width
    check(count*(limit**2)<2**63 and int(abs(d).max())<=limit)
    ss = int(np.dot(d,d))
    check(ss>=0 and count*ss>=total**2)
    scale = periods*32*U*count
    above = total*10000>scale and 4*total**2*(count-1)>49*(count*ss-total**2)
    # Each datum is one lineage. No normality or tail calibration is assumed.
    return dict(n=count,mean=total/scale,screen=above,wins=int((d>0).sum()),losses=int((d<0).sum()),
                sum=total,squares=ss)


def run(n,seed,cuda=False,native=None):
    check(2<=n<=N and n%8==0)
    initial = np.full(n,ZERO,dtype=np.int64)
    methods = {name:initial.copy() for name in METHODS}
    rule = np.full(n,BASE,dtype=np.int64)
    previous_edit = np.zeros(n,dtype=bool)
    consecutive = np.zeros(n,dtype=bool)
    deployment = []
    swaps = []
    changes = []
    controls = []
    train = sha256()
    state = sha256()
    for g in range(G):
        a = panel(inputs(n,seed,g,0),cuda)
        validate = panel(inputs(n,seed,g,1),cuda)
        for data in (a,validate):
            train.update(packed(data))
        b = validate.sum(2)
        asum = a.sum(2)
        parent = methods[MOVING]
        choices,adv = rules(a,b,parent,native)
        nxt,rnext = update(choices,adv,rule,True)
        check(MASK[rule,rnext].all())
        edit = rnext!=rule
        check(np.all(~edit | ((get(adv,rnext)>get(adv,rule)) & (parent!=nxt))))
        consecutive |= edit & previous_edit
        previous_edit = edit
        changes.append(dict(edits=int(edit.sum()),changed=int((parent!=nxt).sum()),
                            adjacent=int(consecutive.sum()),rule_counts=np.bincount(rnext,minlength=9).tolist()))
        if g:
            # All four interventions see this generation's A and B. No extra rule edit.
            ref,_ = rules(a,b,older,native)
            four = np.stack((get(ref,prior_rule),get(ref,rule),get(choices,prior_rule),get(choices,rule)))
            check(np.all((prior_rule!=rule) | ((four[0]==four[1]) & (four[2]==four[3]))))
            swaps.append(four)
            state.update(packed(four))
        older,prior_rule = parent,rule
        rule = rnext
        selected = {MOVING:nxt}
        for key in METHODS[1:]:
            p = methods[key]
            if key=="hold":
                winner = p
            elif key in FIXED:
                winner = rules(a,b,p)[0][:,FIXED.index(key)]
            elif key=="full_search":
                winner = update(*rules(a,b,p),np.full_like(p,BASE),False)[0]
            elif key=="random":
                rng = np.random.Generator(np.random.PCG64(seed+1000+g))
                winner = get(rules(a,b,p)[0],rng.integers(9,size=n))
            else:
                da = asum-get(asum,p)[:,None]
                db = b-get(b,p)[:,None]
                if key=="tied":
                    rank = np.where((GRID[:,0]==GRID[:,1])[None,:],da,-2**50)
                elif key=="pooled":
                    rank = da+db
                elif key=="maximin":
                    rank = np.minimum(da,db)
                else:
                    check(key=="only_b")
                    rank = db
                best = rank.argmax(1)
                winner = np.where((get(rank,best)>0) & (get(db,best)>0),best,p)
            selected[key] = winner
        check(list(selected)==METHODS)
        for key,x in selected.items():
            p = methods[key]
            check(np.all((p==x) | (get(b,x)>get(b,p))))
        check((GRID[selected["tied"],0]==GRID[selected["tied"],1]).all())
        state.update(packed(rule))
        state.update(packed(np.stack(list(selected.values()))))
        deployment.append(selected)
        methods = selected
    commitment = dict(train=train.hexdigest(),decisions=state.hexdigest())

    test = sha256()
    retained = panel(inputs(n,seed,0,3),cuda)
    test.update(packed(retained))
    r = retained.sum(2)
    test_values = []
    crosses = []
    for g,selected in enumerate(deployment):
        fresh = panel(inputs(n,seed,g,2),cuda)
        test.update(packed(fresh))
        c = fresh.sum(2)
        test_values.append({k:get(c,x) for k,x in selected.items()})
        if g:
            four = swaps[g-1]
            A,B,C,D = [get(c,x) for x in four]
            crosses.append(dict(generation=g+1,old_body=compare(B-A),new_body=compare(D-C),
                                body_given_new_rule=compare(D-B),interaction=compare((D-C)-(B-A),width=2),
                                different_old=int((four[0]!=four[1]).sum()),
                                different_new=int((four[2]!=four[3]).sum())))
    treatment = np.stack([x[MOVING] for x in test_values])
    retention = get(r,methods[MOVING])
    baseline = np.stack([x["hold"] for x in test_values])
    former = get(r,initial)
    for other in METHODS[1:]:
        ref = np.stack([x[other] for x in test_values])
        contrast = treatment-ref
        overall = compare(contrast.sum(0),G)
        kept = compare(retention-get(r,methods[other]))
        decline = int((ref<baseline).sum())
        gate = overall["screen"] and kept["sum"]>=0 and int((treatment<baseline).sum())<=decline
        controls.append(dict(key=other,overall=overall,retention=kept,declines=decline,
                             time_series=[int(z.sum()) for z in contrast],passed=gate))
    passed = (bool(consecutive.any()) and all(x["passed"] for x in controls)
              and all(x["old_body"]["screen"] and x["new_body"]["screen"] for x in crosses))
    return dict(n=n,seed=seed,generations=G,method_order=METHODS,commitment=commitment,
                assessment=test.hexdigest(),changes=changes,crosses=crosses,controls=controls,
                declines=int((treatment<baseline).sum()),retention_sum=int(retention.sum()),
                C_sums=[int(t.sum()) for t in treatment],R0=int(former.sum()),passes=passed)


if __name__=="__main__":
    import torch
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic_ns()
    report = run(N,SEED,cuda=True)
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated()
    check(peak>0)
    receipt = dict(result=report,gpu=torch.cuda.get_device_name(),torch=str(torch.__version__),
                   cuda=str(torch.version.cuda),numpy=np.__version__,wall_ns=time.monotonic_ns()-start,
                   peak_gpu_bytes=peak)
    with Path("splitrisk_device.json").open("x",encoding="utf-8") as out:
        out.write(json.dumps(receipt,sort_keys=True,allow_nan=False)+"\n")
