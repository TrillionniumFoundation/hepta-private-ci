"""Bounded memory service transfer, using one file at a time and no stored activations."""
import json
from pathlib import Path
import sys
import time

import numpy as np

from prefix import Q,root
from ..model import HERE,learn,decisions,require,quant
from ..score import choose,dev_files,events
from ...score import decide
from .bank import compile_heads,run,refusals,safe,audit


def add(previous,current,maximum=()):
    for k,v in current.items():
        if k in maximum:
            previous[k] = max(v,previous.get(k,v))
        else:
            previous[k] = previous.get(k,0)+v


def evaluate_block(model,heads,binary,identity,x,z):
    values,record = {},{}
    for k,w in heads.items():
        design = x if k=="gate" else z
        features = quant(design)
        code = root(["sgd-local-operation-v1",identity,k,model.available])
        y,log = run(binary,k,code,features,w)
        values[k] = y
        record[k] = dict(log,encoder=code,weights=root(w.tolist()))
    tick = time.perf_counter_ns()
    staged = (values["staged"][:,:53]/Q)@model.similarity+.5*(values["staged"][:,53:]/Q)
    projection_ns = time.perf_counter_ns()-tick
    g = np.c_[x[:,:64],np.ones(len(z)),x[:,64:]]@model.gate/Q
    ref = model.rank(z,z)["combined"]
    gate_ok,gate = audit(g,values["gate"],safe(x,heads["gate"],False))
    action_ok,combined = audit(ref,values["combined"],safe(z,heads["combined"],True))
    expected = np.where(decide(g)==0,-1,np.where(decide(g)<0,-2,choose(ref)))
    def end(pred):
        return np.where(decide(values["gate"])==0,-1,
               np.where(decide(values["gate"])<0,-2,pred))
    final = end(choose(values["combined"]))
    accept = gate_ok&((decide(values["gate"])==0)|action_ok)
    require(not (accept&(expected!=final)).any(),"guarded divergence")
    used = end(choose(staged))
    return record,gate,combined,projection_ns,dict(
        staged_maximum_ticks=float(np.abs((staged-ref)*Q).max()),
        staged_rank_changes=int((choose(ref)!=choose(staged)).sum()),
        staged_final_changes=int((expected!=used).sum()),final_changes=int((expected!=final).sum()),
        eligible=int(accept.sum()),eligible_calls=int((accept&(final>=0)).sum()),
        withheld=int((~accept).sum()),disagreements_released=int((accept&(expected!=final)).sum()))


def run_all(repo,binary):
    model,_,info = learn(repo)
    require(info==json.loads((HERE/"frozen.json").read_bytes()),"frozen heads")
    prior = json.loads((HERE/"results.json").read_bytes())
    tick = time.perf_counter_ns()
    heads = compile_heads(model)
    fold_ns = time.perf_counter_ns()-tick
    bad = refusals(binary,heads["combined"])
    ix = np.r_[np.arange(64),np.arange(65,321)]
    keys = []
    count = projection = 0
    gate,combined,comparisons,record,timings = {},{},{},{},{}
    for filename,sha,items in dev_files(repo):
        require(prior["files"][filename]==sha,"changed files")
        batch,_,ids,_,_ = events.batches(items)
        x = batch.features[:,ix]
        z = np.stack([view for d in items for _,view,first,action in decisions(d)])
        require(len(z)==len(x) and np.linalg.norm(z,axis=1).max()<=1+1e-12 and
                np.abs(model.similarity).max()<=1+1e-12,"norm mismatch")
        keys.extend(ids)
        count += len(z)
        blocks,g,c,p,score = evaluate_block(model,heads,binary,root(info),x,z)
        add(gate,g,("maximum_ticks","bound_ticks"))
        add(combined,c,("maximum_ticks","bound_ticks"))
        add(comparisons,score,("staged_maximum_ticks",))
        projection += p
        for k,b in blocks.items():
            add(timings.setdefault(k,{}),b.pop("timing"))
            ident = {j:b.pop(j) for j in ("heads","widths","weights","encoder","parameters")}
            total = record.setdefault(k,dict(ident))
            require(all(total[j]==v for j,v in ident.items()),"changed native identity")
            add(total,b)
    require(count==prior["decisions"] and root(sorted(keys))==prior["roster"],"cases")
    return dict(loaded=record,rows=count,rejected=bad,gate=gate,combined=combined,
        unguarded_pass=not (gate["changes"] or combined["changes"]),comparisons=comparisons,
        timing=dict(fold_ns=fold_ns,projection_ns=projection,profiles=timings))


if __name__=="__main__":
    print(json.dumps(run_all(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
