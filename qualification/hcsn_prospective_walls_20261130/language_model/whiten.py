"""Orthogonalize physical channels without changing either initialized network function."""
import argparse
import copy
import json
from pathlib import Path
import time
import torch
from torch import nn
from torch.nn import functional as F
from lm import Model,T,causal,evaluate,split,stream_ids,table_tensor
from long_run import reference_table
from ptb import prepared


def make_white(model,table):
    x=table.double()
    eig,basis=torch.linalg.eigh(x.T@x/len(x))
    forward=(basis*eig.rsqrt())@basis.T
    inverse=(basis*eig.sqrt())@basis.T
    z=(x@forward).float()
    white=copy.deepcopy(model)
    with torch.no_grad():
        for block in white.blocks:
            block.table.copy_(z.reshape(8,8,4).permute(1,0,2).reshape(8,32))
            W=block.mix.weight.reshape(32,8,4).double()
            block.mix.weight.copy_((W@inverse.T).flatten(1).float())
    return white,{"singular_original":torch.linalg.svdvals(x).tolist(),"singular_whitened":torch.linalg.svdvals(z.double()).tolist(),
                  "singular_reference":torch.linalg.svdvals(reference_table().double()).tolist(),
                  "max_vertex_reconstruction_error":float((z.double()@inverse-x).abs().max()),
                  "whitening":forward.tolist(),"inverse":inverse.tolist()}


def check_function(a,b,V):
    rng=torch.Generator().manual_seed(29238)
    ids=torch.randint(V,(8,32),generator=rng)
    probe=torch.randn(8,32,V,generator=rng)
    def score(m):
        x=m.embed(ids).detach().requires_grad_(True)
        z=m.head(m.norm(m.blocks(x+m.pos)))
        (gradient,)=torch.autograd.grad((z*probe).sum(),x)
        return z.detach(),gradient
    x,g=score(a);y,h=score(b)
    scoreerr=float((x-y).abs().max())
    gerr=float((g-h).abs().max())
    assert scoreerr<1e-4 and gerr<1e-3
    return {"initial_logits_max_difference":scoreerr,"initial_input_gradient_max_difference":gerr}


def run(data,table,seed):
    (rows,val,test),src=data;V=len(src["vocab"])
    torch.manual_seed(seed)
    initial=Model("hepta",table,V)
    model,mat=make_white(initial,table)
    checks=check_function(initial,model,V)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    gen=stream_ids(len(rows),32,seed)
    start=time.perf_counter();monitor=0.;out=[]
    for j in range(1,7841):
        x=rows[next(gen)].long()
        opt.zero_grad(set_to_none=True)
        F.cross_entropy(model(x[:,:-1]).reshape(-1,V),x[:,1:].reshape(-1)).backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
        if j not in (980,7840):continue
        tick=time.perf_counter();model.eval();dev=torch.device("cpu")
        r={"step":j,"train_tokens":j*T*32,"fit_seconds":tick-start-monitor,
           "validation":evaluate(model,val,dev),"test":evaluate(model,test,dev),"causal_errors":causal(model,val,dev,V)}
        model.train();monitor+=time.perf_counter()-tick;out.append(r)
        print(seed,j,round(r["test"]["bpc"],4),flush=True)
    return {"seed":seed,"source":src,"spectral":mat,"initial_function":checks,"epochs":out}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("corpus",choices=("shakespeare","ptb"));p.add_argument("raw",type=Path)
    p.add_argument("ptb",type=Path);p.add_argument("table",type=Path);p.add_argument("seed",type=int);p.add_argument("out",type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    data=split(a.raw.read_bytes()) if a.corpus=="shakespeare" else prepared(a.ptb)
    r=run(data,table_tensor(json.loads(a.table.read_text())),a.seed);r["corpus"]=a.corpus
    a.out.write_text(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n")
