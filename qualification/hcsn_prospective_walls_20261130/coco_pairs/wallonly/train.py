"""Fit a registered strict two-layer boundary-only arm on the isolated train/dev NPZ."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F
from net import WallPair,MODES,ROOT
from fit import embed
HERE=Path(__file__).resolve().parent
WORK=HERE/'working'
SEEDS=(17,41,73)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())

def initial_signature(m):
    src=hashlib.sha256()
    for n,p in m.state_dict().items():
        src.update(n.encode());src.update(p.detach().cpu().contiguous().numpy().tobytes())
    return src.hexdigest()

def dump(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n');tmp.replace(path)


def train(mode,seed):
    start=time.perf_counter()
    ds=ROOT/'working/train_dev.npz';frozen=read(ROOT/'working/train_dev_binding.json')
    assert sha(ds)==frozen['train_dev_sha256']=='ac9d7ec456849d1820e398a14c1485e9c4b96b26c36a8272d6924b98f6cf7d20'
    data=np.load(ds);owners=data['owners']
    assert len(data['images'])==2304 and owners.min()==0 and owners.max()==2303
    img=torch.from_numpy(data['images']);cap=torch.from_numpy(data['captions'].astype(np.int64));rng=np.random.default_rng(seed)
    pool=[np.flatnonzero(owners==i) for i in range(2048)]
    torch.manual_seed(seed);m=WallPair(mode,2048,read(ROOT/'quotes.json'));initial=initial_signature(m)
    opt=torch.optim.AdamW(m.parameters(),lr=.002,weight_decay=.001)
    dest=WORK/f'{mode}-{seed}';dest.mkdir(exist_ok=True,parents=True)
    history=[];losses=[];alltime=0.;best=-1.;selected=None;gradlog={};sched=hashlib.sha256()
    resume=dest/'resume.pt'
    first=1;previous_segment_s=0.;recoveries=0
    if resume.exists():
        state=torch.load(resume,weights_only=False,map_location='cpu')
        assert state['mode']==mode and state['seed']==seed and state['code']==sha(HERE/'train.py')
        m.load_state_dict(state['model']);opt.load_state_dict(state['optimizer']);rng.bit_generator.state=state['rng']
        initial=state['initial'];history=state['history'];losses=state['losses'];gradlog=state['gradient']
        alltime=state['optimizer_s'];best=state['best'];selected=state['selected']
        previous_segment_s=state['elapsed_s'];recoveries=state['recoveries']+1
        # Reconstruct the digest of the already-consumed deterministic draw schedule.
        prefix=np.random.default_rng(seed)
        for _ in range(state['step']):
            ids=prefix.choice(2048,size=32,replace=False);choice=[prefix.choice(pool[i]) for i in ids]
            sched.update(np.stack((ids,choice)).astype(np.int64).tobytes())
        first=state['step']+1
    for j in range(first,257):
        ids=rng.choice(2048,size=32,replace=False);choice=np.asarray([rng.choice(pool[i]) for i in ids],dtype=np.int64)
        sched.update(np.stack((ids,choice)).astype(np.int64).tobytes())
        m.train();begin=time.perf_counter()
        a=m.img(img[ids]);b=m.txt(cap[choice]);scores=a@b.T/.10;labels=torch.arange(len(ids))
        loss=(F.cross_entropy(scores,labels)+F.cross_entropy(scores.T,labels))/2
        if not torch.isfinite(loss):raise FloatingPointError(j)
        opt.zero_grad();loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),float('inf'),error_if_nonfinite=True)
        if j in (1,256):
            gradlog[j]=dict(count=sum(p.numel() for p in m.parameters() if p.grad is not None),
                            physics={n:None if v.grad is None else v.grad.norm().item() for n,v in m.named_parameters() if 'gain_' in n})
        opt.step();alltime+=time.perf_counter()-begin;losses.append(float(loss.detach()))
        if j in (64,128,256):
            dev=embed(m,img,cap,owners,2048,2304)
            rr={k:np.asarray(v).tolist() for k,v in dev.items() if k!='per_image'}
            key=float(rr['mean'][1]);tmp=dest/'candidate.pt.tmp';torch.save(m.state_dict(),tmp)
            weight_sha=sha(tmp)
            history.append(dict(step=j,mean_train_loss=float(np.mean(losses)),optimizer_s=alltime,dev=rr,sha=weight_sha));losses=[]
            if key>best:
                best=key;selected=j;tmp.replace(dest/'selected.pt')
            else:tmp.unlink()
            print(mode,seed,j,'dev R5',key,'train_s',round(alltime,2),flush=True)
        if j%16==0:dump(dest/'progress.json',dict(step=j,optimizer_s=alltime))
        if j%32==0 and j!=256:
            temp=dest/'resume.pt.tmp'
            torch.save(dict(mode=mode,seed=seed,code=sha(HERE/'train.py'),step=j,model=m.state_dict(),optimizer=opt.state_dict(),
                            rng=rng.bit_generator.state,initial=initial,history=history,losses=losses,gradient=gradlog,
                            optimizer_s=alltime,best=best,selected=selected,elapsed_s=previous_segment_s+time.perf_counter()-start,
                            recoveries=recoveries),temp)
            temp.replace(resume)
    elapsed=time.perf_counter()-start
    tick=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])
    result=dict(arm=mode,seed=seed,steps=256,batch=32,initial_sha=initial,training_schedule_sha=sched.hexdigest(),
                input_sha=sha(ds),code={n:sha(HERE/n) for n in ('PROTOCOL.md','net.py','train.py')},
                base_code={n:sha(ROOT/n) for n in ('model.py','fit.py','quotes.json')},torch=str(torch.__version__),
                device='cpu',threads=torch.get_num_threads(),parameters=sum(p.numel() for p in m.parameters()),
                trainable_parameters=sum(p.numel() for p in m.parameters() if p.requires_grad),
                gradient=gradlog,selected=selected,selected_sha=sha(dest/'selected.pt'),curves=history,
                optimizer_s=alltime,setup_fit_dev_s=elapsed+previous_segment_s,recoveries=recoveries,peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                cold_process_to_seal_seconds=time.clock_gettime(time.CLOCK_BOOTTIME)-tick/os.sysconf('SC_CLK_TCK'))
    dump(dest/'seal.json',result)
    resume.unlink(missing_ok=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('arm',choices=MODES);p.add_argument('seed',type=int,choices=SEEDS);a=p.parse_args()
    torch.set_num_threads(1);train(a.arm,a.seed)
