"""Wider real-trunk language training with strict byte, wall, and validation endpoints."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import time
if __name__=="__main__":
    import sys
    from wiki_slots import lease,key_lease
    _path=Path(sys.argv[-1])
    owner_file=_path.parent/"externally-owned"/_path.name
    if owner_file.exists():
        print("Fit delegated to a different declared host; no local model trained:",owner_file.read_text().strip(),flush=True)
        raise SystemExit(0)
    _guard=key_lease(_path)
    if _path.is_file():
        _done=json.loads(_path.read_text())
        assert _done["arm"]==sys.argv[-3] and _done["seed"]==int(sys.argv[-2]) and "full_test" in _done["marks"]["8M"]
        raise SystemExit(0)
    _lease=lease("wiki",2)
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
def cached_score(model,rows,cache):
    """Checkpoint independent 1,024-window evaluation groups without changing row-order reductions."""
    cache.mkdir(parents=True,exist_ok=True)
    losses=[];hits=[]
    for group,blocks in enumerate(rows.split(1024)):
        output=cache/f"{group:04}.npz"
        if output.is_file():
            with np.load(output,allow_pickle=False) as saved:
                loss=torch.from_numpy(saved["nll"]);hit=torch.from_numpy(saved["correct"])
            assert loss.shape==hit.shape==(len(blocks),T) and hit.dtype==torch.bool
        else:
            part_loss=[];part_hit=[]
            for row in blocks.split(32):
                x=row.long();z=model(x[:,:-1]);y=x[:,1:]
                nll=F.cross_entropy(z.flatten(0,1),y.reshape(-1),reduction="none").reshape(-1,T)
                part_loss.append(nll);part_hit.append(z.argmax(-1)==y)
            loss=torch.cat(part_loss);hit=torch.cat(part_hit)
            temp=output.with_suffix(".writing")
            with temp.open("wb") as out:np.savez(out,nll=loss.numpy(),correct=hit.numpy())
            temp.replace(output)
        losses.append(loss);hits.append(hit)
    return metrics(torch.cat(losses),torch.cat(hits))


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
    temp=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"restart"
    temp.mkdir(parents=True,exist_ok=True)
    resume_path=temp/(out.stem+".pt")
    marks={};prior=0.;j=0;phase=None;recovery=[];io_time=0.
    for tag in ("2M","wall","8M"):
        for base in (state_dir,out.parent/(out.stem+"-states")):
            path=base/(tag+".pt")
            if not path.is_file():continue
            record=torch.load(path,map_location="cpu",weights_only=True)
            assert record["arm"]==arm and record["seed"]==seed
            marks[tag]={"updates":record["updates"],"train_bytes":1024*record["updates"],
                        "fit_seconds":record["training_seconds"],"file":str(path)}
            break
    inherited={v["updates"]:v["file"] for v in marks.values()}
    if resume_path.is_file():
        saved=torch.load(resume_path,map_location="cpu",weights_only=True)
        assert saved["arm"]==arm and saved["seed"]==seed
        model.load_state_dict(saved["model"]);optimizer.load_state_dict(saved["optimizer"])
        j=saved["updates"];prior=saved["seconds"];phase=saved["phase"]
        recovery=saved["recovery"]+[{"resumed_model_and_adam_at":j}]
        del saved
    elif "8M" in marks and "wall" in marks and "2M" in marks:
        j=8192;prior=marks["8M"]["fit_seconds"]
        recovery.append({"replayed_only_evaluation":j})
    elif arm=="hybrid" and "2M" in marks:
        saved=torch.load(marks["2M"]["file"],map_location="cpu",weights_only=True)
        model.load_state_dict(saved["state"]);j=2048;prior=saved["training_seconds"];del saved
        phase={"batches":[410,410,410,409,409],"seconds":None,"total_seconds":prior,
               "source":"Recovered original direct-stage wall from checkpoint; optimizer state is empty at start of BP."}
        recovery.append({"resumed_completed_direct_model_at":j})
    elif marks:
        recovery.append({"required_seeded_reconstruction_of_missing_adam_state":True,"inherited_scores":sorted(marks)})
    for _ in range(j):next(feed)
    initial=time.perf_counter()-start;fit_clock=time.perf_counter()
    def elapsed_now():return prior+time.perf_counter()-fit_clock-io_time
    def save_resume(n,elapsed):
        nonlocal io_time
        t=time.perf_counter();tmp=resume_path.with_suffix(".tmp")
        torch.save({"model":model.state_dict(),"optimizer":optimizer.state_dict(),"updates":n,"seconds":elapsed,
                    "phase":phase,"recovery":recovery,"arm":arm,"seed":seed},tmp)
        tmp.replace(resume_path);io_time+=time.perf_counter()-t
    def snapshot(tag,n,elapsed):
        nonlocal io_time
        if tag in marks:return
        tick=time.perf_counter();f=state_dir/(tag+".pt")
        torch.save({"state":model.state_dict(),"updates":n,"seed":seed,"arm":arm,"training_seconds":elapsed},f.with_suffix(".tmp"))
        f.with_suffix(".tmp").replace(f)
        marks[tag]={"updates":n,"train_bytes":n*1024,"fit_seconds":elapsed,"file":str(f)}
        print(arm,seed,tag,n,round(elapsed,3),flush=True)
        io_time+=time.perf_counter()-tick
    if arm=="hybrid" and "2M" in marks and marks["2M"]["fit_seconds"]>=180 and "wall" not in marks:
        marks["wall"]={"unavailable":"Five-phase model was not deployable by the time budget","fit_seconds":marks["2M"]["fit_seconds"]}
    wall_pending="wall" not in marks
    if arm=="hybrid" and j==0:
        phase=direct_program(model,rows,feed);j=2048
        elapsed=elapsed_now();snapshot("2M",j,elapsed);save_resume(j,elapsed)
        if elapsed>=180:
            marks["wall"]={"unavailable":"Five-phase model was not deployable by the time budget","fit_seconds":elapsed}
            wall_pending=False
    while j<8192 or wall_pending:
        ids=next(feed);x=rows[ids].long()
        optimizer.zero_grad(set_to_none=True)
        z=model(x[:,:-1])
        loss=F.cross_entropy(z.flatten(0,1),x[:,1:].reshape(-1))
        loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();j+=1
        elapsed=elapsed_now()
        if j in inherited:
            check_start=time.perf_counter()
            expected=torch.load(inherited[j],map_location="cpu",weights_only=True)["state"]
            deviation=max(float((v-expected[k]).abs().max()) for k,v in model.state_dict().items())
            recovery.append({"checked_replayed_trajectory_at":j,"max_parameter_difference":deviation})
            del expected
            io_time+=time.perf_counter()-check_start
        if j in (2048,8192):snapshot("2M" if j==2048 else "8M",j,elapsed)
        if wall_pending and elapsed>=180:
            snapshot("wall",j,elapsed);wall_pending=False
        if j%256==0:save_resume(j,elapsed)
    full_time=elapsed_now()
    model.eval();model.zero_grad(set_to_none=True);del optimizer
    vp,tp=panel(val),panel(test)
    for tag,rec in marks.items():
        if "file" not in rec:continue
        state_path=Path(rec.pop("file"))
        digest=hashlib.sha256(state_path.read_bytes()).hexdigest()
        cache=temp.parent/"wiki-evaluation"/out.stem/digest
        saved=torch.load(state_path,map_location="cpu",weights_only=True)
        model.load_state_dict(saved["state"]);del saved
        rec["causal_errors"]=mask_check(model,vp)
        for name,split,key in (("validation",vp,"validation"),("test",tp,"test")):
            stream_hash=source["partitions"][key]["stream_sha256"]
            rec[name]=cached_score(model,split,cache/(name+"-"+stream_hash))
        if tag=="8M":
            for name,split,key in (("full_validation",val,"validation"),("full_test",test,"test")):
                stream_hash=source["partitions"][key]["stream_sha256"]
                rec[name]=cached_score(model,split,cache/(name+"-"+stream_hash))
        print(arm,seed,tag,"B/B",round(rec["test"]["bpc"],5),flush=True)
    return {"arm":arm,"seed":seed,"params":params,"block_params":trunk,"source":source,
            "torch":torch.__version__,"device":"cpu","threads":torch.get_num_threads(),"cpu_affinity":sorted(os.sched_getaffinity(0)),
            "hybrid_direct_phase":phase,"recovery_events":recovery,"marks":marks,"init_seconds":initial,"total_fit_seconds":full_time,
            "snapshot_io_seconds":io_time,"complete_seconds":time.perf_counter()-start}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("dir",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("physical","lif","reference","transformer","hybrid"));p.add_argument("seed",type=int);p.add_argument("out",type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    r=run(a.dir,table_tensor(json.loads(a.table.read_text())),a.arm,a.seed,a.out)
    receipt_dir=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"wiki-receipts"
    receipt_dir.mkdir(parents=True,exist_ok=True)
    receipt=receipt_dir/a.out.name
    tmp=receipt.with_suffix(".tmp");tmp.write_text(json.dumps(r,separators=(",",":"),allow_nan=False)+"\n");tmp.replace(receipt)
    link=a.out.with_suffix(".pending")
    if link.is_symlink():link.unlink()
    link.symlink_to(receipt);link.replace(a.out)
    restart=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"restart"/(a.out.stem+".pt")
    restart.unlink(missing_ok=True)
    import shutil
    eval_cache=restart.parent.parent/"wiki-evaluation"/a.out.stem
    if eval_cache.exists():shutil.rmtree(eval_cache)
