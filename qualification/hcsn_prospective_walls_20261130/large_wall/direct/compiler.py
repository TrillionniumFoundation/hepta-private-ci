"""Program all four final-wall physical blocks and the readout from next-byte counts."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

for opt in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[opt]='1'
import numpy as np
import torch
from torch.nn import functional as F
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from study import BATCH,C,D,SEED,T,Model

def hash_bytes(b):return hashlib.sha256(b).hexdigest()

def windows(raw):
    buf=np.frombuffer(raw,dtype='uint8')
    return np.lib.stride_tricks.sliding_window_view(buf,T+1)[::T]

def collection(data):
    manifest=json.loads((ROOT.parent/'manifest.json').read_text())['partitions']
    out={}
    for name in ('train','validation','test'):
        buf=(data/(name+'.bytes')).read_bytes()
        if hash_bytes(buf)!=manifest[name]['stream_sha256']:raise ValueError('canonical bytes differ')
        out[name]=windows(buf)
    return out

def counts_at(train,steps):
    snapshots={};h=hashlib.sha256();counts=np.zeros(256*256,dtype=np.int64);rng=np.random.default_rng(SEED);seconds=0.
    for step in range(1,max(steps)+1):
        t=time.perf_counter();ids=rng.integers(0,len(train),size=BATCH);h.update(np.asarray(ids,dtype='<i8').tobytes());blocks=train[ids].astype(np.int32)
        key=(blocks[:,:-1]*256+blocks[:,1:]).ravel()
        np.add.at(counts,key,1);seconds+=time.perf_counter()-t
        if step in steps:snapshots[step]=dict(counts=counts.reshape(256,256).copy(),sha=h.hexdigest(),seconds=seconds)
    return snapshots

def log_table(counts):
    return np.log((counts+.5)/(counts.sum(1,keepdims=True)+128.))

@torch.no_grad()
def program(logp,tables,arm='full'):
    model=Model(arm,tables)
    for par in model.parameters():par.zero_()
    index=torch.arange(256);model.embed.weight[index,index]=1.
    scale=1/math.sqrt((D-1)/(D*D)+model.norm.eps)
    for b in model.blocks:
        b.pre.weight.fill_(1);b.after.weight.fill_(1)
        outputs=index*6+5
        b.send.weight[outputs,index]=2*math.log(3)/scale
        b.send.bias[outputs]=-math.log(3)+2*math.log(3)/D
        tab=b.table.detach().double().flatten();a=float(tab[::2].mean());delta=float(tab[1::2].mean())-a
        lower=a+delta*.25;upper=a+delta*.75
        if abs(upper-lower)<1e-6:raise ValueError('inert financial port')
        b.receive.weight[index,index]=1/(upper-lower);b.receive.bias[:C].fill_(-lower/(upper-lower))
    model.norm.weight.fill_(1)
    model.head.weight[:,:256].copy_(torch.tensor(logp.T/scale,dtype=torch.float32))
    model.head.bias.copy_(torch.tensor(logp.sum(axis=0)/D,dtype=torch.float32))
    return model.eval()

def table_metric(w,logp):
    losses=[]
    for ix in range(0,len(w),16384):
        b=w[ix:ix+16384]
        losses.extend((-logp[b[:,:-1],b[:,1:]]/math.log(2)).mean(1).tolist())
    return dict(bpb=float(np.mean(losses)),targets=len(w)*T)

@torch.no_grad()
def forward_metric(m,rows):
    losses=[];m.eval()
    for i in range(0,len(rows),16):
        x=torch.from_numpy(np.array(rows[i:i+16])).long();pred=m(x[:,:-1])
        ce=F.cross_entropy(pred.flatten(0,1),x[:,1:].reshape(-1),reduction='none').reshape(-1,T)
        losses.extend((ce.mean(1)/math.log(2)).tolist())
    return dict(bpb=float(np.mean(losses)),per_block_bpb=losses)

@torch.no_grad()
def code_error(model,logp):
    byte=torch.arange(256);rows=torch.stack([byte.roll(i) for i in range(T)],1)
    gap=0.;port=0.
    for block in rows.split(16):
        embedded=model.embed(block)+model.pos
        h=embedded
        for b in model.blocks:
            h=b(h);port=max(port,float((h-embedded).abs().max()))
        lp=model.head(model.norm(h)).log_softmax(-1)
        gap=max(gap,float((lp-torch.from_numpy(logp[block.numpy()])).abs().max()))
    return gap,port

def run(data,steps,out):
    torch.set_num_threads(1);origin=time.perf_counter();d=collection(data);setup=time.perf_counter()-origin
    panels={p:rows[torch.linspace(0,len(rows)-1,512).round().long().numpy()] for p,rows in d.items() if p!='train'}
    snapshots=counts_at(d['train'],set(steps));tables=json.loads((ROOT.parent/'tables.json').read_text());rows={}
    for step,v in snapshots.items():
        logp=log_table(v['counts']);t=time.perf_counter();m=program(logp,tables);construction=time.perf_counter()-t
        delta,port=code_error(m,logp)
        assert delta<1e-4 and port<1e-5
        scores={};subsets={};total={}
        for p in panels:
            scores[p]=forward_metric(m,panels[p]);subsets[p]=table_metric(panels[p],logp);total[p]=table_metric(d[p],logp)
            assert abs(scores[p]['bpb']-subsets[p]['bpb'])<6e-5
        off=program(logp,tables,'off');offgap,offport=code_error(off,logp)
        assert offgap<1e-4
        rows[step]=dict(train_draw_sha256=v['sha'],targets=step*BATCH*T,nonzero_transition_counts=int((v['counts']>0).sum()),whole_net_parameters=sum(p.numel() for p in m.parameters()),num_nonzero_slots=sum(int((p!=0).sum()) for p in m.parameters()),
            input_read_seconds=setup,scan_training_seconds=v['seconds'],full_program_seconds=construction,loaded_log_probability_error=delta,all_four_identity_error=port,cut_recompiled_log_probability_error=offgap,
            panel_network=scores,panel_table=subsets,all_windows_table=total)
        print(step,delta,scores['test']['bpb'],total['test']['bpb'],flush=True)
        del m,off
    out.write_text(json.dumps(dict(seed=SEED,steps=rows,source_seconds=setup,entire_analysis_wall_seconds=time.perf_counter()-origin),allow_nan=False)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--steps',nargs='+',type=int,default=[16,64,256,1024]);a=ap.parse_args();run(a.data,a.steps,a.out)
