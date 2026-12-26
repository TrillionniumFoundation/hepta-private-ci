"""Real hidden inputs for every method. Expanded controls do not change the output targets."""
import numpy as np
import torch

from ..hull.gate import make_row
from ..interval.solve import robust
from ..joint.bank import Panel, bp, observe, view
from ..solve import J, need, pre

METHODS = ("both","interval","natural","confusable","loose","bp","cold","warm")


def controls(net,batches):
    blocks = [observe(net,data) for data in batches]
    return Panel(*(torch.cat([getattr(p,k) for p in blocks]) for k in ("x","base","original")))


def sampling():
    g = torch.Generator().manual_seed(1568626)
    order = torch.cat([torch.randperm(332,generator=g) for _ in range(3)])[:768].reshape(32,24)
    need(len(order.unique())==332)
    return order


def optimizer(net,bank,panel,targets):
    labels = torch.tensor(targets).repeat_interleave(4)
    update = torch.zeros_like(bank,requires_grad=True)
    adam = torch.optim.Adam([update],lr=.05)
    history = []
    for ids in sampling():
        idx = torch.cat([torch.arange(24),ids+24])
        sub = Panel(panel.x[idx],panel.base[idx],panel.original[idx])
        ref = sub.original[24:].log_softmax(-1)
        adam.zero_grad(set_to_none=True)
        pred = sub.predict(net,bank+update).log_softmax(-1)
        loss = -pred[torch.arange(24),labels].mean()+(ref.exp()*(ref-pred[24:])).sum(-1).mean()
        need(torch.isfinite(loss))
        loss.backward()
        adam.step()
        history.append(float(loss.detach()))
    return bank+update.detach(),dict(backward=32,start=history[0],last=history[-1])


def fit(net,train,similar,natural,targets,name):
    if name=="bp":
        return bp(net,observe(net,train),targets,False)
    if name=="cold":
        v = torch.zeros(6,257)
        layer = net.gpt_neox.layers[5].mlp.dense_h_to_4h
        v[:,:128] = layer.weight[J:J+6]
        v[:,128] = layer.bias[J:J+6]
        return optimizer(net,v,controls(net,[train,*similar,*natural]),targets)
    v,initial = robust(net,train,targets)
    if name=="interval":
        return v,initial
    if name=="warm":
        return optimizer(net,v,controls(net,[train,*similar,*natural]),targets)
    extra = []
    if name!="natural":
        extra.extend(similar)
    if name!="confusable":
        extra.extend(natural)
    panel = observe(net,train)
    x = controls(net,extra).x
    layer = net.gpt_neox.layers[5].post_attention_layernorm
    evidence = []
    bound = 4 if name=="loose" else 8
    for i in range(6):
        joint = torch.cat([view(panel,i).x,x])
        try:
            raw,proof = make_row(joint.numpy(),layer.weight.numpy(),layer.bias.numpy(),bound)
        except ArithmeticError as exc:
            return None,dict(backward=0,failed_unit=i,reason=str(exc))
        row = torch.from_numpy(raw).float()
        act = pre(joint,row).flatten()
        err = float((act[:4]-8).abs().max())
        worst = float(act[4:].max())
        need(err<.001 and worst<=-bound+.001)
        v[i,:129] = row
        evidence.append(dict(positive_error=err,worst_negative=worst,norm=proof["normal_norm"],
                             active=proof["active"],gap=proof["projected_gap"]))
    return v,dict(backward=0,controls=len(x),units=evidence)
