"""Validate native carried state, BPTT across chunks, and real process restart."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
import numpy as np
import torch
from torch.nn import functional as F
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'racket'))
import transfer
curve = transfer.curve
prev = transfer.original

def prepare(a):
    sys.path.insert(0,str(a.stage))
    if a.dataset=='racket':
        p = a.racket/f'41-{a.arm}.pt'
        flags = json.loads((a.racket/'seal.json').read_text())
        sha = next(q['sha256'] for q in flags if (q['seed'],q['arm'])==(41,a.arm))
        x,y = transfer.data(a,True)
    else:
        flags = json.loads((a.long/'selections.json').read_text())
        entry = next(q for q in flags if (q['seed'],q['arm'])==(41,a.arm))
        step = entry['selected'];sha = entry['weights'][str(step)];p = a.long/f'41-{a.arm}-{step}.pt'
        x,y = prev.get_data(a.data/'BasicMotions_TRAIN.ts',a.data/'BasicMotions_TEST.ts')[2]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    a.seed = 41; net,*_ = curve.init(a);net.load_state_dict(torch.load(p,weights_only=True))
    return net,x,y,sha

def run_chunks(net,x,seams,detach=False):
    first=0;state=None;blocks=[]
    for end in seams:
        z,state=net(x[first:end],state)
        blocks.append(z);first=end
        if detach:state=tuple(type(s)(*(u.detach() for u in s)) for s in state)
    assert first==len(x)
    return torch.cat(blocks),state

def compare_states(states,other):
    return max(float(torch.max(torch.abs(u-v))) for a,b in zip(states,other) for u,v in zip(a,b))

def work(a, flags):
    net,x,y,sha=prepare(a)
    with torch.no_grad():
        if a.mode=='restart':
            from hepta_spiking.network import PopulationState
            info=torch.load(a.inout/'prefix.pt',weights_only=True)
            st=tuple(PopulationState(*v) for v in info['state'])
            z,states=net(x[info['split']:,:8],st)
            torch.save(dict(z=z,state=[list(s) for s in states]),a.inout/'suffix.pt')
            return
        z,states=net(x[:,:8])
        seams=[7,13,len(x)]
        chunk,st=run_chunks(net,x[:,:8],seams)
        z0,state0=net(x[:13,:8])
        torch.save(dict(split=13,state=[list(s) for s in state0]),a.inout/'prefix.pt')
        subprocess.run([sys.executable,__file__,*flags,'--mode','restart','--inout',str(a.inout),
                        '--arm',a.arm,'--dataset',a.dataset],check=True)
        tail=torch.load(a.inout/'suffix.pt',weights_only=True)
        back=torch.cat((z0,tail['z']))
        errors=dict(chunk_logit=float((chunk-z).abs().max()),chunk_state=compare_states(states,st),
                    resumed_logit=float((back-z).abs().max()),resumed_state=compare_states(states,tail['state']))
        assert max(errors.values())==0
        clocks={}
        for n in (1,8,32):
            net(x[:,:n])
            samples=[]
            for repeat in range(3):
                t=time.perf_counter();net(x[:,:n]);samples.append(time.perf_counter()-t)
            med=statistics.median(samples)
            clocks[n]=dict(warm_seconds=samples,median=med,frames_per_second=n*len(x)/med)
    grads=[]
    for method in ('whole','carried','detached'):
        net.zero_grad(set_to_none=True)
        logits=net(x[:,:8])[0] if method=='whole' else run_chunks(net,x[:,:8],seams,detach=method=='detached')[0]
        loss=F.cross_entropy(logits.mean(0),y[:8]);loss.backward()
        grads.append(torch.cat([p.grad.reshape(-1) for p in net.parameters()]).detach().clone())
    err=(grads[1]-grads[0]).abs().max().item()
    rel=(grads[2]-grads[0]).norm().item()/grads[0].norm().item()
    assert err<1e-11 and rel>1e-7
    return dict(dataset=a.dataset,arm=a.arm,seed=41,frames=len(x),weights_sha256=sha,
                errors=errors,bptt_max_abs_gradient_difference=err,
                truncated_bptt_relative_gradient_l2=rel,warm_batch_timings=clocks)

def main():
    p=argparse.ArgumentParser()
    for name in ('stage','data','racket','long','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--inout',type=Path)
    p.add_argument('--arm');p.add_argument('--dataset')
    p.add_argument('--mode',default='run',choices=['run','check','restart'])
    a=p.parse_args()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    flags=sum((['--'+k,str(getattr(a,k))] for k in ('stage','data','racket','long','out')),[])
    if a.mode=='run':
        a.out.mkdir(parents=True,exist_ok=True)
        for d in ('basic','racket'):
            for arm in ('banded','cache'):
                subprocess.run([sys.executable,__file__,*flags,'--mode','check','--dataset',d,'--arm',arm],check=True)
        return
    if a.mode=='restart':work(a,flags);return
    with tempfile.TemporaryDirectory() as t:
        a.inout=Path(t);r=work(a,flags)
    (a.out/f'{a.dataset}-{a.arm}.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':main()
