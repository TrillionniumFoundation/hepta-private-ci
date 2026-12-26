"""Reusable methods consume exactly the selected columns and the original terminal states."""
import numpy as np
import torch

from ..locality.project import project
from ..locality.radial import amplitude
from ..scope.score import lookup
from ..solve import final,need

METHODS = ("analytic","plain","bisect","fixed","adam","raise","project")


def outputs(net,panel,chosen,new,main,control,table,time,order):
    rows = torch.where(chosen>=0)[0]
    n = len(rows)
    gates = torch.zeros(len(chosen),len(new))
    if not n:
        return {},gates,torch.zeros_like(chosen,dtype=torch.bool)
    pick = chosen[rows]
    x = panel.base[rows]
    raw = panel.original[rows]
    word = new[pick]
    dirs = main[pick]
    def logit(v):
        return final(net,x+v[:,None]*dirs)
    def scale(count):
        v,ok = table.values(x.numpy(),raw.numpy(),pick.numpy(),count)
        v = torch.from_numpy(v)
        y = logit(v)
        y[v==0] = raw[v==0]
        return y,v,torch.from_numpy(~ok)
    def root():
        v,ok = amplitude(logit,word)
        y = logit(v)
        y[v==0] = raw[v==0]
        return y
    def optimal():
        return torch.from_numpy(np.stack([project(z,t)[0] for z,t in zip(raw.numpy(),word.tolist(),strict=True)]))
    methods = dict(analytic=lambda:scale(2),plain=lambda:scale(0),bisect=root,
                   fixed=lambda:final(net,x+8*dirs),adam=lambda:final(net,x+8*control[pick]),
                   **{"raise":lambda:lookup(raw,pick,new),"project":optimal})
    raw_out = {k:time(k,methods[k]) for k in order}
    raw_out["plain"] = raw_out["plain"][0]
    raw_out["analytic"],v,failed = raw_out["analytic"]
    gates[rows,pick] = v/8.
    packed = {}
    for k,y in raw_out.items():
        need(torch.isfinite(y).all())
        dense = panel.original.to(dtype=y.dtype,copy=True)
        dense[rows] = y
        packed[k] = dense
    failures = torch.zeros_like(chosen,dtype=torch.bool)
    failures[rows] = failed
    return packed,gates,failures


def qualify(report):
    a,b = report["analytic"],report["adam"]
    flags = {}
    for k,row in a.items():
        if k in ("registered","rewrite"):
            bar = .95 if k=="registered" else .75
            quality = row["hits"]>=max(b[k]["hits"],bar*row["count"])
        else:
            quality = row["kept"]>=max(b[k]["kept"],.95*row["count"]) and row["sum_kl"]<=.005*row["count"]
        flags[k] = quality and row["short"]==0 and row["failed"]==0
    return flags


def cost(clocks,measure):
    def part(k):
        return sum(b[k]["cpu_ms"] for b in clocks["banks"])
    common = measure["trunk"]+measure["lexical"]+measure["tokenize"]+part("lexical")
    training = dict.fromkeys(METHODS,0.)
    for k in ("fixed","analytic","plain","bisect"):
        training[k] = part("direction")
    training["adam"] = part("adam")
    training["analytic"] += part("prepare")
    training["plain"] += part("prepare")
    table = {k:common+a+measure[k] for k,a in training.items()}
    return dict(common=common,fit=training,totals=table,
                faster_than_bisection=table["analytic"]<table["bisect"],
                faster_than_adam=table["analytic"]<table["adam"])
