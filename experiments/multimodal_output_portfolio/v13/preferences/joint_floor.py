"""A common-error lower bound for paired nested risk and physical quality."""
import json
from hashlib import sha256
import numpy as np
from scipy.optimize import linprog

from feedback import ROOT, IDX, RISK, CAP, FROZEN, law, plan
from conditional import conditional

EPS = 1.e-4


def tables(graph):
    ids = {s:i for i,s in enumerate(graph)}
    nodes = np.arange(len(ids))
    tier = np.array([IDX[s[0]] for s in graph])
    prob = np.zeros((len(ids),2,5,4))
    nxt = np.broadcast_to(nodes[:,None,None],(len(ids),5,4)).copy()
    prob[:,:,0,0] = 1.
    for s,edges in graph.items():
        for m,p,y,n in edges:
            nxt[ids[s],1+m] = ids[y],ids[y],ids[n],ids[n]
            prob[ids[s],:,1+m] = law(p)
    return ids[ROOT],tier,prob,nxt


def family(graph, stop):
    base = plan(graph,stop,update=FROZEN).policy
    best = plan(graph,stop).policy
    candidates = [base,best,{s:a[[0,0]] for s,a in base.items()},
                  {s:a[[1,1]] for s,a in base.items()},
                  plan(graph,stop,risk=np.full_like(RISK,RISK.mean())).policy,
                  plan(graph,stop,risk=None).policy]
    for pol in (best,base):
        for k in range(1,5):
            candidates.append({**pol, ROOT:np.full_like(pol[ROOT],k)})
    return np.stack([np.stack([pol[s] for s in graph]) for pol in candidates])


def tree(data, policy, initial):
    """All service and preference paths. An early stop gets identity transitions."""
    root,tier,prob,nxt = data
    j = np.arange(len(policy))[:,None]
    node = np.full((len(policy),1),root)
    state = np.full_like(node,initial)
    active = np.ones_like(node,dtype=bool)
    path = []
    for k in range(CAP):
        a = np.where(active,policy[j,node,state],0)
        active = np.repeat(a!=0,4,axis=1)
        p = prob[node,state,a]
        gamma = np.where(a==0,0.,RISK[state])
        path.append((p,gamma))
        node = nxt[node,a].reshape(len(policy),-1)
        state = np.broadcast_to(np.arange(node.shape[1])%2,node.shape)
    return path,tier[node]


def adjoint(tr, score):
    """Scores [exit, truth]. All derivatives target the same terminal score table."""
    path,leaf = tr
    j,m = leaf.shape[0],score.shape[1]
    values = score[leaf]
    weights = []
    for p,gamma in reversed(path):
        child = values.reshape(j,-1,4,m).swapaxes(2,3)
        res = conditional(child,p[:,:,None,:],gamma[:,:,None])
        values = res.value
        weights.append(res.weight)
    physical = np.ones((j,1))
    mass = np.ones((j,1,m))
    curvature = np.zeros((j,m))
    for (p,gamma),q in zip(path,reversed(weights)):
        curvature += .5*(mass*gamma[:,:,None]).sum(1)
        physical = (physical[:,:,None]*p).reshape(j,-1)
        mass = (mass[:,:,:,None]*q).swapaxes(2,3).reshape(j,-1,m)
    mark = np.eye(len(IDX))[leaf]
    jacobian = mass.swapaxes(1,2)@mark
    exits = (physical[:,None]@mark)[:,0]
    if abs(jacobian.sum(-1)-1.).max()>1.e-10 or abs(exits.sum(-1)-1.).max()>1.e-10:
        raise ArithmeticError("nonconservative occupancy")
    return values[:,0],jacobian,curvature,exits


def certificate(values, jacobian, curvature, eps=EPS):
    return (values[1:]-values[0] - eps*abs(jacobian[1:]-jacobian[0]).sum(-1)
            - eps**2*curvature[1:])


def phi(z,gamma):
    return np.where(z<=1./gamma,z-.5*gamma*z*z,.5/gamma)


def safe_policy(score, exits, bound, objective, gamma, eps=EPS):
    """One LP for conservative simultaneous improvement. Never observes the truth."""
    d = exits[1:]-exits[0]
    shift = d@score
    n = len(d)
    margin = 1.e-8
    b = phi(bound,gamma)-margin
    t = phi(objective,gamma)-margin
    if min(b.max(0).min(),t.max(),(shift-margin).max(0).min()) <= 0:
        return np.zeros(n)
    live = np.flatnonzero(abs(d).max(0)>0.)
    h = d[:,live]
    u = len(live)
    a = np.block([[np.ones((1,n)),np.zeros((1,u))],
                  [margin-shift.T,np.full((score.shape[1],u),eps)],
                  [-b.T,np.zeros((score.shape[1],u))],
                  [h.T,-np.eye(u)],[-h.T,-np.eye(u)]])
    rhs = np.zeros(len(a))
    rhs[0] = 1.
    solve = linprog(-np.r_[1000*t,np.zeros(u)],A_ub=a,b_ub=rhs,
                    options={"primal_feasibility_tolerance":1.e-10,
                             "dual_feasibility_tolerance":1.e-10})
    if not solve.success:
        raise ArithmeticError(solve.message)
    w = np.maximum(solve.x[:n],0.)
    w /= max(1.,w.sum())
    w = np.floor(w*(1<<32))/(1<<32)
    if min((w@shift).min()-eps*abs(w@d).sum(),(w@b).min()+margin*w.sum(),w@t)<=1.e-10:
        return np.zeros(n)
    return w


def measured(vals,w,gamma):
    p = np.r_[max(0.,1.-w.sum()),w]
    return conditional(vals.T,p,gamma).value-vals[0]


def probe(graph,fit,truth,stop,code,labels,cache):
    choices = family(graph,stop)
    data = tables(graph)
    rows = []
    example = None
    for i,c in enumerate(code):
        for s,gamma in enumerate(RISK):
            tr = tree(data,choices[:,:,:,i],s)
            # Only share perturbation data for identical complete policy trees.
            key = (int(c),sha256(b"".join(y.tobytes() for a in tr[0] for y in a)
                                +tr[1].tobytes()).digest())
            if key not in cache:
                pred,jac,curv,ends = adjoint(tr,fit[:,c])
                actual,_,_,_ = adjoint(tr,truth[:,c])
                lower = certificate(pred,jac,curv)
                cache[key] = (pred,actual,ends,lower)
            pred,actual,ends,lower = cache[key]
            measured_diff = actual[1:]-actual[0]
            slack = measured_diff-lower
            if slack.min() < -1.e-10:
                raise ArithmeticError("nested difference lower bound violated")
            target = adjoint(tr,stop[:,i:i+1])[0]
            w = safe_policy(fit[:,c],ends,lower,target[1:,0]-target[0,0],gamma)
            q = (w@(ends[1:]-ends[0]))@truth[:,c]
            ext = measured(actual,w,gamma)
            value = measured(target,w,gamma)[0]
            if w.sum()>0 and example is None:
                example = dict(request=i,code=int(c),state=s,weights=w.tolist(),
                               forecast=float(value),worst_quality=float(q.min()),
                               worst_nested=float(ext.min()))
            if min(q.min(),ext.min(),value)<-1.e-10:
                raise ArithmeticError("unsafe mixture")
            raw = pred[1:]-pred[0]
            naive = raw-2*EPS
            rows.append([np.count_nonzero(lower>0.),np.count_nonzero(naive>0.),
                         np.count_nonzero(measured_diff>1.e-10),slack.min(),w.sum(),
                         q.min(),ext.min(),value,q[labels[i]],ext[labels[i]]])
    a = np.array(rows)
    return dict(roots=len(rows),checked=int(len(rows)*13*64),paired_positive=int(a[:,0].sum()),
                naive_positive=int(a[:,1].sum()),actual_positive=int(a[:,2].sum()),
                smallest_slack=float(a[:,3].min()),accepted=int((a[:,4]>0).sum()),
                minimum_quality=float(a[:,5].min()),minimum_risk=float(a[:,6].min()),
                mean_fitted_gain=float(a[:,7].mean()),mean_quality_gain=float(a[:,8].mean()),
                mean_nested_gain=float(a[:,9].mean()),example=example)


def main():
    from portable import load
    from experiment import qualities
    from serve import train
    import torch
    torch.set_num_threads(1)
    gen = load(None)
    fit = -.5*np.log(gen.cost)
    true = qualities(list(gen.decoder.tiers()),[q.double().numpy() for q in train.dictionary("cpu")[1]])[0]
    assert abs(fit-true).max() < EPS
    cache = {}
    code = np.arange(64)
    out = dict(epsilon=EPS,code=probe(gen.graph,fit,true,fit[:,code,code],code,code,cache))
    with torch.no_grad():
        for j,name in enumerate(("seen","heldout","fresh_seen","fresh_heldout")):
            seed = (47501450 if j<2 else 47501480)+j%2
            x,y = train.dataset(512,seed,bool(j%2),"cpu")
            prob = gen.network.net(x,gen.network.tables).double().softmax(1).numpy()
            code = prob.argmax(1)
            labels = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
            stop = -.5*np.log(gen.moments(code,prob))
            out[name] = probe(gen.graph,fit,true,stop.clip(0.,1.),code,labels,cache)
            out[name].update(seed=seed,correct=int((code==labels).sum()))
    out["distinct_trees"] = len(cache)
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
