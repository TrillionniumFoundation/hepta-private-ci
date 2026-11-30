"""Prospectively specified eight-frame direct-write and full BP comparison.

Run "fit" for the five predefined arms per seed before using "score".
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
PROCESS_START = time.perf_counter()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
sys.path.insert(0,str(Path(__file__).absolute().parent/'native_runner'))
from native_study import capture_train, directions, offline_batch, physical, projection_write, ridge, study
from linear_native import sign_fixed
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F


class EncoderAndHead(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder=physical('american_put')
        self.head=nn.Linear(192,10,dtype=torch.float64)
        self.register_buffer('center',torch.zeros(192,dtype=torch.float64))
        self.register_buffer('scale',torch.ones(192,dtype=torch.float64))

    def forward(self,x):
        features=offline_batch(self.encoder,x,torch.device('cpu')).flatten(1)
        return self.head((features.double()-self.center)/self.scale)


def metrics(logits,y):
    return {'correct':int((logits.argmax(1)==y).sum()),'rows':len(y),
            'accuracy':float((logits.argmax(1)==y).double().mean()),
            'nll':float(F.cross_entropy(logits,y))}


def evaluate(net,x,y):
    with torch.no_grad():
        logits=torch.cat([net(b) for b in x.split(128)])
        return logits,metrics(logits,y)


def split(seed,x,y):
    ids=np.random.default_rng(seed+10000).integers(0,len(x),(48,24),dtype=np.int64)
    rest=np.setdiff1d(np.arange(len(x)),np.unique(ids))
    gen=np.random.default_rng(seed+90000)
    dev=np.concatenate([gen.choice(rest[y[rest].numpy()==i],40,replace=False) for i in range(10)])
    assert not np.intersect1d(ids,dev).size and len(np.unique(dev))==400
    return ids,dev


def setup(family,seed,x,y,ids):
    train=x[ids.reshape(-1)].numpy()
    label=y[ids.reshape(-1)].numpy()
    with torch.no_grad():
        if family=='bp':
            basis=sign_fixed(np.linalg.qr(np.random.default_rng(seed).standard_normal((13,6)),mode='reduced')[0])
        else:
            basis=directions(train,ridge(train,label),seed)[0]['supervised']
        net=EncoderAndHead()
        net.encoder=physical('american_put',projection_write(train,basis))
        unique,inverse=np.unique(ids.reshape(-1),return_inverse=True)
        feat=capture_train(net.encoder,x[unique],torch.device('cpu'),128)[inverse].reshape(len(label),-1).astype(np.float64)
        net.center.copy_(torch.from_numpy(feat.mean(axis=0)))
        net.scale.copy_(torch.from_numpy(np.maximum(feat.std(axis=0),1e-6)))
        if family=='bp':
            net.head.weight.zero_(); net.head.bias.zero_()
        else:
            h=ridge(feat,label)
            net.head.weight.copy_(torch.from_numpy(h['weight'][:-1].T))
            net.head.bias.copy_(torch.from_numpy(h['weight'][-1]))
    return net.requires_grad_(True)


def fit(args):
    torch.manual_seed(args.seed)
    x,y,_,_,data=study.read_inputs(args.data)
    ids,dev=split(args.seed,x,y)
    out=args.out/str(args.seed)/f'{args.family}_{args.rate}'
    out.mkdir(parents=True,exist_ok=False)
    net=setup(args.family,args.seed,x,y,ids)
    initial={n:p.detach().clone() for n,p in net.named_parameters()}
    lifetime=[]
    end=0 if args.family=='direct' else 192
    opt=None if end==0 else torch.optim.Adam(net.parameters(),lr=args.rate)
    for step in range(end+1):
        if step in (0,12,48,96,192):
            _,m=evaluate(net,x[dev],y[dev])
            path=out/f'{step}.pt'
            state=net.state_dict()
            torch.save(state,path)
            m.update(step=step,file=path.name,elapsed_from_entry=time.perf_counter()-PROCESS_START,
                     sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            lifetime.append(m)
        if step<end:
            b=ids[step%len(ids)]
            opt.zero_grad(set_to_none=True)
            F.cross_entropy(net(x[b]),y[b]).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1,error_if_nonfinite=True)
            opt.step()
    shifts={n:float(torch.max(torch.abs(p.detach()-initial[n]))) for n,p in net.named_parameters()}
    report={'seed':args.seed,'family':args.family,'lr':args.rate,'checkpoints':lifetime,'max_parameter_changes':shifts,
            'seconds_from_entry_to_fit_end':time.perf_counter()-PROCESS_START,'corpus_seconds':data['corpus_seconds']}
    (out/'fit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(args.seed,args.family,args.rate,lifetime[-1]['accuracy'],lifetime[-1]['nll'],flush=True)


def choose(rows):
    acc=max(r['accuracy'] for r in rows)
    return min((r for r in rows if r['accuracy']>=acc-.01-1e-12),
               key=lambda r:(r['nll'],r['elapsed_from_entry']))


def score(args):
    full={}
    for seed in (71,137,263):
        assert len(list((args.out/str(seed)).glob('*/fit.json')))==5
    _,_,x,y,_=study.read_inputs(args.data)
    for seed in (71,137,263):
        groups={}
        for path in sorted((args.out/str(seed)).glob('*/fit.json')):
            meta=json.loads(path.read_text())
            blocks=[]
            for c in meta['checkpoints']:
                blocks.append({**c,'family':meta['family'],'rate':meta['lr'],'path':str(path.parent/c['file'])})
            groups.setdefault(meta['family'],[]).extend(blocks)
        selections={}
        for family,rows in groups.items():
            selections[family+'_selected']=choose(rows)
            if family!='direct':
                selections[family+'_step48']=choose([r for r in rows if r['step']==48])
            for rate in sorted({r['rate'] for r in rows}):
                crossed=[r for r in rows if r['rate']==rate and r['accuracy']>=.9 and r['nll']<=1.75]
                selections[family+f'_first_{rate}']=min(crossed,key=lambda r:r['step']) if crossed else None
        (args.out/str(seed)/'selection.json').write_text(json.dumps(selections,indent=2)+'\n')
        scores={}
        for key,selected in selections.items():
            if selected is None:
                scores[key]=None
                continue
            t=time.perf_counter()
            state=Path(selected['path'])
            assert hashlib.sha256(state.read_bytes()).hexdigest()==selected['sha256']
            net=EncoderAndHead()
            net.load_state_dict(torch.load(state,weights_only=True))
            logits,held=evaluate(net,x,y)
            np.savez_compressed(args.out/str(seed)/(key+'_held.npz'),logits=logits.numpy(),label=y.numpy())
            elapsed=time.perf_counter()-t
            scores[key]={'selected':selected,'held':held,'restore_predict_and_write_seconds':elapsed,
                         'fit_through_candidate_plus_held_seconds':selected['elapsed_from_entry']+elapsed,
                         'held_quality_gate':held['accuracy']>=.9 and held['nll']<=1.75}
        full[seed]=scores
    (args.out/'scores.json').write_text(json.dumps(full,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('op',choices=['fit','score'])
    p.add_argument('--family',choices=['bp','hybrid','direct'])
    p.add_argument('--seed',type=int)
    p.add_argument('--rate',type=float,default=0.0)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--data',type=Path,required=True)
    a=p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    (fit if a.op=='fit' else score)(a)
