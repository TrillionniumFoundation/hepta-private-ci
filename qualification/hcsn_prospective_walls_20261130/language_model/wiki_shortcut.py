"""Matched analog shortcut controls with measured per-layer response to a one-byte input."""
import argparse
import json
import os
from pathlib import Path
import time
if __name__=="__main__":
    from wiki_slots import lease
    _lease=lease("supplement",1)
import torch
from torch import nn
from lm import stream_ids,table_tensor
from wiki_model import Big
from wiki_same_core import update
from wiki_train import corpus,mask_check,panel,score


class AddInput(nn.Module):
    def __init__(self,block):
        super().__init__()
        self.block=block

    def forward(self,x):
        return x+self.block(x)


@torch.no_grad()
def sensitivity(model,rows):
    x=rows[:16,:-1].long()
    alt=x.clone();alt[:,16]=(alt[:,16]+17)%256
    h=model.embed(x)+model.pos
    k=model.embed(alt)+model.pos
    out=[]
    for block in model.blocks:
        h=block(h);k=block(k)
        diff=(h-k).abs()
        out.append({"causal_past_max":float(diff[:,:16].max()),
                    "perturbed_position_mean_abs":float(diff[:,16].mean()),
                    "later_positions_mean_abs":float(diff[:,17:].mean())})
    return out


def run(folder,table,arm,seed):
    start=time.perf_counter()
    (train,val,test),src=corpus(folder)
    torch.manual_seed(seed)
    model=Big(arm,table)
    count=sum(p.numel() for p in model.parameters())
    model.blocks=nn.Sequential(*(AddInput(b) for b in model.blocks))
    assert sum(p.numel() for p in model.parameters())==count
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.01,foreach=False)
    stream=stream_ids(len(train),16,seed)
    state=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"shortcut-restarts"
    state.mkdir(parents=True,exist_ok=True)
    resume=state/f"{arm}-{seed}.pt"
    completed=0;prior_time=0.;io_time=0.
    if resume.exists():
        saved=torch.load(resume,map_location="cpu",weights_only=True)
        assert saved["arm"]==arm and saved["seed"]==seed
        model.load_state_dict(saved["model"]);opt.load_state_dict(saved["optimizer"])
        completed=saved["updates"];prior_time=saved["seconds"]
        del saved
        for _ in range(completed):next(stream)
    start_fit=time.perf_counter()
    for j in range(completed+1,2049):
        update(model,opt,train[next(stream)].long())
        if j%128==0:
            tick=time.perf_counter()
            temp=resume.with_suffix(".tmp")
            torch.save({"arm":arm,"seed":seed,"model":model.state_dict(),"optimizer":opt.state_dict(),
                        "updates":j,"seconds":prior_time+tick-start_fit-io_time},temp)
            temp.replace(resume);io_time+=time.perf_counter()-tick
    fit=prior_time+time.perf_counter()-start_fit-io_time
    model.eval();v=panel(val);t=panel(test)
    return {"arm":arm,"seed":seed,"params":count,"updates":2048,"training_targets":2097152,
            "source_train_sha256":src["partitions"]["train"]["stream_sha256"],
            "fit_seconds":fit,"resumed_at_update":completed,"snapshot_io_seconds_this_attempt":io_time,"validation":score(model,v),"test":score(model,t),
            "causal_errors":mask_check(model,v),"per_stage_intervention":sensitivity(model,v),
            "complete_seconds":time.perf_counter()-start}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("table",type=Path)
    p.add_argument("arm",choices=("physical","lif"));p.add_argument("seed",type=int)
    p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    report=run(a.root,table_tensor(json.loads(a.table.read_text())),a.arm,a.seed)
    temp=a.out.with_suffix(".tmp");temp.write_text(json.dumps(report,separators=(",",":"),allow_nan=False)+"\n");temp.replace(a.out)
    path=Path(os.environ.get("TMPDIR","/tmp"))/"037661-editing-runtime"/"shortcut-restarts"/f"{a.arm}-{a.seed}.pt"
    path.unlink(missing_ok=True)
