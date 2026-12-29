"""Reproduce full, deletion, and rejoin with the locked source bank and ABI."""
import os
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np
import torch

from e2_cache import (C,SEEDS,L2,TOL,WIDTH,load,rollout,InitialStatePortfolio,
                      sha,assign,root_loss,check)
from e2_compact import compact,scatter
from e2_compare import evaluate,put
from e2_shard import (D,Y,MATRIX,N,Machine,pin,frame,reference_local,reference_merge)


def gradients(model,train,mask,w):
    # Original E2 with all 21 paths. Keep 256 in the data denominator
    # even after removing a shard. Regularization is unscaled.
    assign(model,w)
    values,obs = train
    costs,logp,_ = model.costs(values[mask],obs[mask],C)
    q = [p for m in model.readouts for p in (m.weight,m.bias)]
    ratio = len(costs)/len(values)
    obj = ratio*root_loss(costs,logp,0)+(L2/2)*sum(p.square().sum() for p in q)
    gradients = torch.autograd.grad(obj,q)
    norm = sum(g.square().sum() for g in gradients).sqrt().item()
    return obj.item(),norm


def dense(old,mask):
    # Direct solve on the full 21-path tensor. No HIA results, state
    # aggregation or received matrices are used to create this reference.
    idx = mask.repeat_interleave(21)
    x,y = old.x[:,idx],old.y[:,idx]
    p = old.hidden[:,idx]*old.log_weights[idx].exp().view(1,-1,1)
    check(p.shape==x.shape[:2]+(1,),"request mask")
    xt = (x*p).transpose(1,2)
    a = xt.bmm(x)
    a.diagonal(dim1=1,dim2=2).add_(L2*(3*Y/2))
    return torch.linalg.solve(a,xt.bmm(y))


def exact(a,b,label):
    if a!=b:
        i = next(j for j,(v,r) in enumerate(zip(a,b)) if v!=r)
        k = 8*(i//8)
        raise ArithmeticError((label,k//8,a[k:k+8].hex(),b[k:k+8].hex()))


def stage(machine,seed,train,dev):
    model = InitialStatePortfolio(Y,WIDTH,seed).double()
    test = rollout(model,dev)
    begin = perf_counter_ns()
    old = rollout(model,train)
    tab = compact(old)
    mass = scatter(tab,tab.logp.exp())
    rows = torch.cat((mass,tab.x,tab.y),-1).numpy().astype("<f8")
    check(rows.shape==(4,8*N,44) and len(train[0])==256,"shape")
    check(np.isfinite(rows).all() and (rows[:,:,0]>0).all(),"real row")
    prep = perf_counter_ns()-begin
    packets = []
    local = []
    for slot,block in enumerate(rows):
        for cell in range(8):
            raw = block[cell*N:(cell+1)*N].tobytes()
            begin = perf_counter_ns()
            part = machine.local(raw)
            dt = perf_counter_ns()-begin
            exact(part,reference_local(raw),("stats",seed,slot,cell))
            tag = pin(seed,slot,cell,1,part)
            packets.append((tag,part))
            local.append(dict(slot=slot,cell=cell,ns=dt,rows=sha(raw),
                              stats=sha(part),ticket=tag.digest))
    stages = []
    for step,cells in (("full",range(8)),("withdraw",[i for i in range(8) if i!=3]),
                       ("rejoin",range(8))):
        chosen = list(cells)
        keep = torch.tensor([j//32 in chosen for j in range(256)])
        result = []
        heads = []
        for slot in range(4):
            selected = [(t,m) for t,m in packets if t.slot==slot and t.cell in chosen]
            current = [t for t,_ in selected]
            start = perf_counter_ns()
            wire = frame(seed,slot,current,selected)
            assembled = perf_counter_ns()
            w = machine.merge(wire)
            stop = perf_counter_ns()
            reversed_wire = frame(seed,slot,current,selected[::-1])
            exact(wire,reversed_wire,"order")
            exact(w,machine.merge(reversed_wire),"reverse arrival")
            exact(w,reference_merge([m for _,m in selected]),("weights",seed,step,slot))
            result.append(w)
            heads.append(dict(slot=slot,packet_bytes=len(wire),wire=sha(wire),
                              sort_check_ns=assembled-start,merge_ns=stop-assembled,
                              readout=sha(w)))
        flat = b"".join(result)
        weights = torch.from_numpy(np.frombuffer(flat,dtype="<f8").copy()).view(4,D,Y)
        start = perf_counter_ns()
        truth = dense(old,keep)
        dense_ns = perf_counter_ns()-start
        errors = (weights-truth).abs().flatten(1).amax(1)
        value,grad = gradients(model,train,keep,weights)
        assessment = evaluate(model,dev,test,weights,0)
        check(float(errors.max())<=1e-9 and grad<=TOL,"qualification")
        stages.append(dict(step=step,cells=chosen,n=int(keep.sum()),heads=heads,
                           dense_ns=dense_ns,abs_max=errors.tolist(),autograd_norm=grad,
                           objective=value,dev=assessment,digest=sha(flat)))
        print(seed,step,value,grad,float(errors.max()),assessment,flush=True)
    check(stages[0]["digest"]==stages[2]["digest"]!=stages[1]["digest"],"restore")
    check(stages[0]["dev"]==stages[2]["dev"],"development replay")
    return dict(seed=seed,prepare_ns=prep,local=local,stages=stages,
                input_bytes=rows.nbytes,statistics_bytes=32*MATRIX.size)


def run(archive,output):
    path = Path(output)
    path.mkdir()
    machine = Machine(os.environ["E2_IMAGE"])
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    train,dev,meta = load(archive)
    report = dict(image=machine.image,bank=meta,torch=torch.__version__,numpy=np.__version__,
                  eta=0,L2=L2,gradient_limit=TOL,absolute_limit=1e-9,active=False,
                  independent_hosts=False,test_used=False,seeds=[])
    for seed in SEEDS:
        record = stage(machine,seed,train,dev)
        put(path/f"{seed}.json",record)
        report["seeds"].append(record)
    put(path/"e2_shard.json",report)


if __name__=="__main__":
    run(*sys.argv[1:])
