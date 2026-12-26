"""Rebuild the two previously measured column sets and enroll the same query bank for each."""
from hashlib import sha256
import json
import os
from statistics import median
import torch

from ..contrast.train import parse
from ..interval.solve import robust
from ..interval.train import digest
from ..joint.bank import observe
from ..joint.replay import inputs,metrics
from ..replay import check,save,snapshot,timed
from ..solve import need
from ..source import load
from ..window.fit import bp
from .data import HERE,development
from .gate import METHODS,Encoder,Match,forward


def train(a):
    (net,tok,f,_,receipt),init = timed(lambda:load(a.model,a.repository))
    encoder,extra = timed(lambda:Encoder(os.environ["MINI"]))
    base = snapshot(net)
    dev = development(f)
    data = inputs(tok,f,False)
    labels = [tok(x["target_text"],add_special_tokens=False)["input_ids"][0] for x in f["tasks"]]
    reference = json.loads((HERE.parent/"window/sealed.json").read_bytes())
    rounds = []
    for i in range(4):
        step = {}
        group = {}
        for k in (("semantic","adam") if i in (0,3) else ("adam","semantic")):
            def fit():
                gate,z = timed(lambda:Match(encoder,f,k))
                active,application = timed(lambda:gate(dev))
                need(torch.equal(active[:24],torch.eye(6,dtype=torch.bool).repeat_interleave(4,0)))
                if k=="adam":
                    (v,detail),cost = timed(lambda:bp(net,data,labels,active))
                else:
                    (w,detail),cost = timed(lambda:robust(net,data,labels))
                    v = w[:,129:].clone()
                return v,gate,dict(enroll=z,route_dev=application,solve=cost)
            (v,gate,parts),total = timed(fit)
            step[k] = dict(total=total,**parts)
            group[k] = (v,gate)
            need(digest(v)==reference["methods"]["adam" if k=="adam" else "prototype"]["weights"])
            check(net,base)
        need(torch.equal(group["semantic"][1].table,group["adam"][1].table))
        if rounds:
            need(torch.equal(group["semantic"][1].table,table))
        table = group["semantic"][1].table
        rounds.append(step)
    meta,instances = {},{}
    panel = observe(net,data)
    for k in METHODS[:-1]:
        v,gate = group[k] if k in group else (group["semantic"][0],Match(encoder,f,k))
        act = gate(dev)
        raw = forward(net,data,act,v)
        outcome = metrics(raw,panel.original,labels)
        meta[k] = dict(weights=digest(v),dev=outcome,uses=int(act.sum()),
                       accepted=outcome["hits"]==6 and outcome["kept"]>=11)
        instances[k] = (gate,v)
        check(net,base)
    paths = ["PLAN.md","minilm.json","data.py","gate.py","train.py","evaluate.py","test_gate.py",
             "../window/sealed.json","../window/results.json","../contrast/results.json","../interval/results.json"]
    sources = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in paths}
    for name,value in reference["source"].items():
        need(sha256((HERE.parent/"window"/name).read_bytes()).hexdigest()==value)
    lock = dict(source=sources,methods=meta,model=receipt["model"],revision=receipt["revision"],
                bank=digest(table),bank_bytes=table.numel()*table.element_size(),
                encoder_parameters=sum(t.numel() for t in encoder.model.parameters()),
                encoder_bytes=sum(t.numel()*t.element_size() for t in encoder.model.parameters()))
    clocks = {k:{p:{u:median(b[k][p][u] for b in rounds[1:]) for u in rounds[0][k][p]}
                 for p in rounds[0][k]} for k in group}
    timing = dict(load=init,extra_load=extra,rounds=rounds,median=clocks)
    assets = net,base,tok,f,labels,instances
    return lock,timing,assets


if __name__=="__main__":
    args = parse()
    lock,timing,assets = train(args)
    save(args.out/"sealed.json",lock)
    save(args.out/"times.json",timing)
    print([(k,v["uses"],v["accepted"]) for k,v in lock["methods"].items()])
