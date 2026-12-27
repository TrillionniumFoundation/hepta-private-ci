"""Evaluate frozen priors on a parameterized response channel, without fitting to labels."""
import json
import time
from pathlib import Path
import torch
import torch.nn.functional as F
from clarify_fit import (Problem,Prior,require,AutoConfig,Suffix,estimate,digest,seal,configure,write)
from noise_control import Noisy


@torch.no_grad()
def run(model,features,events,media,clarify,prior,recursive,new,output):
    configure()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    train=Problem(features,events,media)
    mean=train.mean
    prob=Problem(features,events,media,mean)
    f=json.loads(prior.read_bytes())
    q=json.loads(new.read_bytes())
    require(f['scale']==dict(image=5,mixture=10),'frozen controls')
    sim=torch.einsum('nmd,nkmd->nmk',F.normalize(prob.b.x-mean,dim=-1),prob.keys).double()
    laws=dict(image_nll=(sim[:,1]*5).softmax(-1),mixture_nll=(sim.mean(1)*10).softmax(-1))
    for k,t,path in [('phase_update-proper',f,clarify),('phase-falling',q,recursive)]:
        info=t['fit'][k]
        dest=path/(k+'.pt')
        update=k.startswith('phase_update')
        require(digest(dest)==info['checkpoint' if update else 'file'],'checkpoint')
        got=torch.load(dest,weights_only=True,map_location='cpu')
        net=Prior('phase')
        net.load_state_dict(got[0] if update else got,strict=True)
        require(seal(net)==info['model' if update else 'weights'],'weight')
        tail=Suffix(cfg,got[1]) if update else None
        require(not update or seal(tail)==info['suffix'],'suffix')
        laws[k]=estimate(prob,net,tail,update,False)
    begin=time.perf_counter()
    channel=Noisy(prob.world)
    record={}
    for k,p in laws.items():
        record[k]=channel.stats(p.numpy(),prob.target.numpy(),prob.group,prob.subset)
        print(k,record[k]['max_gap'],flush=True)
    write(output,dict(prior=digest(prior),recursive=digest(new),results=record,
          seconds=time.perf_counter()-begin))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
