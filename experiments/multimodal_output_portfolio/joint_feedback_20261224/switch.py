"""Four-output revision benchmark. The plant and evaluator are independent of Torch."""
import hashlib
import json
import math
import time
import numpy as np

FEES = np.array([4, 8, 8, 16], dtype=float)
RISK = np.r_[1., 1.+(8+FEES)/40]
TUNE = (0., .5, 1., 1.25, 1.5, 1.75, 2.)
ARM = ('logit', 'plain', 'phase')


def require(ok, tag):
    if not ok:
        raise ValueError(tag)


def covariates(x):
    return np.stack((x[..., 0], x[..., 1], x[..., 2]*x[..., 3],
                     np.roll(x[..., 4], -1, axis=1), np.roll(x[..., 5], 1, axis=1)), axis=-1)


def sample(seed, n, train):
    rng = np.random.default_rng(seed)
    x = rng.uniform(-1., 1., (n,4,8))
    s = covariates(x) @ np.array([2., -1.3, 1., .8, -.6])
    p = 1./(1.+np.exp(-s))
    q = .5+.45*x[...,7]
    return x, q, p, (rng.binomial(64, p)/64. if train else None)


def gross(q):
    return .125*q.sum(-1)+.5*q.min(-1)


def ce(a, b, p, eta):
    # Success gives b. Evaluate relative to failure to avoid cancellation.
    return a+p*(b-a) if eta == 0 else a-np.log1p(p*np.expm1(-eta*(b-a)))/eta


def gather(u, j):
    return np.take_along_axis(u, np.asarray(j)[...,None], -1)[...,0]


def reduce(v):
    return -np.log(np.mean(np.exp(-v), axis=0))


def table(q):
    """Stop at root, stop after one revision, and all 64 depth-two outcomes."""
    n = len(q)
    require(q.shape == (n,4) and np.all((0<=q)&(q<=1)), "quality")
    after = np.broadcast_to(q[:,None,None,:],(n,4,2,4)).copy()
    for i in range(4):
        after[:,i,1,i] = 1.
    one = gross(after)-(41+FEES[None,:,None])/256
    fee = (40+FEES[:,None]+FEES[None,:])/256
    two = np.empty((n,4,2,4,2))
    two[...,0] = gross(after)[...,None]-fee[None,:,None,:]
    for j in range(4):
        tail = after.copy()
        tail[...,j] = 1.
        two[:,:,:,j,1] = gross(tail)-fee[None,:,None,j]
    return gross(q)-33/256, one, two


def policy(tree, p, eta=RISK, preset=False, fixed=False, given=None):
    """Code 0 = stop. First index per context, second [context,first,outcome]."""
    stop, one, two = tree
    n = len(p)
    require(p.shape==(n,4) and np.all((0<=p)&(p<=1)), "probability")
    e = np.broadcast_to(eta, (5,))
    require(np.all(np.isfinite(e)) and np.all((0<=e)&(e<=2)), "risk")
    c = np.stack([ce(two[:,i,...,0],two[:,i,...,1],p[:,None,:],e[i+1])
                  for i in range(4)], axis=1)
    # Shape [n,4,2,5], first, observed sign, second.
    u = np.concatenate((one[...,None], c), -1)
    if given is not None:
        first, second = given
    elif preset or fixed:
        # The same second choice must cover both possible first observations.
        a = ce(u[:,:,0],u[:,:,1],p[...,None],e[0])
        v = reduce(a) if fixed else a
        j = v.argmax(-1)
        second = np.broadcast_to(j[...,None], (n,4,2))
    else:
        second = u.argmax(-1)
    nxt = gather(u,second)
    root = np.column_stack((stop,ce(nxt[:,:,0],nxt[:,:,1],p,e[0])))
    if given is None:
        first = np.full(n,reduce(root).argmax()) if fixed else root.argmax(-1)
    return (first,second), gather(root,first)


def evaluate(tree, true, estimate):
    n = len(true)
    optimal, best = policy(tree,true)
    rows, tape = {}, {}
    for key, eta, kwargs in [('adaptive',RISK,{}),('preset',RISK,dict(preset=True)),
                             ('constant',RISK,dict(fixed=True)),
                             *((f'risk{e:g}', e, {}) for e in TUNE)]:
        route, predicted = policy(tree,estimate,eta,**kwargs)
        _, value = policy(tree,true,given=route)
        require(np.min(best-value)>-2e-14,"negative regret")
        first,second = route
        chosen = second[np.arange(n),np.maximum(0,first-1)]
        exposed = first!=0
        active = np.where(exposed[:,None],chosen,0)
        tape[key] = (first, active)
        s = true[np.arange(n),np.maximum(0,first-1)]
        count = exposed.astype(float)+(1-s)*(active[:,0]!=0)+s*(active[:,1]!=0)
        rows[key] = dict(ce=float(reduce(value)),mean_regret=float((best-value).mean()),
                         max_regret=float((best-value).max()), mean_revisions=float(count.mean()),
                         root_histogram=np.bincount(first,minlength=5).tolist(),
                         contingent=int((active[:,0]!=active[:,1]).sum()),
                         root_disagreement=int((first!=optimal[0]).sum()))
    for key, (a,b) in tape.items():
        u,v = tape["adaptive"]
        rows[key]["policy_difference"] = int(((a!=u)|(b!=v).any(1)).sum())
        rows[key]["adaptive_minus"] = rows['adaptive']['ce']-rows[key]['ce']
    return dict(rmse=float(np.sqrt(np.mean((true-estimate)**2))),
                upper=float(reduce(best)), stop=float(reduce(tree[0])), policies=rows)


def phase(torch, latent, bias0, u1, bias1, held=None, u0=None, steps=1):
    """Two layers, two RK4 substeps, 0.1 macro step, public-margin coupling."""
    a, b = 16.94427190999916, -.9442719099991588
    den = a-b*3.3111914486523442e-18
    ratio = -math.expm1(2.25*b)/(-math.expm1(2.25*(b-a)))
    shape = latent.shape
    z = latent.double().reshape(-1,2,4,2)*.1-.2
    layers = [z[:,k] for k in (0,1)]

    def field(state, drive):
        x,v = state.unbind(-1)
        y = (x+.5).clamp(0.,2.25)
        upper = 2.25-y
        low = torch.exp(b*y)
        high = torch.exp(2.25*b-a*upper)
        hitting = (a*low-b*high)/den
        risk = .17977346628934543*hitting*(2.-hitting)
        call = (2./2.5310959518766145)*(y+ratio*torch.exp(-a*upper)*torch.expm1(-a*y)/a
                                      -torch.expm1(b*y)/b)
        return torch.stack((drive-.1*x-call-6.2594850859985565*risk-v, .1*(x-v)), -1)

    for _ in range(steps):
        for k in (0,1):
            w = layers[k]
            if k == 0:
                d = bias0 if held is None else bias0+held.reshape(-1,1).double()@u0.T
            else:
                d = (layers[0][...,0]+.5)@u1.T+bias1
            for _ in (0,1):
                v = field(w,d)
                j = field(w+.025*v,d)
                r = field(w+.025*j,d)
                s = field(w+.05*r,d)
                w = w+(.05/6)*(v+2*j+2*r+s)
            layers[k] = w
    return ((torch.stack(layers,1).reshape(shape)+.2)*10.).to(latent.dtype)


def network(torch, arm):
    n = torch.nn
    if arm=='logit':
        return n.Sequential(n.Linear(5,1),n.Flatten(1))
    require(arm in ('phase','plain'), "network")
    class Predictor(n.Module):
        def __init__(self):
            super().__init__()
            self.encoders = n.ModuleList([n.Linear(8,12) for _ in range(4)])
            self.stem = n.Linear(48,16)
            self.output = n.Linear(16,4)
            self.b0 = n.Parameter(torch.full((4,),.8675,dtype=torch.float64))
            self.b1 = n.Parameter(torch.full((4,),.8675,dtype=torch.float64))
            self.u1 = n.Parameter(.025*torch.eye(4,dtype=torch.float64))

        def forward(self,x):
            z = torch.cat([m(x[:,i]).tanh() for i,m in enumerate(self.encoders)],-1)
            h = self.stem(z).tanh()
            if arm=='phase':
                h = phase(torch,h,self.b0,self.u1,self.b1)
            else:
                # Same trainable shapes with a residual affine update.
                t = h.double().reshape(-1,2,4,2)
                u,v = t.unbind(1)
                y = torch.stack((u+(self.b0-.8675)[None,:,None],
                                  v+(self.b1-.8675)[None,:,None]+self.u1@u),1)
                h = y.reshape(-1,16).float()
            return self.output(h)
    return Predictor()


def fit(torch, device, arm, seed, train, test, steps=160):
    torch.manual_seed(seed)
    model = network(torch,arm).to(device)
    params = list(model.parameters())
    before = [p.detach().clone() for p in params]

    def transform(x):
        return torch.as_tensor(covariates(x) if arm=='logit' else x,
                               dtype=torch.float32,device=device)

    x, y = transform(train[0]), torch.as_tensor(train[3],dtype=torch.float32,device=device)
    opt = torch.optim.Adam(params,lr=.035 if arm=='logit' else .012,foreach=False)
    if device=='cuda':
        torch.cuda.synchronize()
    t = time.perf_counter()
    history = []
    for i in range(steps):
        opt.zero_grad(set_to_none=True)
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model(x),y)
        loss.backward()
        opt.step()
        with torch.no_grad():
            if arm!='logit':
                model.b0.clamp_(-4.,4.)
                model.b1.clamp_(-4.,4.)
                model.u1.clamp_(-1.,1.)
        if i in (0,steps-1):
            history.append(float(loss.detach().cpu()))
    if device=='cuda':
        torch.cuda.synchronize()
    elapsed = time.perf_counter()-t
    with torch.no_grad():
        z = model(transform(test))
        require(z.device.type==device and all(p.device.type==device for p in params),"compute placement")
        q = torch.sigmoid(z.double()).cpu().numpy()
        moved = [int((a!=p).sum().item()) for a,p in zip(before,params)]
        require(all(moved) and all(torch.isfinite(p).all() for p in params),"frozen or invalid block")
    return q, dict(train_seconds=elapsed,steps=steps,loss_pre_update=history,
                   trainable=sum(p.numel() for p in params),changed=sum(moved),
                   changed_blocks=len(moved),device=str(z.device))


def run(torch, device, seeds=(3001,3002,3003), steps=160, n=2048, m=8192, test_seed=4021):
    started = time.perf_counter()
    torch.set_num_threads(1)
    hardware = 'cpu'
    if device=='cuda':
        require(torch.cuda.is_available(),'no GPU')
        hardware = torch.cuda.get_device_name(0)
        require('T4' in hardware,'device mismatch')
        torch.backends.cuda.matmul.allow_tf32 = False
        a = torch.arange(64,device=device,dtype=torch.float32).view(8,8)
        require(float((a@a.T).sum().item())==510720.,'GPU product')
    xx,qq,pp,_ = sample(test_seed,m,False)
    tree = table(qq)
    result = dict(device=hardware,torch=str(torch.__version__),cuda=torch.version.cuda,
                  numpy=np.__version__,n=n,m=m,test_seed=test_seed,
                  oracle=evaluate(tree,pp,pp),runs=[])
    for seed in seeds:
        training = sample(seed,n,True)
        for arm in ARM:
            q, meta = fit(torch,device,arm,seed,training,xx,steps)
            result["runs"].append(dict(seed=seed,arm=arm,**meta,**evaluate(tree,pp,q)))
    if device=='cuda':
        result['gpu_peak_allocated'] = torch.cuda.max_memory_allocated()
    result['seconds'] = time.perf_counter()-started
    return result


if __name__ == '__main__':
    import torch
    rec = run(torch,'cuda')
    with open('results.json','x') as f:
        print(json.dumps(rec,sort_keys=True,allow_nan=False,separators=(',',':')),file=f)
    print(rec['device'],rec['seconds'],len(rec['runs']))
