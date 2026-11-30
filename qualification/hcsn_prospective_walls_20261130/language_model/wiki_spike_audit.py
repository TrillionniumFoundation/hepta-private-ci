"""Measure within-position activity and cross-fitted time-only predictive information."""
import argparse
import hashlib
import json
import math
from pathlib import Path
if __name__=="__main__":
    from wiki_slots import lease
    _lease=lease("supplement",1)
import torch
from lm import table_tensor
from wiki_model import Big
from wiki_train import corpus,panel
from wiki_shortcut import sensitivity


@torch.no_grad()
def audit(model,rows,arm):
    model.eval()
    spikes=[]
    hooks=[]
    if arm=="lif":
        for b in model.blocks:
            events=[]
            def capture(_,args,events=events):
                z=args[0].detach()
                assert bool(((z==0)|(z==1)).all())
                events.append(z.sum((0,1)))
            hooks.append(b.mix.register_forward_pre_hook(capture))
            spikes.append(events)
    logits=torch.cat([model(x[:,:-1].long()) for x in rows.split(16)],0)
    for h in hooks:h.remove()
    probabilities=logits.double().softmax(-1)
    y=rows[:,1:].long()
    # The prediction for each row depends only on model predictions from the opposite fold.
    controls=torch.empty_like(probabilities)
    for i in range(2):
        controls[i::2]=probabilities[1-i::2].mean(0)
    def bpb(p):
        return float(-p.gather(2,y[:,:,None]).squeeze(-1).clamp_min(1e-300).log2().mean())
    bits=[]
    for events in spikes:
        n=len(rows)*rows[:,:-1].shape[1]
        counts=torch.stack(events).sum(0)
        bits.append({"firing_fraction":float(counts.sum()/(n*len(counts))),
                     "never_fired_units":int((counts==0).sum()),
                     "always_fired_units":int((counts==n).sum()),"units":len(counts)})
    return {"held_targets":y.numel(),"model_bpb":bpb(probabilities),"time_only_bpb":bpb(controls),
            "mean_within_position_logit_variance":float(logits.double().var(0,unbiased=False).mean()),
            "spikes_by_block":bits,"per_stage_intervention":sensitivity(model,rows)}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("corpus",type=Path);p.add_argument("table",type=Path)
    p.add_argument("states",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    (_,v,_),source=corpus(a.corpus);rows=panel(v)[:256];table=table_tensor(json.loads(a.table.read_text()));out={}
    for arm in ("physical","lif"):
        arm_rows={}
        for tag in ("init","2M","8M"):
            torch.manual_seed(17);m=Big(arm,table);fingerprint=None
            if tag!="init":
                path=a.states/f"{arm}-17-states"/f"{tag}.pt"
                ck=torch.load(path,map_location="cpu",weights_only=True)
                assert ck["seed"]==17 and ck["arm"]==arm
                m.load_state_dict(ck["state"]);fingerprint=hashlib.sha256(path.read_bytes()).hexdigest()
            arm_rows[tag]=audit(m,rows,arm)
            arm_rows[tag]["checkpoint_sha256"]=fingerprint
        out[arm]=arm_rows
    a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
