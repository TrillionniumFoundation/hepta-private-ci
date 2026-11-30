"""Wider real-trunk language training with strict byte, wall, and validation endpoints."""
import argparse
import json
import math
import os
from pathlib import Path
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from lm import metrics,stream_ids,table_tensor
from layer_write import normalize_code
from frozen import lda_head
from wiki_model import Big,BANKS,D,T,V


def corpus(directory):
    import hashlib
    m=json.loads((directory/"manifest.json").read_text())
    rows=[]
    for part in ("train","validation","test"):
        data=(directory/(part+".bytes")).read_bytes()
        assert hashlib.sha256(data).hexdigest()==m["partitions"][part]["stream_sha256"]
        rr=torch.from_numpy(np.frombuffer(data,dtype=np.uint8).copy()).unfold(0,T+1,T)
        assert len(rr)==m["partitions"][part]["full_blocks"]
        rows.append(rr)
    return rows,m


@torch.no_grad()
def score(model,rows):
    loss=[];correct=[]
    for row in rows.split(32):
        x=row.long()
        z=model(x[:,:-1]);y=x[:,1:]
        v=F.cross_entropy(z.flatten(0,1),y.reshape(-1),reduction="none").reshape(-1,T)
        loss.append(v);correct.append(z.argmax(-1)==y)
    return metrics(torch.cat(loss),torch.cat(correct))


@torch.no_grad()
def mask_check(model,rows):
    x=rows[:2,:-1].long()
    z=model(x)
    errors=[]
    for j in (1,8,32,63):
        alt=x.clone();alt[:,j:]=(alt[:,j:]+17)%V
        errors.append(float((z[:,:j]-model(alt)[:,:j]).abs().max()))
    assert max(errors)<1e-4
    return errors


def target_codes(count):
    prior=(count.sum(1)+.5)/(count.sum()+.5*V)
    yp=(count.sum(0)+.5)/(count.sum()+.5*V)
    l=((count+.5)/(count.sum(1,keepdim=True)+.5*V)).log()
    z=l-l.mean(1,keepdim=True);z-= (prior[:,None]*z).sum(0)
    U,S,vt=torch.linalg.svd(prior.sqrt()[:,None]*z,full_matrices=False)
    dirs=vt[:BANKS].T
    dirs=dirs*dirs[dirs.abs().argmax(0),torch.arange(BANKS)].sign()
    return normalize_code(z@dirs,prior),normalize_code(dirs,yp)


@torch.no_grad()
def direct_program(model,rows,feed):
    sizes=(410,410,410,409,409)
    count=torch.zeros(V,V,dtype=torch.float64)
    timing=[];start=time.perf_counter()
    for _ in range(sizes[0]):
        x=rows[next(feed)].long()
        both=x[:,:-1].reshape(-1)*V+x[:,1:].reshape(-1)
        count+=both.bincount(minlength=V*V).reshape(V,V)
    code,target=target_codes(count)
    model.pos.zero_()
    # Retain each FF input map so the hybrid BP phase can learn its zero-output map.
    for block in model.blocks:
        block.sender.temporal.weight.zero_();block.sender.temporal.bias.zero_()
        block.sender.ff[-1].weight.zero_();block.sender.ff[-1].bias.zero_()
        block.sender.drive.weight.zero_();block.sender.drive.bias.zero_()
        block.mix.weight.copy_(torch.eye(D));block.mix.bias.zero_()
    a=((D-2*code.square().sum(1))/(D-2*BANKS)).sqrt()
    tail=a[:,None]*code.new_tensor([1.,-1.]*((D-2*BANKS)//2))[None]
    emb=torch.cat((code,-code,tail),1)
    model.embed.weight.copy_(emb)
    model.blocks[0].sender.drive.weight[:,:BANKS].copy_(torch.eye(BANKS))
    timing.append(time.perf_counter()-start)
    for layer in range(1,4):
        start=time.perf_counter();gram=torch.zeros(D+1,D+1,dtype=torch.float64)
        rhs=torch.zeros(D+1,BANKS,dtype=torch.float64)
        for _ in range(sizes[layer]):
            x=rows[next(feed)].long()
            h=model.embed(x[:,:-1])+model.pos
            for i in range(layer):h=model.blocks[i](h)
            z=model.blocks[layer].sender.norm(h).flatten(0,1).double()
            z=torch.cat((z,torch.ones_like(z[:,:1])),-1)
            gram.addmm_(z.T,z);rhs.addmm_(z.T,target[x[:,1:].reshape(-1)])
        penalty=.001*gram[-1,-1]*torch.eye(D+1,dtype=torch.float64);penalty[-1,-1]=0.
        fit=torch.linalg.solve(gram+penalty,rhs)
        model.blocks[layer].sender.drive.weight.copy_(fit[:-1].T);model.blocks[layer].sender.drive.bias.copy_(fit[-1])
        timing.append(time.perf_counter()-start)
    start=time.perf_counter()
    n=torch.zeros(V,dtype=torch.float64);sums=torch.zeros(V,D,dtype=torch.float64);ss=torch.zeros(D,D,dtype=torch.float64)
    for _ in range(sizes[4]):
        x=rows[next(feed)].long();y=x[:,1:].reshape(-1)
        z=model.features(x[:,:-1]).flatten(0,1).double()
        n+=y.bincount(minlength=V);sums.index_add_(0,y,z);ss.addmm_(z.T,z)
    lda_head(model.head,n,sums,ss)
    timing.append(time.perf_counter()-start)
    return {"batches":list(sizes),"targets":[k*1024 for k in sizes],"seconds":timing}


def panel(rows):
    idx=torch.linspace(0,len(rows)-1,1024).round().long()
    assert idx.unique().numel()==1024
    return rows[idx]


def run(directory,table,arm,seed,out):
    start=time.perf_counter()
    (rows,val,test),source=corpus(directory)
    torch.manual_seed(seed)
    model=Big(arm,table)
    params=sum(p.numel() for p in model.parameters());trunk=sum(p.numel() for p in model.blocks.parameters())
    assert 500000<=params<=1000000
    optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    feed=stream_ids(len(rows),16,seed)
    selected=seed==17 and arm in ("physical","hybrid")
    if selected:
        state_dir=out.parent/(out.stem+"-states")
    else:
        state_dir=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"wiki-states"/out.stem
    state_dir.mkdir(parents=True,exist_ok=True)
    marks={};initial=time.perf_counter()-start;phase=None
    fit_clock=time.perf_counter();j=0;io_time=0.
    def snapshot(tag,n,elapsed):
        nonlocal io_time
        tick=time.perf_counter()
        f=state_dir/(tag+".pt")
        torch.save({"state":model.state_dict(),"updates":n,"seed":seed,"arm":arm,"training_seconds":elapsed},f.with_suffix(".tmp"))
        f.with_suffix(".tmp").replace(f)
        marks[tag]={"updates":n,"train_bytes":n*1024,"fit_seconds":elapsed,"file":str(f)}
        print(arm,seed,tag,n,round(elapsed,3),flush=True)
        io_time+=time.perf_counter()-tick
    wall_pending=True
    if arm=="hybrid":
        phase=direct_program(model,rows,feed);j=2048
        elapsed=time.perf_counter()-fit_clock-io_time
        snapshot("2M",j,elapsed)
        if elapsed>=180:
            marks["wall"]={"unavailable":"Five-phase model was not deployable by the time budget","fit_seconds":elapsed}
            wall_pending=False
    while j<8192 or wall_pending:
        ids=next(feed);x=rows[ids].long()
        optimizer.zero_grad(set_to_none=True)
        z=model(x[:,:-1])
        loss=F.cross_entropy(z.flatten(0,1),x[:,1:].reshape(-1))
        loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();j+=1
        elapsed=time.perf_counter()-fit_clock-io_time
        if j in (2048,8192):snapshot("2M" if j==2048 else "8M",j,elapsed)
        if wall_pending and elapsed>=180:
            snapshot("wall",j,elapsed);wall_pending=False
    full_time=time.perf_counter()-fit_clock-io_time
    model.eval();vp,tp=panel(val),panel(test)
    for tag,rec in marks.items():
        if "file" not in rec:continue
        saved=torch.load(rec.pop("file"),map_location="cpu",weights_only=True)
        model.load_state_dict(saved["state"])
        rec["causal_errors"]=mask_check(model,vp)
        rec["validation"]=score(model,vp);rec["test"]=score(model,tp)
        if tag=="8M":
            rec["full_validation"]=score(model,val);rec["full_test"]=score(model,test)
        print(arm,seed,tag,"B/B",round(rec["test"]["bpc"],5),flush=True)
    return {"arm":arm,"seed":seed,"params":params,"block_params":trunk,"source":source,
            "torch":torch.__version__,"device":"cpu","threads":torch.get_num_threads(),"cpu_affinity":sorted(os.sched_getaffinity(0)),
            "hybrid_direct_phase":phase,"marks":marks,"init_seconds":initial,"total_fit_seconds":full_time,
            "snapshot_io_seconds":io_time,"complete_seconds":time.perf_counter()-start}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("dir",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("physical","lif","reference","transformer","hybrid"));p.add_argument("seed",type=int);p.add_argument("out",type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    import fcntl
    lock_dir=a.out.parent/"worker_locks";lock_dir.mkdir(exist_ok=True)
    with (lock_dir/(a.out.stem+".lock")).open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        if a.out.is_file():
            present=json.loads(a.out.read_text())
            assert present["arm"]==a.arm and present["seed"]==a.seed and "full_test" in present["marks"]["8M"]
        else:
            r=run(a.dir,table_tensor(json.loads(a.table.read_text())),a.arm,a.seed,a.out)
            receipt_dir=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"wiki-receipts"
            receipt_dir.mkdir(parents=True,exist_ok=True)
            receipt=receipt_dir/a.out.name
            tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n");tmp.replace(receipt)
            link=a.out.with_suffix(".pending")
            if link.is_symlink():link.unlink()
            link.symlink_to(receipt);link.replace(a.out)
