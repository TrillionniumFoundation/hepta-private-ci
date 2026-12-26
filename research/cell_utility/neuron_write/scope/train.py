"""Fit on declared edit requests, before converting any test paraphrases or neighbors."""
from hashlib import sha256
import os
from pathlib import Path
import sys

import numpy as np
import torch

from ..interval.train import digest
from ..joint.bank import observe
from ..replay import check,save,snapshot,timed
from ..semantic.gate import Encoder
from ..separate.certificate import Verifier
from ..separate.choose import fit
from ..solve import batch,final,need
from ..source import load
from .convert import identity
from .gates import Gates
from .registry import HERE,choose


def tensors(net,targets):
    norm = net.gpt_neox.final_layer_norm
    h = net.embed_out.weight.numpy()
    g,b = norm.weight.numpy(),norm.bias.numpy()
    stages = fit(h.astype(float)*g,h.astype(float)@b,targets)
    directions = {k:torch.from_numpy(stages[j]["direction"]) for j,k in [(0,"row"),(4,"four"),(32,"main")]}
    return directions,stages[32]["lower"]


def certificate(net,z,targets):
    last = net.gpt_neox.final_layer_norm
    v = Verifier(net.embed_out.weight.numpy(),last.weight.numpy(),last.bias.numpy())
    rows = [v.prove(x,t) for x,t in zip(z.numpy(),targets,strict=True)]
    return torch.from_numpy(np.stack([x for x,_ in rows])),[r for _,r in rows]


def adam(net,tok,text,targets):
    # Cached forward, equivalent to a one-hot identity gate on registration.
    data = batch(tok,text)
    panel = observe(net,data)
    v = torch.zeros(len(text),128,requires_grad=True)
    opt = torch.optim.Adam([v],lr=.05)
    y = torch.tensor(targets)
    losses = []
    for j in range(32):
        opt.zero_grad(set_to_none=True)
        logits = final(net,panel.base+8*v)
        loss = torch.nn.functional.cross_entropy(logits,y)
        need(torch.isfinite(loss))
        loss.backward()
        opt.step()
        losses.append(float(loss.detach()))
    return v.detach(),[losses[0],losses[-1]]


def one(net,tok,enc,table,bank,idx):
    targets = [c.new for c in bank]
    text = [c.text for c in bank]
    stats = {}
    gate,stats["lexical"] = timed(lambda:Gates(bank,table))
    need([gate.predict(s)["strict"] for s in text]==list(range(len(bank))))
    keys,stats["minilm"] = timed(lambda:enc(text))
    order = ["direction","adam"] if idx%2==0 else ["adam","direction"]
    for name in order:
        if name=="direction":
            (cols,low),stats[name] = timed(lambda:tensors(net,targets))
        else:
            (v,loss),stats[name] = timed(lambda:adam(net,tok,text,targets))
    (strong,bounds),stats["certify"] = timed(lambda:certificate(net,cols["main"],targets))
    cols.update(adam=v,certified=strong)
    receipt = dict(cases=identity([q.index for q in bank]),keys=digest(keys),bounds=bounds,lower=low,
                   columns={k:digest(x) for k,x in cols.items()},loss=loss,order=order)
    return receipt,stats,(bank,gate,keys,cols)


def train(folder,model,repo):
    seed = (HERE/"seed.txt").read_text().strip()
    clocks = {}
    (net,tok,_,_,spec),clocks["model"] = timed(lambda:load(model,repo))
    base = snapshot(net)
    enc,clocks["encoder"] = timed(lambda:Encoder(os.environ["MINI"]))
    (blocks,patterns,table,counts),clocks["registration"] = timed(lambda:choose(folder,tok,seed))
    runs,costs,banks = [],[],[]
    for j,b in enumerate(blocks):
        (lock,time,bank),runtime = timed(lambda:one(net,tok,enc,table,b,j))
        runs.append(lock)
        costs.append(dict(time,total=runtime))
        banks.append(bank)
        check(net,base)
        print("fit",j,flush=True)
    files = ["PLAN.md","convert.py","registry.py","gates.py","train.py","evaluate.py","score.py",
             "test_gates.py","test_score.py","../source.py","../semantic/minilm.json","../semantic/gate.py",
             "../separate/choose.py","../separate/certificate.py","../joint/bank.py","../solve.py",
             "../interval/train.py","../replay.py"]
    sources = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in files}
    lock = dict(sources=sources,seed=seed,counts=counts,banks=runs,model=spec["model"],revision=spec["revision"],
                backwards=dict(main=0,adam=32),examples_seen=0)
    return lock,dict(clocks,banks=costs),(net,base,tok,enc,banks,patterns,table)


def args():
    folder,model,repo,out = map(Path,sys.argv[1:])
    out.mkdir(exist_ok=False)
    return folder,model,repo,out


if __name__=="__main__":
    a,m,r,o = args()
    lock,t,_ = train(a,m,r)
    save(o/"sealed.json",lock)
    save(o/"fit_time.json",t)
    print(lock["counts"])
