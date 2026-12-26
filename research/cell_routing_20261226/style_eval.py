"""Replay six wordings on the same tape. Each renamed head sees its own observable state only."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import control,edge,NAMES,recover
from action_edge_eval import frozen
from choice_compare import test_tape
from edge_credit import allow
from edge_credit_eval import settings
from method_data import NONE,sha
from method_stage import sources
from prefix import HERE,require
from style_stage import recover as style,translate

LOCK = ("STYLE_PLAN.md","style_sources.json","style_stage.py","style_eval.py",
        "edge_credit_fit.json","edge_credit_eval.json","choice_eval1.json","action_edge.py",
        "edge_credit.py","method_eval.py","choice_compare.py")
ARMS = ("closed",*("limited_"+k for k in NAMES),*("always_"+k for k in NAMES))


def play(x,group,c,want,model):
    """State changes only after action, including on false calls."""
    n = int(group.max())+1
    state = np.full(n,NONE,int)
    out = np.where(c.gate,c.baseline,NONE)
    for batch in c.batches:
        here = batch[c.gate[batch]]
        now = here[want[here]]
        if len(now):
            out[now] = edge(x[now],c.rel,state[group[now]],model)
        state[group[here]] = out[here]
    return out


def measures(a,base,c,use):
    call = base.label!=NONE
    hit = a==base.label
    exact = int((call&hit).sum())
    no = int((~call&hit).sum())
    mis = int((call&c.gate&~hit).sum())
    ok = np.bincount(base.group[~hit],minlength=base.group.max()+1)==0
    res = dict(n=len(hit),total=no+exact,exact=exact,wrong=mis,
               balanced=float((exact/call.sum()+no/(~call).sum())/2),perfect=int(ok.sum()),
               requests=int(use.sum()),actions=sha(a),reads=sha(use))
    return res,ok


def collect(base,d,back,gate,w,heads,threshold,masks):
    c = control(d.base,d.group,d.depth,d.catalog,gate,w,threshold)
    require(np.array_equal(translate(back,d.label),base.label),"target alignment")
    decisions,good,reads,doc = {},{},{},{}
    for name in ARMS:
        if name=="closed":
            use = np.zeros_like(gate)
            choice = np.where(gate,c.baseline,NONE)
        else:
            kind,key = name.split("_")
            if kind=="limited":
                use,_ = allow(c,d.group,masks[key])
                wants = use
            else:
                use,wants = c.eligible,gate
            choice = play(d.base,d.group,c,wants,heads[key])
        decision = translate(back,choice)
        res,ok = measures(decision,base,c,use)
        res["changes"] = int((gate&(choice!=c.baseline)).sum())
        decisions[name],good[name],reads[name],doc[name] = decision,ok,use,res
    return decisions,good,reads,doc


def check_original(docs):
    credit = json.loads((HERE/"edge_credit_eval.json").read_text())
    earlier = json.loads((HERE/"choice_eval1.json").read_text())["methods"]
    for k,row in docs.items():
        if k.startswith("always_"):
            t = earlier[k.split("_")[1]]
            require(t["choices"]==row["actions"],"full original policy")
        else:
            t = credit["arms"]["pair" if k=="closed" else k.split("_")[1]]["policies"][
                "closed" if k=="closed" else "selected"]
            require(t["actions"]==row["actions"] and t["read"]==row["reads"],"limited policy")
        require(all(t[j]==row[j] for j in ("wrong","perfect","exact")),"reference counts")


def contrasts(good):
    delta = good[1:].astype(int).sum(axis=0)-5*good[0].astype(int)
    n = len(delta)
    rng = np.random.default_rng(52841)
    draws = np.concatenate([delta[rng.integers(n,size=(100,n))].sum(axis=1)/5
                            for _ in range(20)])
    return dict(mean_change=str(F(int(delta.sum()),5)),interval=np.quantile(draws,[0.025,0.975]).tolist(),
                union=int(good.any(axis=0).sum()),intersection=int(good.all(axis=0).sum()),
                successes=np.bincount(good.sum(axis=0),minlength=7).tolist())


def combine(arms,gate):
    docs = {}
    for k in ARMS:
        a,g,u = [np.array([arms[i][t][k] for i in range(6)]) for t in range(3)]
        inv = np.all(a==a[0],axis=0)
        b = np.all(u==u[0],axis=0)
        changes = []
        for j in range(6):
            changes.append(dict(changed=int((a[j]!=a[0]).sum()),use_changed=int((u[j]!=u[0]).sum()),
                                lost=int((g[0]&~g[j]).sum()),new=int((g[j]&~g[0]).sum())))
        docs[k] = dict(**contrasts(g),same_decision=int(inv.sum()),same_when_called=int((inv&gate).sum()),
                       called=int(gate.sum()),same_read=int(b.sum()),per_version=changes)
    return docs


def run(work,root,tape,sx,folder,reverse):
    base,gates = test_tape(root,tape)
    w,heads = recover(work)
    threshold = frozen()["threshold"]
    masks = {k:v["selected"] for k,v in settings()["results"].items()}
    arms,results = {},{}
    for i in range(5,-1,-1) if reverse else range(6):
        d,back = style(root,sx,base,folder,i)
        a,b,c,doc = collect(base,d,back,gates,w,heads,threshold,masks)
        if i==0:
            check_original(doc)
        arms[i] = a,b,c
        results[i] = dict(scores=doc,identity=d.identity(),order=sha(back))
        del d
    return dict(source=sources(LOCK),masks=masks,versions=results,contrasts=combine(arms,gates))


if __name__=="__main__":
    print(json.dumps(run(*(Path(p) for p in sys.argv[1:6]),bool(int(sys.argv[6]))),
                     sort_keys=True,separators=(",",":")))
