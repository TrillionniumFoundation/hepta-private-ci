"""Freeze training only. No WikiText test access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import torch

from ..interval.train import digest
from ..joint.replay import inputs, scoring
from ..joint.bank import observe
from ..replay import check, save, snapshot, timed
from ..solve import batch, need
from ..source import load
from .data import training
from .fit import fit, METHODS

HERE = Path(__file__).parent


def build_data(net,tok,f,wiki):
    t = inputs(tok,f,False)
    target = [tok(a["target_text"],add_special_tokens=False)["input_ids"][0] for a in f["tasks"]]
    near,text = training(wiki,tok,f)
    def chunks(rows):
        return [batch(tok,rows[i:i+16]) for i in range(0,len(rows),16)]
    return t,chunks(near),chunks([z[0] for z in text]),target,text


def run(model,wiki,repo):
    (net,tok,f,_,receipt),init = timed(lambda:load(model,repo))
    base = snapshot(net)
    (train,near,natural,targets,text),prep = timed(lambda:build_data(net,tok,f,wiki))
    inst,meta,clocks = {},{},[]
    ref = json.loads((HERE/"../interval/sealed.json").read_bytes())
    for j in range(4):
        order = METHODS[2*j:]+METHODS[:2*j]
        if j%2:
            order = order[::-1]
        record = dict(order=list(order))
        for m in order:
            (v,detail),record[m] = timed(lambda:fit(net,train,near,natural,targets,m))
            new = dict(identity=None if v is None else digest(v),detail=detail)
            if j==0:
                meta[m] = new
                if v is not None:
                    inst[m] = v
            else:
                need(new==meta[m])
            check(net,base)
            print("round",j,m,flush=True)
        clocks.append(record)
    need(meta["interval"]["identity"]==ref["candidates"]["interval"]["sha256"])
    need(meta["bp"]["identity"]==ref["candidates"]["bp"]["sha256"])
    dev = observe(net,train)
    for m,info in meta.items():
        if m not in inst:
            info.update(accepted=False)
            continue
        v = inst[m]
        if m in ("natural","confusable","both","loose"):
            need(torch.equal(v[:,129:],inst["interval"][:,129:]))
        score = scoring(net,v,train,dev,targets)
        info.update(dev=score,accepted=score["hits"]==6 and score["kept"]>=11)
        check(net,base)
    paths = ("PLAN.md","extract.py","data.py","fit.py","train.py","evaluate.py",
             "../interval/sealed.json","../interval/results.json","../interval/prompts.py",
             *["../interval/"+k for k in ref["code"]])
    hashes = {p:sha256((HERE/p).read_bytes()).hexdigest() for p in paths}
    for k,v in ref["code"].items():
        need(hashes["../interval/"+k]==v)
    med = {m:{key:median(e[m][key] for e in clocks[1:]) for key in ("cpu_ms","wall_ms")} for m in METHODS}
    frozen = dict(model=receipt["model"],revision=receipt["revision"],source=hashes,
                  methods=meta,new_test_contexts=0,extra_training=dict(confusable=192,wiki=128))
    times = dict(load=init,input_processing=prep,rounds=clocks,median=med)
    return frozen,times,(net,tok,f,base,targets,text,inst)


def parse():
    parser = argparse.ArgumentParser()
    for name in ("model","wiki","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--repository",default=".")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    return args


if __name__=="__main__":
    args = parse()
    frozen,times,_ = run(args.model,args.wiki,args.repository)
    save(args.out/"sealed.json",frozen)
    save(args.out/"fit_time.json",times)
    print({m:z["accepted"] for m,z in frozen["methods"].items()})
