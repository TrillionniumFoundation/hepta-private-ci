"""The same gated residual is fitted by direct solution and 32-step output Adam."""
import torch
from ..contrast.fit import fit as contrast
from ..interval.solve import robust
from ..joint.bank import install,observe
from ..replay import timed
from ..solve import index,need
from .gate import build,gather,inference,update


def bp(net,train,labels,active):
    # Every preservation input has zero activation, hence also zero derivative.
    panel = observe(net,train)
    v = torch.zeros(6,128,requires_grad=True)
    adam = torch.optim.Adam([v],lr=.05)
    y = torch.tensor(labels).repeat_interleave(4)
    curve = []
    for i in range(32):
        adam.zero_grad(set_to_none=True)
        z = update(net,panel,active,v)
        loss = -z[:24].log_softmax(-1)[torch.arange(24),y].mean()
        need(torch.isfinite(loss))
        loss.backward()
        adam.step()
        curve.append(float(loss.detach()))
    return v.detach(),dict(backward=32,start=curve[0],last=curve[-1])


def fit(net,train,near,natural,y,widths,name):
    if name=="contrast":
        (v,detail),duration = timed(lambda:contrast(net,train,near,natural,y,"both"))
        return (None,v),detail,dict(full=duration)
    def prepare():
        rows = gather(net,[train,*near,*natural],name)
        gate = build(rows,widths,name)
        active = torch.cat([gate.accept(x,m,True) for x,m in rows])
        if name not in ("literal","all_tokens"):
            need(torch.equal(active[:24],torch.eye(6,dtype=torch.bool).repeat_interleave(4,dim=0)))
            need(not active[24:].any())
        return gate,active[:36]
    (gate,opened),prep = timed(prepare)
    def learn():
        if name=="adam":
            return bp(net,train,y,opened)
        v,stats = robust(net,train,y)
        return v[:,129:].clone(),stats
    (v,detail),clock = timed(learn)
    return (gate,v),detail,dict(gate=prep,columns=clock)


@torch.no_grad()
def infer(net,data,inst):
    if inst is None:
        return net(**data,use_cache=False).logits[index(data)],None
    gate,v = inst
    if gate is None:
        with install(net,v):
            return net(**data,use_cache=False).logits[index(data)],None
    return inference(net,data,gate,v)
