"""Extend the exact frozen four-class graph; seal all dev selections before held scoring."""
import time
START=time.perf_counter()
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import torch
from torch.nn import functional as F
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import train as previous

def init(args):
    from torch_banded import native
    if args.arm=='cache':
        cache=previous.TransportCache(np.linspace(.015,1.30,12),.1,args.stage/'batched_action.c')
        compile_seconds,table_seconds=cache.compile_time,cache.table_time
    else:
        t=time.perf_counter();native();compile_seconds=time.perf_counter()-t;table_seconds=0.;cache=None
    return previous.make_model(args.seed,cache),compile_seconds,table_seconds

def confusion(metrics):
    idx=np.argmax(metrics['logits'],axis=1);y=metrics['labels']
    a=np.zeros((4,4),dtype=int);np.add.at(a,(y,idx),1)
    return a.tolist()

def train_only(path):
    raw=path.read_bytes()
    assert previous.blob(raw)=='49452c6e6309742dc0609896136aa3e727428533'
    labels=['badminton','running','standing','walking']
    x=[];y=[]
    for row in raw.decode().lower().split('@data')[-1].strip().splitlines():
        fields=row.strip().split(':');x.append([np.fromstring(v,sep=',') for v in fields[:6]])
        y.append(labels.index(fields[-1]))
    X=np.array(x).transpose(0,2,1);y=np.array(y)
    dev=np.sort(np.concatenate([np.where(y==k)[0][:2] for k in range(4)]))
    train=np.setdiff1d(np.arange(len(y)),dev)
    mu=X[train].mean((0,1));sd=X[train].std((0,1))
    def make(i):
        return torch.tensor((X[i]-mu)/sd,dtype=torch.float64).transpose(0,1),torch.tensor(y[i],dtype=torch.int64)
    return make(train),make(dev)

def fit(args,sets):
    t_start=time.perf_counter();model,compile_time,table_time=init(args)
    opt=torch.optim.Adam(model.parameters(),lr=.01)
    rng=np.random.default_rng(34000+args.seed)
    x,y=sets[0]
    selectors={};history=[];optim_seconds=0.;step=0
    base_weights=torch.load(args.initial/f'{args.seed}-{args.arm}.pt',weights_only=True)
    for epoch in range(96):
        for batch in rng.permutation(32).reshape(4,8):
            t=time.perf_counter()
            opt.zero_grad(set_to_none=True)
            logits=model(x[:,batch])[0].mean(0)
            loss=F.cross_entropy(logits,y[batch]);loss.backward()
            if any(p.grad is None or not torch.isfinite(p.grad).all() for p in model.parameters()):raise ArithmeticError('gradient failure')
            norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
            history.append([loss.item(),norm.item()]);optim_seconds+=time.perf_counter()-t;step+=1
            if step in (24,96,192,384):
                if step==24:
                    if any(not torch.equal(v,base_weights[k]) for k,v in model.state_dict().items()):raise ValueError('24-step checkpoint differs')
                path=args.out/f'{args.seed}-{args.arm}-{step}.pt'
                torch.save(model.state_dict(),path)
                dev=previous.evaluate(model,sets[1])
                selectors[step]=dict(dev=dev,confusion=confusion(dev),optim_seconds=optim_seconds,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                print(args.seed,args.arm,'development',step,dev['nll'],dev['correct'],flush=True)
    best=min(selectors,key=lambda step:(selectors[step]['dev']['nll'],step))
    record=dict(seed=args.seed,arm=args.arm,compile_seconds=compile_time,table_seconds=table_time,
                fit_optim_seconds=optim_seconds,through_selection_seconds=time.perf_counter()-START,selected=best,
                verified_24_step_original=True,history=history,budgets=selectors)
    (args.out/f'{args.seed}-{args.arm}-selection.json').write_text(json.dumps(record,indent=2)+'\n')

def score(args,sets):
    selected=json.loads((args.out/'selections.json').read_text())
    entry=next(r for r in selected if r['seed']==args.seed and r['arm']==args.arm)
    model,*_=init(args)
    scores={}
    for step in sorted(set([384,entry['selected']])):
        path=args.out/f'{args.seed}-{args.arm}-{step}.pt'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['weights'][str(step)]
        model.load_state_dict(torch.load(path,weights_only=True))
        met=previous.evaluate(model,sets[2]);cf=confusion(met);cm=np.asarray(cf)
        scores[step]=dict(metrics=met,confusion=cf,coverage_target=bool(cm.trace()>=30 and cm.diagonal().min()>=5))
    (args.out/f'{args.seed}-{args.arm}-held.json').write_text(json.dumps(dict(seed=args.seed,arm=args.arm,selected=entry['selected'],checkpoints=scores),indent=2)+'\n')

def controller(args):
    common=['--stage',str(args.stage),'--train',str(args.train),'--test',str(args.test),'--initial',str(args.initial),'--out',str(args.out)]
    rorder=[(s,arm) for i,s in enumerate((41,83,127)) for arm in (('banded','cache') if i%2==0 else ('cache','banded'))]
    fits=[]
    for seed,arm in rorder:
        t=time.perf_counter()
        subprocess.run([sys.executable,__file__,*common,'--seed',str(seed),'--arm',arm,'--mode','fit'],check=True)
        path=args.out/f'{seed}-{arm}-selection.json'
        j=json.loads(path.read_text())
        fits.append(dict(seed=seed,arm=arm,selected=j['selected'],process_seconds=time.perf_counter()-t,
                         selection_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                         weights={k:v['sha256'] for k,v in j['budgets'].items()}))
    (args.out/'selections.json').write_text(json.dumps(fits,indent=2)+'\n')
    for seed,arm in rorder:
        subprocess.run([sys.executable,__file__,*common,'--seed',str(seed),'--arm',arm,'--mode','score'],check=True)

def main():
    p=argparse.ArgumentParser()
    for key in ('stage','train','test','out','initial'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--mode',choices=['run','fit','score'],default='run');p.add_argument('--seed',type=int)
    p.add_argument('--arm',choices=['banded','cache'])
    args=p.parse_args();args.out.mkdir(exist_ok=True,parents=True)
    if args.mode=='run':controller(args);return
    for k,val in previous.PINS.items():assert previous.blob((args.stage/k).read_bytes())==val
    sys.path.insert(0,str(args.stage));torch.set_num_threads(1);torch.set_num_interop_threads(1)
    sets=train_only(args.train) if args.mode=='fit' else previous.get_data(args.train,args.test)
    with threadpool_limits(1):
        if args.mode=='fit':fit(args,sets)
        else:score(args,sets)
if __name__=='__main__':main()
