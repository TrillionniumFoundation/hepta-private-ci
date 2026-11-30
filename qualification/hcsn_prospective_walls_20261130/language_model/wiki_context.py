"""Counterfactual donor-prefix intervention on matched real held next-byte targets."""
import argparse
import hashlib
import json
import math
from pathlib import Path
if __name__=="__main__":
    from wiki_slots import lease
    _lease=lease("supplement",1)
import numpy as np
import torch
from lm import table_tensor
from wiki_model import Big
from wiki_train import corpus


def intervals(values,source_offsets):
    values=np.asarray(values,dtype=np.float64)
    groups,ids=np.unique(source_offsets//64,return_inverse=True)
    sums=np.bincount(ids,weights=values)
    sizes=np.bincount(ids)
    rng=np.random.default_rng(391781)
    samples=[]
    for _ in range(20):
        picks=rng.integers(0,len(groups),size=(500,len(groups)))
        samples.extend((sums[picks].sum(1)/sizes[picks].sum(1)).tolist())
    return {"mean":float(values.mean()),"conditional_ci95":np.quantile(samples,[.025,.975]).tolist(),
            "n_source_clusters":len(groups)}


@torch.no_grad()
def last_logp(model,x):
    return torch.cat([model(row.long())[:,-1].contiguous().double().log_softmax(-1) for row in x.split(32)],0)


@torch.no_grad()
def intervene(model,rows):
    indices=np.rint(np.linspace(0,len(rows)-1,4096)).astype(np.int64)
    assert len(np.unique(indices))==4096
    sel=rows[torch.from_numpy(indices)]
    x=sel[:,:-1];y=sel[:,-1].long()
    true=last_logp(model,x)
    tok=torch.arange(len(x))
    base=-true[tok,y]/math.log(2);pk=true.exp()
    results={}
    for k in (1,2,4,8,16,32,64):
        losses=[];kls=[]
        for offset in (697,1489):
            other=torch.roll(x,shifts=-offset,dims=0).clone()
            other[:,-k:]=x[:,-k:]
            logp=last_logp(model,other)
            if k==64:assert torch.equal(true,logp)
            losses.append(-logp[tok,y]/math.log(2))
            kls.append((pk*(true-logp)).sum(1)/math.log(2))
        donor=torch.stack(losses).mean(0);kl=torch.stack(kls).mean(0)
        results[str(k)]={"bpb":float(donor.mean()),"delta_vs_full":intervals((donor-base).numpy(),indices),
                         "prediction_KL_bits":intervals(kl.numpy(),indices),
                         "per_target_loss":donor.tolist(),"per_target_kl":kl.tolist()}
    return {"source_blocks":len(rows),"sample_target_count":len(x),
            "indices_i64_sha256":hashlib.sha256(indices.astype("<i8").tobytes()).hexdigest(),"history":results}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("directory","table","weights","out"):p.add_argument(k,type=Path)
    a=p.parse_args();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    (_,val,test),src=corpus(a.directory)
    ck=torch.load(a.weights,map_location="cpu",weights_only=True);assert ck["seed"]==17
    model=Big(ck["arm"],table_tensor(json.loads(a.table.read_text())));model.load_state_dict(ck["state"]);model.eval()
    result={"arm":ck["arm"],"updates":ck["updates"],"seed":ck["seed"],
            "checkpoint_sha256":hashlib.sha256(a.weights.read_bytes()).hexdigest(),
            "validation":intervene(model,val),"test":intervene(model,test)}
    temp=a.out.with_suffix(".tmp")
    temp.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n");temp.replace(a.out)
