"""Matched joint-clock diagnostics. The holdout masks share underlying input IDs."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as now

import torch
from experiments.multimodal_output_portfolio.joint_clock_hcsn_20261228 import model as net
from experiments.multimodal_output_portfolio.joint_clock_hcsn_20261228 import qualify
from e2_cache import load, assign

DTYPE = torch.float64
PLAN = "672bd4de02ed1c155536eb1688afece7d6245326"
ROOT = Path(__file__).resolve().parent


def require(condition,what):
    if not condition:
        raise ValueError(what)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def verify(source):
    root = Path(net.__file__).resolve().parents[3]
    for key,d in [("source_sha256",Path(net.__file__).parent),("dependency_sha256",root)]:
        for name,value in source[key].items():
            require(digest(d/name)==value,"pin "+name)


def expand(data,counts):
    rows = [[bool(v&(1<<j)) for j in range(4)]
            for v in range(1,16) if v.bit_count() in counts]
    mask = torch.tensor(rows,dtype=torch.bool)
    return data.repeat_interleave(len(rows),0),mask.repeat(len(data),1)


def synthetic():
    train = qualify.data()
    original = torch.Generator().manual_seed(281602)
    latent = torch.randn(15,3,dtype=DTYPE,generator=original)
    projection = torch.randn(4,3,3,dtype=DTYPE,generator=original)
    def project(z,a):
        return torch.tanh(torch.einsum("bi,mid->bmd",z,a))
    require(torch.equal(project(latent,projection),train[0]),"training projection")
    z = torch.randn(128,3,dtype=DTYPE,generator=torch.Generator().manual_seed(291201))
    offset = z+z.new_tensor([1.,-1.,.5])
    other = torch.randn(4,3,3,dtype=DTYPE,generator=torch.Generator().manual_seed(291202))
    panels = {key:expand(project(a,b),(1,2,3,4)) for key,a,b in
              (("same",z,projection),("shift",offset,projection),("new",z,other))}
    return train,panels


def ridge(x,y):
    # heads x cases x features
    mat = x.transpose(1,2)
    g = mat.bmm(x)
    g.diagonal(dim1=1,dim2=2).add_(x.size(1)*.001)
    h = mat.bmm(y)
    w = torch.linalg.solve(g,h)
    require((g.bmm(w)-h).abs().max().item()<1e-8,"normal equations")
    return w


def extend(x):
    return torch.cat((x,torch.ones_like(x[...,:1])),-1)


def linear_inputs(x,mask):
    visible = torch.where(mask[...,None],x,0).flatten(1)
    z = extend(torch.cat([visible,mask.to(x.dtype)],1))
    return z.unsqueeze(0).expand(4,-1,-1)


@torch.no_grad()
def fit_readout(model,train):
    m = deepcopy(model)
    start = now()
    output = m(*train)
    x = extend(output.states[:,-1].flatten(2)).transpose(0,1)
    w = ridge(x,train[0].transpose(0,1))
    assign(m,w)
    end = now()
    edited = m(*train)
    require(torch.equal(edited.states,output.states) and
            torch.equal(edited.allocations,output.allocations),"frozen features")
    err = (x.bmm(w).transpose(0,1)-edited.predictions).abs().max().item()
    require(err<=1e-10,"readout assignment")
    return m,end-start


def root(run,x):
    all_targets = torch.ones(x.shape[:2],dtype=torch.bool)
    cost = net.joint_feature_cost(run,x,all_targets,service_price=.07)
    return net.finite_input_root_cost(cost,1.)


def train_sgd(initial,train):
    m = deepcopy(initial)
    opt = torch.optim.SGD(m.parameters(),lr=.05)
    trace = []
    start = now()
    for i in range(26):
        r = m(*train)
        loss = root(r,train[0])
        trace.append(float(loss.detach()))
        if i<25:
            opt.zero_grad(set_to_none=True)
            loss.backward()
            require(all(p.grad is not None and torch.isfinite(p.grad).all()
                        for p in m.parameters()),"all gradients")
            opt.step()
    return m,now()-start,trace


def measure(pred,x,mask):
    require(pred.shape==x.shape and torch.isfinite(pred).all(),"predictions")
    err = (pred-x).square().mean(-1)
    code = sum((1<<j)*mask[:,j].long() for j in range(4))
    hidden = ~mask
    def hide(a):
        y = (a*hidden).sum(1)/hidden.sum(1).clamp_min(1)
        return y[hidden.any(1)]
    value = hide(err)
    inverse = hide((pred+x).square().mean(-1))
    norm = hide(x.square().mean(-1))
    energy = hide(pred.square().mean(-1))
    identity = ((value+inverse)/2-(norm+energy)).abs().max().item()
    require(identity<1e-10,"opposite-target identity")
    groups = code[hidden.any(1)]
    per = {str(k):float(value[groups==k].mean()) for k in groups.unique().tolist()}
    return dict(all=float(err.mean()),hidden=float(value.mean()),worst=max(per.values()),
                masks=per,inverted=float(inverse.mean()),energy=float(energy.mean()),
                opposite_identity_error=identity)


@torch.no_grad()
def predict(models,baselines,data):
    x,m = data
    mirror = torch.where(m[...,None],x,-x)
    mean,w = baselines
    inputs = linear_inputs(x,m)
    require(torch.equal(inputs,linear_inputs(mirror,m)),"linear observability")
    out = {k:measure(t,x,m) for k,t in (
        ("zero",torch.zeros_like(x)),("average",mean.expand_as(x)),
        ("linear",inputs.bmm(w).transpose(0,1)))}
    for name,model in models.items():
        r = model(x,m)
        alt = model(mirror,m)
        require(torch.equal(alt.predictions,r.predictions) and
                torch.equal(alt.allocations,r.allocations),"unseen coordinates")
        out[name] = dict(**measure(r.predictions,x,m),root=float(root(r,x)),
                         spent=float(r.spent_service.mean()))
        if name=="sgd":
            idle = r.allocations[...,4:5]
            shares = torch.cat([((1-idle)/4).expand(-1,-1,4),idle],-1)
            c = model(x,m,forced_allocations=shares)
            delta = float((r.spent_service-c.spent_service).abs().max())
            require(delta<2e-14,"same expenditure")
            out["equal"] = dict(**measure(c.predictions,x,m),root=float(root(c,x)),
                                spent=float(c.spent_service.mean()),spend_error=delta)
    return out


def trial(seed,train,panels,width,reference):
    m = net.JointClockPortfolio(train[0].shape[-1],width=width,horizon=4,seed=seed).double()
    fit,train_time,trace = train_sgd(m,train)
    if reference:
        old = [r["root_cost"] for r in reference["history"]]
        require(reference["seed"]==seed and len(trace)==len(old)==26 and
                max(abs(a-b) for a,b in zip(trace,old,strict=True))<1e-12,"original history")
    edited,te = fit_readout(m,train)
    last,tl = fit_readout(fit,train)
    methods = dict(initial=m,sgd=fit,edit=edited,after=last)
    base = (train[0].mean(0,keepdim=True),ridge(linear_inputs(*train),train[0].transpose(0,1)))
    by_group = {k:predict(methods,base,d) for k,d in {"train":train,**panels}.items()}
    print(seed,{k:[round(z[n]["hidden"],6) for n in ("zero","linear","initial","sgd","edit","after")]
                for k,z in by_group.items()},flush=True)
    return dict(seed=seed,groups=by_group,ns=[train_time,te,tl],history=trace)


def main(archive,prior,out):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    published = json.loads(prior.read_bytes())
    verify(published)
    train,probes = synthetic()
    trials = [trial(item["seed"],train,probes,4,item)
              for item in published["finite_input_training"]["runs"]]
    a,b,meta = load(archive)
    require(meta["bank"]=="5857853bc8a93708b80e404d46feaf6de506a07b912b242dc648a272565ef8dd",
            "E2 bank")
    train = expand(a[0][::4],(1,))
    require(torch.equal(train[0],a[0]) and torch.equal(train[1].long().argmax(1),a[1]),"E2 masks")
    probes = {str(n):expand(b[0][::4],(n,)) for n in (1,2,3)}
    runs = [trial(seed,train,probes,6,None) for seed in (2801,2802,2803)]
    result = dict(schema="hepta.joint.clock.transfer.v1",plan=PLAN,source=digest(__file__),
                  bank=meta,pin=digest(prior),torch=str(torch.__version__),
                  synthetic=trials,languages=runs,active=False,settlement=False)
    with out.open("x") as f:
        f.write(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
