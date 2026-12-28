"""Cold-load the trained suffix into the original encoder, then replay raw inputs."""
import argparse
from collections import Counter
import hashlib
import time
from pathlib import Path
import torch

from tail_cache import (configure,stage,assets,preprocess,Tail,pool,output,input_bytes,require)
from retrieval import read_data,Suffix,seal,gallery,Allocation,metrics


def check(model,source,cache,fit,report):
    import json
    configure()
    t0=time.perf_counter()
    rows,bank,codec,rev,proc,enc=stage(model,source)
    frozen=json.loads((fit/'frozen.json').read_bytes())
    key='phase_update'
    controller,weights=torch.load(fit/(key+'.pt'),map_location='cpu',weights_only=True)
    actor=Allocation('phase')
    actor.load_state_dict(controller,strict=True)
    start,old,ref=read_data(cache)
    wrapper=Tail(enc)
    original=seal(wrapper)
    require(original==frozen[key]['encoder_initial'],"pre-update identity")
    wrapper.load_state_dict(weights,strict=True)
    require(seal(wrapper)==frozen[key]['encoder_updated']!=original and
            seal(actor)==frozen[key]['control_updated'],"applied identity")
    wrapper.requires_grad_(True)
    active={id(v) for v in wrapper.parameters()}
    inscope=[n for n,v in enc.named_parameters() if v.requires_grad]
    require({id(v) for v in enc.parameters() if v.requires_grad}==active,"trainable scope")
    shadow=Suffix(enc.config.text_config,weights).requires_grad_(True)
    calls=Counter()
    def hook(k):
        def count(m,args):
            calls[k]+=1
        return count
    handles=[m.register_forward_pre_hook(hook(k)) for k,m in
             [('vision',enc.vision_tower),('audio',enc.audio_tower),('language',enc.language_model)]]
    changed=[0]*4
    err,components,values=0.,0,[]
    for i,row in enumerate(rows):
        for m,r in enumerate(row['inputs']):
            raw=input_bytes(bank,r)
            tokens=preprocess(m,raw,codec,proc)
            h,l,mask,orig=old[4*i+m]
            require(torch.equal(mask,tokens['attention_mask'].unsqueeze(-1).float()),"mask")
            with torch.set_grad_enabled(i==0):
                full=enc(**tokens).last_hidden_state
                z=pool(full,mask)
                small=shadow(h,l)
                cached=pool(small,mask)
                require(torch.equal(full,small) and torch.equal(z,cached),"suffix equality")
                if i==0:
                    u=torch.linspace(-.5,.5,768)[None]
                    da=torch.autograd.grad(z,tuple(wrapper.parameters()),u)
                    db=torch.autograd.grad(cached,tuple(shadow.parameters()),u)
                    for a,b in zip(da,db,strict=True):
                        require(a.isfinite().all() and b.isfinite().all(),"derivative")
                        err=max(err,float((a-b).abs().max()))
                        components+=a.numel()
                values.append(z.detach())
                changed[m]+=int(not torch.equal(orig,z[0]))
        print(len(values),"verified",round(time.perf_counter()-t0,2),flush=True)
    for handle in handles:
        handle.remove()
    require(calls==dict(language=64,vision=32,audio=16) and err<1e-7,"coverage")
    require(assets(model)==rev and seal(wrapper)==frozen[key]['encoder_updated'],"model unchanged")
    with torch.no_grad():
        mean=ref[8:].mean(0)
        keys,labels=gallery(ref[:8],mean,6712)
        prob,w=actor(torch.cat(values).reshape(16,4,768)[:8],mean,keys)
        eval_result=metrics(prob,w,labels)
    wrapper.load_state_dict(start,strict=True)
    require(seal(wrapper)==original,"revert")
    result=dict(revision=rev,inside_encoder_trainable=inscope,trainable=sum(v.numel() for v
                in wrapper.parameters()),counts=dict(calls),loaded=frozen[key]['encoder_updated'],
                baseline=original,equal_suffix=len(values),changed_by_tower_input=changed,
                vjp_components=components,vjp_max_error=err,evaluation=eval_result,
                restored_in_memory=True,parameters_written_to_model_folder=False,
                elapsed=time.perf_counter()-t0)
    output(report,result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('model','source','cache','fit','report'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    check(a.model,a.source,a.cache,a.fit,a.report)
