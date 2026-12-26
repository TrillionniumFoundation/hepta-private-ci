"""Build columns with no observation, label or feedback beyond the six target tokens."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

import numpy as np
import torch

from ..contrast.train import parse
from ..replay import save,timed
from ..interval.train import digest
from ..semantic.train import train as previous
from ..solve import need
from .certificate import Verifier
from .choose import fit

HERE = Path(__file__).parent


def direct(head,gain,bias,y):
    stages,time = timed(lambda:fit(head.astype(float)*gain,head.astype(float)@bias,y))
    ver,prep = timed(lambda:Verifier(head,gain,bias))
    panels,rows,times = {},{},{}
    for j in (32,4,0):
        z = stages[j].pop("direction")
        pairs,times[j] = timed(lambda:[ver.prove(x,t) for x,t in zip(z,y,strict=True)])
        name = {32:"dual",4:"few",0:"row"}[j]
        panels[name] = torch.from_numpy(np.stack([v for v,r in pairs]))
        rows[name] = dict(stages[j],words=[r for v,r in pairs],weights=digest(panels[name]))
    clocks = dict(direction=time,prepare=prep,certify=times[32])
    clocks["primary"] = {k:sum(row[k] for row in clocks.values()) for k in time}
    clocks["other_proofs"] = [times[4],times[0]]
    return panels,rows,clocks


def train(a):
    prior,cost,assets = previous(a)
    ref = HERE.parent/"semantic"
    need(prior==json.loads((ref/"sealed.json").read_bytes()))
    net,base,tok,f,y,old = assets
    last = net.gpt_neox.final_layer_norm
    values = net.embed_out.weight.numpy(),last.weight.numpy(),last.bias.numpy()
    rounds = []
    for i in range(4):
        (cols,info,parts),total = timed(lambda:direct(*values,y))
        if i:
            need(rows==info)
        rows = info
        rounds.append(dict(parts,all=total))
    # Scale controls are constructed only after the direct solver has returned.
    cols.update(semantic=old["semantic"][1],adam=old["adam"][1])
    def size(x):
        return torch.linalg.vector_norm(x.double(),dim=1,keepdim=True)
    direction = cols["dual"].double()/size(cols["dual"])
    for k in ("semantic","adam"):
        cols[k+"_norm"] = (direction*size(cols[k])).float()
    cols["eight"] = direction.float()
    paths = ("PLAN.md","certificate.py","choose.py","train.py","test_bound.py","evaluate.py",
             "../semantic/sealed.json","../semantic/results.json","../semantic/seed.txt")
    sources = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in paths}
    receipt = dict(rows=rows,sources=sources,words={k:digest(v) for k,v in cols.items()},
                   sizes={k:(size(v)*8).flatten().tolist() for k,v in cols.items()},backward=0)
    mids = {u:{k:median(t[u][k] for t in rounds[1:]) for k in ("wall_ms","cpu_ms")}
            for u in ("direction","prepare","certify","primary","all")}
    return receipt,dict(median=mids,rounds=rounds,previous=cost),(*assets,cols)


if __name__=="__main__":
    a = parse()
    r,t,_ = train(a)
    save(a.out/"sealed.json",r)
    save(a.out/"times.json",t)
    print(t["median"])
