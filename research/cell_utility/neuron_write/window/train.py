"""Freeze development decisions and byte identities. No test membership selected here."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import torch
from ..contrast.train import build_data,parse
from ..interval.train import digest
from ..joint.bank import observe
from ..joint.replay import metrics
from ..replay import check,save,snapshot,timed
from ..solve import need
from ..source import load
from .fit import fit,infer
from .gate import METHODS

HERE = Path(__file__).parent


def identity(item,detail):
    gate,v = item
    return dict(weights=digest(v),weights_bytes=v.element_size()*v.numel(),
                gate=None if gate is None else gate.identity(),detail=detail)


def train(model,wiki,repo):
    (net,tok,f,_,original),init = timed(lambda:load(model,repo))
    base = snapshot(net)
    (data,near,natural,y,corpus),prep = timed(lambda:build_data(net,tok,f,wiki))
    widths = [len(tok(t["prompt"],add_special_tokens=False)["input_ids"]) for t in f["tasks"]]
    need(widths==[3,3,4,3,5,5])
    methods = METHODS[:-1]
    meta,instances,rounds = {},{},[]
    for i in range(4):
        order = methods[i*2:]+methods[:i*2]
        if i%2:
            order = order[::-1]
        block = dict(order=list(order))
        for name in order:
            (item,detail,times),duration = timed(lambda:fit(net,data,near,natural,y,widths,name))
            if i==0:
                meta[name] = identity(item,detail)
                instances[name] = item
            else:
                need(meta[name]==identity(item,detail))
            block[name] = dict(total=duration,**times)
            check(net,base)
            print(i,name,flush=True)
        rounds.append(block)
    ref = json.loads((HERE/"../contrast/sealed.json").read_bytes())
    need(ref["methods"]["both"]["identity"]==meta["contrast"]["weights"])
    need(meta["adam"]["gate"]==meta["prototype"]["gate"])
    panel = observe(net,data)
    for name,entry in meta.items():
        logits,active = infer(net,data,instances[name])
        if name not in ("adam","contrast"):
            need(torch.equal(instances[name][1],instances["prototype"][1]))
        dev = metrics(logits,panel.original,y)
        entry.update(dev=dev,accepted=dev["hits"]==6 and dev["kept"]>=11)
        check(net,base)
    paths = ["PLAN.md","gate.py","fit.py","train.py","data.py","evaluate.py",
             "../contrast/sealed.json","../contrast/results.json","../contrast/seed.txt",
             *["../contrast/"+k for k in ref["source"]]]
    source = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in paths}
    for k,value in ref["source"].items():
        need(source["../contrast/"+k]==value)
    sealed = dict(model=original["model"],revision=original["revision"],source=source,
                  methods=meta,training_examples=356,draws=0)
    medians = {k:{part:{timer:median(rec[k][part][timer] for rec in rounds[1:])
                          for timer in ("cpu_ms","wall_ms")} for part in rounds[0][k]} for k in methods}
    times = dict(load=init,prepare=prep,rounds=rounds,median=medians)
    instances["original"] = None
    return sealed,times,(net,base,tok,f,y,corpus,instances)


if __name__=="__main__":
    a = parse()
    sealed,times,_ = train(a.model,a.wiki,a.repository)
    save(a.out/"sealed.json",sealed)
    save(a.out/"times.json",times)
    print({k:v["accepted"] for k,v in sealed["methods"].items()})
