"""Charge complete interventions on identical original logits, routes and last hidden states."""
from collections import Counter
from .train import VARIANTS,BASES,ALL


def apply(net,panel,picks,words,main,models,series,name):
    import torch
    from ..solve import final
    from ..scope.score import lookup
    out = panel.original
    idx = torch.where(picks>=0)[0]
    fail = torch.zeros(len(picks),dtype=torch.bool)
    if not len(idx):
        return out,None,fail
    if name=="raise":
        return lookup(out,picks,words),None,fail
    y = out.clone()
    ids = picks[idx]
    h = panel.base[idx]
    if name in BASES:
        y[idx] = final(net,h+8.*series[name][ids])
        return y,None,fail
    extra = (2,) if name=="dense" else ()
    scale,ok = models[name].values(h.numpy(),out[idx].numpy(),ids.numpy(),*extra)
    s = torch.from_numpy(scale)
    z = final(net,h+main[ids]*s[:,None])
    fail[idx] = torch.from_numpy(~ok)
    z[~torch.from_numpy(ok)] = out[idx][~torch.from_numpy(ok)]
    y[idx] = z
    return y,s,fail


def flags(rows,reference=None):
    ok = {}
    for k,r in rows.items():
        field = "hits" if k in ("registered","rewrite") else "kept"
        limit = .75 if k=="rewrite" else .95
        target = limit*r["count"]
        if reference is not None:
            target = max(target,reference[k][field])
        ok[k] = (r[field]>=target and r["failed"]==0 and r["short"]==0
                 and r.get("sum_kl",0.)<=.005*r["count"])
    return ok


def account(train,per_batch):
    report = {}
    for unit in ("cpu_ms","wall_ms"):
        parts = Counter()
        for bank in train["banks"]:
            parts.update({k:v[unit] for k,v in bank.items()})
        measured = per_batch[unit]
        common = parts["registration"]+sum(measured[k] for k in ("tokens","trunk","gate"))
        data = {}
        for name in ALL:
            fit = parts[name]
            if name in VARIANTS:
                fit += parts["direction"]+parts["affine"]
            data[name] = dict(fit=fit,intervention=measured[name],total=common+fit+measured[name])
        report[unit] = dict(common=common,methods=data,
            faster={k:data["sparse"]["total"]<data[k]["total"] for k in ALL if k!="sparse"})
    return report
