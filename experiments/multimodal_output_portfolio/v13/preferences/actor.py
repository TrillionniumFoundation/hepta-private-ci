"""Train a shared output controller by full-tree differentiation.

Actions are sampled publicly at a risk-neutral lottery node. Conditional service
and preference shocks at the next node are evaluated by recursive NDU.
"""
import json
import numpy as np

from feedback import CAP, IDX, RISK, law, lattice, plan, evaluate
from conditional import conditional
from plan import inc

NAMES = ("dispatch","success","upgrade","expected","second","already_upgraded",
         "future","early_gain","risk","risk_success","risk_upgrade",
         "risk_second","variance_penalty","one_step","early_one_step")


def compile_actor(graph, anchor):
    """Freeze fitted prefix features for the proposed code. No true label enters here."""
    layers = [[s for s in graph if sum(map(sum,s))==k] for k in range(CAP+1)]
    stages = []
    for t in range(CAP):
        index = {s:i for i,s in enumerate(layers[t+1])}
        ids = [IDX[s[0]] for s in layers[t]]
        items = [(i,m,p,index[y],index[n]) for i,s in enumerate(layers[t])
                 for m,p,y,n in graph[s]]
        node,m,prob,hit,miss = map(np.array,zip(*items))
        p = prob[:,None,None]
        law4 = np.stack([law(z) for z in prob])[:,None,:,:]
        x = [layers[t][j][0] for j in node]
        mid = [inc(s,k) for s,k in zip(x,m)]
        end = [inc(z,k) if z[k]<2 else z for z,k in zip(mid,m)]
        v0,v1,v2 = [anchor[[IDX[s] for s in states],:,None] for states in (x,mid,end)]
        d = 100*(v1-v0)
        future = (CAP-t-1)/3.
        second = 100*(v2-v1)*int(t+1<CAP)
        upgraded = np.array([s[k] for s,k in zip(x,m)])[:,None,None]
        risk = RISK[None,None,:]/100
        # One-step projected score ignores all later opportunities.
        short = 100*(conditional(np.stack([v1,v0],-1),np.stack([p,1-p],-1),RISK).value-v0)
        all_features = [1.,p,d,p*d,second,upgraded,future,future*p*d,risk,
                        risk*p,risk*d,risk*second,.5*risk*p*(1-p)*d*d,short,future*short]
        features = np.stack(np.broadcast_arrays(*all_features),-1)
        stages.append((layers[t],ids,node,m+1,hit,miss,law4,features))
    return stages, [IDX[s[0]] for s in layers[-1]]


def run(model, terminal, weights, *, approximate=False, backward=False, greedy=False):
    """Exact forward policy valuation, optional adjoint toward the actor weights."""
    stages, final = model
    val = np.repeat(terminal[final,:,None],2,axis=2)
    history = []
    policy = {}
    for states,ids,node,act,hit,miss,law4,feat in reversed(stages):
        count = len(val)
        child = np.concatenate([val[hit],val[miss]],axis=-1)
        res = conditional(child[:,:,None,:],law4,RISK)
        scores = np.zeros((len(ids),terminal.shape[1],2,5))
        scores[...,0] = terminal[ids,:,None]
        scores[node,:,:,act] = res.value
        logits = np.full_like(scores,-np.inf)
        logits[...,0] = 0.
        logits[node,:,:,act] = feat @ weights
        if greedy:
            pick = logits.argmax(-1)
            val = np.take_along_axis(scores,pick[...,None],-1)[...,0]
            policy.update(zip(states,pick.swapaxes(1,2)))
            continue
        a = np.exp(logits-logits.max(-1,keepdims=True))
        a /= a.sum(-1,keepdims=True)
        val = (scores*a).sum(-1)
        if backward:
            history.append((node,act,hit,miss,feat,count,a,scores-val[...,None],
                            law4 if approximate else res.weight))
    if greedy:
        return val[0], policy
    if not backward:
        return val[0]
    adj = np.ones_like(val)/val.size
    grad = np.zeros_like(weights)
    stopped = 0.
    for node,act,hit,miss,feat,count,a,advantage,rho in reversed(history):
        stopped += (adj*a[...,0]).sum()
        incoming = (adj[...,None]*a)[node,:,:,act]
        logit = incoming*advantage[node,:,:,act]
        grad += np.einsum("ijk,ijkf->f",logit,feat)
        contributions = (incoming[...,None]*rho).sum(2)
        adj = np.zeros((count,terminal.shape[1],2))
        np.add.at(adj,hit,contributions[:,:,:2])
        np.add.at(adj,miss,contributions[:,:,2:])
    if abs(adj.sum()+stopped-1.) > 1.e-10 or adj.min() < 0:
        raise ArithmeticError("invalid adjoint mass")
    return val[0], grad


def check_gradient(model, anchor, w):
    rng = np.random.default_rng(47501445)
    _, true = run(model,anchor,w,backward=True)
    _, approx = run(model,anchor,w,backward=True,approximate=True)
    errs, ablation = [], []
    for _ in range(4):
        d = rng.standard_normal(w.shape)
        d /= np.linalg.norm(d)
        eps = 1.e-5
        fd = (run(model,anchor,w+eps*d)-run(model,anchor,w-eps*d)).mean()/(2*eps)
        errs.append(abs(fd-true@d))
        ablation.append(abs(fd-approx@d))
    assert max(errs)<1.e-8 and max(ablation)>1.e-7
    return dict(max_directional_error=max(errs),physical_substitution=max(ablation))


def optimize(model, terminal, init, approximate=False, steps=48):
    w = init.copy()
    m = v = 0.
    trace = {}
    for k in range(1,steps+1):
        value,g = run(model,terminal,w,approximate=approximate,backward=True)
        if k in (1,9,17,33):
            trace[k-1] = float(value.mean())
        m = .9*m+.1*g
        v = .999*v+.001*g*g
        w += .15*(m/(1.-.9**k))/(np.sqrt(v/(1.-.999**k))+1.e-8)
    trace[steps] = float(run(model,terminal,w).mean())
    return w,trace


def main():
    from portable import load
    from experiment import qualities
    from serve import train
    import torch
    torch.set_num_threads(1)
    gen = load(None)
    graph = lattice()
    anchor = np.diagonal(-.5*np.log(gen.cost),axis1=1,axis2=2)
    targets = [q.double().numpy() for q in train.dictionary("cpu")[1]]
    truth = np.diagonal(qualities(list(gen.decoder.tiers()),targets)[0],axis1=1,axis2=2)
    train_fit = anchor[:,:60]
    train_model = compile_actor(graph,train_fit)
    init = np.zeros(len(NAMES))
    init[0] = 2.
    out = dict(features=NAMES,gradient=check_gradient(train_model,train_fit,init),
               train_codes=60, heldout_codes=4)
    models = {"initial":init}
    for mode in ("exact","physical"):
        models[mode], trace = optimize(train_model,train_fit,init,mode=="physical")
        out[mode] = dict(weights=models[mode].tolist(),history=trace)
    for label,ix in (("train",slice(0,60)),("heldout",slice(60,64))):
        fitted = anchor[:,ix]
        actual = truth[:,ix]
        model = compile_actor(graph,fitted)
        best = plan(graph,fitted)
        out[label] = table = {}
        for name,w in {**models,"planner":None}.items():
            if w is not None:
                soft = run(model,fitted,w)
                hard, chosen = run(model,fitted,w,greedy=True)
                all_choices = {s:chosen.get(s,np.zeros_like(best.policy[s])) for s in graph}
                if abs(hard.T-evaluate(graph,fitted,all_choices)).max()>1.e-10:
                    raise ArithmeticError("independent deterministic replay")
            else:
                soft = hard = best.value.T
                all_choices = best.policy
            assert min((best.value.T-hard).min(),(best.value.T-soft).min()) >= -1.e-10
            table[name] = dict(randomized=float(soft.mean()),greedy=float(hard.mean()),
                               regret=float((best.value.T-hard).mean()),
                               external_risk=float(evaluate(graph,actual,all_choices).mean()),
                               external_mean=float(evaluate(graph,actual,all_choices,risk=None).mean()))
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
