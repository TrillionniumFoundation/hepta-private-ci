"""Train the genuine finite-volume recurrent graph through checkpointed time chunks."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
import numpy as np
import torch
from torch.nn import functional as F
from torch.utils.checkpoint import checkpoint
import stream

def rss():
    # Linux reports KiB.
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*1024

def store_key(t):
    st=t.untyped_storage()
    return (t.device.type,st.data_ptr()),st.nbytes()

class SavedStorage:
    def __init__(self,external):
        self.external={store_key(x)[0] for x in external}
        self.saved={}; self.count=0; self.logical=0
    def pack(self,x):
        ident,n=store_key(x)
        self.saved[ident]=n
        self.count+=1
        self.logical+=x.numel()*x.element_size()
        return x
    def unpack(self,x):return x
    def counts(self):
        return dict(tensor_references=self.count,logical_bytes=self.logical,
                    distinct_storage_bytes=sum(self.saved.values()),
                    internal_storage_bytes=sum(n for k,n in self.saved.items() if k not in self.external))

def states(flat):
    from hepta_spiking.network import PopulationState
    return tuple(PopulationState(*flat[i:i+5]) for i in range(0,len(flat),5))

def graph(net,x,chunk):
    if chunk==0:
        return net(x)[0]
    def run(frames,*state):
        out,end=net(frames,states(state))
        return (out,*(v for s in end for v in s))
    flat=tuple(v for cell in net.cells for v in cell.initial_state(x.shape[1]))
    scores=[]
    for offset in range(0,len(x),chunk):
        out,*flat=checkpoint(run,x[offset:offset+chunk],*flat,use_reentrant=False,preserve_rng_state=False)
        scores.append(out)
    return torch.cat(scores)

def child(a):
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    net,_,_,digest=stream.prepare(a)
    if a.dataset=='racket':(x,y),_,_=stream.transfer.data(a,False)
    else:(x,y),_=stream.curve.train_only(a.data/'BasicMotions_TRAIN.ts')
    x=x[:,:8].contiguous();y=y[:8].contiguous()
    opt=torch.optim.Adam(net.parameters(),lr=.01)
    before=rss()
    if a.measure:
        meter=SavedStorage([x,y,*net.parameters(),*net.buffers()])
        with torch.autograd.graph.saved_tensors_hooks(meter.pack,meter.unpack):
            out=graph(net,x,a.chunk)
            loss=F.cross_entropy(out.mean(0),y)
        counters=meter.counts()
    else:
        t=time.perf_counter()
        out=graph(net,x,a.chunk)
        loss=F.cross_entropy(out.mean(0),y)
        counters={}
    loss.backward()
    # Clock a complete step including the same norm constraint as the training study.
    norm=torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
    # Keep unscaled norm and clipped gradients, sufficient to reconstruct pre-clipping vector.
    grads=torch.cat([w.grad.reshape(-1) for w in net.parameters()]).detach().numpy()
    opt.step()
    sec=None if a.measure else time.perf_counter()-t
    after=rss()
    pars=torch.cat([w.detach().reshape(-1) for w in net.parameters()]).numpy()
    name=f'{a.dataset}-{a.arm}-{a.chunk}-{a.rep}'+('-memory' if a.measure else '')
    np.savez(a.out/(name+'.npz'),logits=out.detach().numpy(),gradient=grads,weights=pars,
             grad_norm=float(norm),loss=float(loss.detach()))
    rec=dict(dataset=a.dataset,arm=a.arm,chunk=a.chunk,rep=a.rep,selected_sha256=digest,
             rss_before=before,rss_peak=after,rss_peak_increase=max(after-before,0),step_seconds=sec,**counters)
    (a.out/(name+'.json')).write_text(json.dumps(rec,indent=2)+'\n')

def main():
    p=argparse.ArgumentParser()
    for k in ('stage','data','racket','long','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--dataset');p.add_argument('--arm');p.add_argument('--chunk',type=int)
    p.add_argument('--rep',type=int);p.add_argument('--measure',action='store_true')
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    if a.dataset:
        child(a);return
    flags=sum((['--'+k,str(getattr(a,k))] for k in ('stage','data','racket','long','out')),[])
    order=[(ds,arm,ch,rep) for rep in range(4) for ds in ('basic','racket') for arm in ('banded','cache') for ch in (0,5,10)]
    rng=np.random.default_rng(29_971);rng.shuffle(order)
    records=[]
    for ds,arm,ch,rep in order:
        argv=[sys.executable,__file__,*flags,'--dataset',ds,'--arm',arm,'--chunk',str(ch),'--rep',str(rep)]
        if rep==3:argv+=['--measure']
        tag=f'{ds}-{arm}-{ch}-{rep}'+('-memory' if rep==3 else '')
        t=time.perf_counter();subprocess.run(argv,check=True);elapsed=time.perf_counter()-t
        r=json.loads((a.out/(tag+'.json')).read_text());r['cold_seconds']=elapsed
        records.append(r);print(tag,round(elapsed,3),flush=True)
    for r in records:
        ds,arm,ch,rep=[r[k] for k in ('dataset','arm','chunk','rep')]
        suffix=f'{rep}'+('-memory' if rep==3 else '')+'.npz'
        base=np.load(a.out/f'{ds}-{arm}-0-{suffix}')
        cur=np.load(a.out/f'{ds}-{arm}-{ch}-{suffix}')
        err={k:float(np.max(abs(cur[k]-base[k]))) for k in base.files}
        assert max(err.values())<1e-10
        r['errors_vs_whole']=err
    (a.out/'checkpoint.json').write_text(json.dumps(records,indent=2)+'\n')

if __name__=='__main__':main()
