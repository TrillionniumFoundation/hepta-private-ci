"""Matched end-to-end DVS gesture classifiers. Separate training and held evaluation."""
import argparse
import hashlib
import inspect
import itertools
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import solve
from scipy.special import logsumexp
import torch
from torch import nn
from torch.nn import functional as F

from literal_fv import FinancialChannelFVNetwork
from prepare import sha


PORTS=('credit_loss','american_put','off')
MODELS=PORTS+('lif','attention','ridge')
SEEDS=(71,137,263)
T,D,H,C=12,128,6,11


def record(path, payload):
    path.write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')


class HardThreshold(torch.autograd.Function):
    @staticmethod
    def forward(ctx, delta):
        ctx.save_for_backward(delta)
        return (delta>=0).to(delta.dtype)

    @staticmethod
    def backward(ctx, grad):
        delta,=ctx.saved_tensors
        return grad/(1+delta.abs()).square()


class LIF(nn.Module):
    def __init__(self):
        super().__init__()
        self.drive=nn.ModuleList((nn.Linear(D,H),nn.Linear(H,H)))
        self.recurrent=nn.ModuleList(nn.Linear(H,H,bias=False) for _ in range(2))
        self.head=nn.Linear(H,C)

    def forward(self, frames):
        membrane=[frames.new_zeros(frames.size(1),H) for _ in range(2)]
        previous=[torch.zeros_like(v) for v in membrane]
        logits=[]
        for signal in frames.unbind(0):
            for i in range(2):
                raw=.85*membrane[i]+self.drive[i](signal)+self.recurrent[i](previous[i])
                signal=HardThreshold.apply(raw-1.)
                membrane[i]=raw-signal
                previous[i]=signal
            logits.append(self.head(signal))
        return torch.stack(logits).mean(0)


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.input=nn.Linear(D,H)
        self.position=nn.Parameter(torch.zeros(T,1,H))
        self.blocks=nn.ModuleList(nn.TransformerEncoderLayer(H,1,2*H,dropout=0.,activation='gelu')
                                  for _ in range(2))
        self.head=nn.Linear(H,C)

    def forward(self,frames):
        values=self.input(frames)+self.position
        for block in self.blocks:
            values=block(values)
        return self.head(values).mean(0)


def model_for(name,seed):
    torch.manual_seed(seed)
    if name in PORTS:
        return FinancialChannelFVNetwork(D,H,C,layers=2,risk_channel=name,
                                         atoms=4,dt=.25,dtype=torch.float32)
    if name=='lif':
        return LIF()
    if name=='attention':
        return Attention()
    raise ValueError(name)


def output(model,name,batch):
    value=model(batch.transpose(0,1).contiguous())
    return value[0].mean(0) if name in PORTS else value


def param_identity(model):
    h=hashlib.sha256()
    for key, p in model.named_parameters():
        h.update(key.encode()+b'\0')
        h.update(p.detach().contiguous().numpy().tobytes())
    return h.hexdigest()


def check_dataset(folder,split):
    receipt=json.loads((folder/f'{split}.json').read_text())
    if receipt['split']!=split or receipt['feature_file_sha256']!=sha(folder/f'{split}.npz'):
        raise ValueError(f'{split} features differ from receipt')
    data=np.load(folder/f'{split}.npz',allow_pickle=False)
    if data['X'].shape!=(len(data['y']),T,D) or set(data['y'])!=set(range(C)):
        raise ValueError('Unexpected feature or label shape')
    return data,receipt


def ridge_fit(x,y):
    z=x.reshape(len(x),-1).astype(np.float64)
    target=np.eye(C)[y]
    center=z.mean(0); base=target.mean(0); z-=center
    gram=z@z.T
    gram.flat[::len(gram)+1]+=len(y)*.001
    coef=z.T@solve(gram,target-base,assume_a='pos')
    return coef,base-center@coef


def fit(train_path,dest,seed):
    start=time.perf_counter();dest.mkdir(parents=True,exist_ok=False)
    training,source=check_dataset(train_path,'train')
    raw=training['X']; labels=training['y'].astype(np.int64)
    mu=raw.mean((0,1),dtype=np.float64).astype(np.float32)
    sd=np.maximum(raw.std((0,1),dtype=np.float64).astype(np.float32),1e-6)
    x=torch.from_numpy((raw-mu)/sd);y=torch.from_numpy(labels)
    np.savez(dest/'normalization.npz',mu=mu,sd=sd)
    rng=np.random.default_rng(seed+11000)
    epochs=np.asarray([rng.permutation(len(y)) for _ in range(4)],dtype=np.int64)
    np.save(dest/'training_order.npy',epochs)
    shared=time.perf_counter()-start
    rows={}
    for name in MODELS:
        tick=time.perf_counter()
        if name=='ridge':
            coef,bias=ridge_fit(x.numpy(),labels)
            path=dest/'ridge.npz'
            np.savez_compressed(path,coef=coef,bias=bias)
            row=dict(trainable=int(coef.size+bias.size),objective='one-hot ridge/mean')
        else:
            model=model_for(name,seed)
            initial=param_identity(model);params=sum(p.numel() for p in model.parameters())
            optimizer=torch.optim.Adam(model.parameters(),lr=.008)
            per_epoch=[];updates=0
            for ids in epochs:
                loss_sum=0.
                for pos in range(0,len(ids),24):
                    subset=ids[pos:pos+24]
                    optimizer.zero_grad(set_to_none=True)
                    pred=output(model,name,x[subset])
                    loss=F.cross_entropy(pred,y[subset])
                    if not torch.isfinite(loss):
                        raise ArithmeticError(f'Nonfinite {name} training loss at update {updates}')
                    loss.backward()
                    optimizer.step()
                    loss_sum+=float(loss.detach())*len(subset);updates+=1
                per_epoch.append(loss_sum/len(y))
            path=dest/f'{name}.pt'
            torch.save(model.state_dict(),path)
            row=dict(trainable=params,objective='cross_entropy',initial_trainable_sha256=initial,
                     final_training_cross_entropy_by_epoch=per_epoch,updates=updates)
        rows[name]=dict(**row,fit_and_write_seconds=time.perf_counter()-tick,checkpoint_sha256=sha(path))
        print(seed,name,rows[name]['fit_and_write_seconds'],flush=True)
    if len({rows[k]['initial_trainable_sha256'] for k in PORTS})!=1:
        raise ValueError('Financial arms did not share all initial trainable tensors')
    record(dest/'FIT.json',dict(seed=seed,train_source=source,subjects=np.unique(training['u']).tolist(),
          normalization_sha256=sha(dest/'normalization.npz'),order_sha256=sha(dest/'training_order.npy'),
          exposures=int(epochs.size),shared_load_prepare_seconds=shared,arms=rows,
          total_fit_process_seconds=time.perf_counter()-start,torch=str(torch.__version__),
          sources={Path(p).name:sha(p) for p in [__file__,inspect.getfile(FinancialChannelFVNetwork),
                   Path(__file__).with_name('PROTOCOL.md')]}))


def group_correct(right,groups):
    return {str(k):dict(n=int((groups==k).sum()),hit=int(right[groups==k].sum()),
                        accuracy=float(right[groups==k].mean())) for k in sorted(set(groups))}


def evaluate(test_path,fits,out):
    out.mkdir(parents=True,exist_ok=False)
    seals={s:json.loads((fits/str(s)/'FIT.json').read_text()) for s in SEEDS}
    for seed,m in seals.items():
        for name in MODELS:
            suffix='npz' if name=='ridge' else 'pt'
            if m['arms'][name]['checkpoint_sha256']!=sha(fits/str(seed)/f'{name}.{suffix}'):
                raise ValueError('Checkpoint identity mismatch before held evaluation')
    held,source=check_dataset(test_path,'test')
    y=held['y'];u=held['u']; raw=held['X']; subject_ids=np.unique(u)
    collected={};indiv={}
    for seed in SEEDS:
        modeldir=fits/str(seed);seal=seals[seed]
        if len(subject_ids)!=6 or len(seal['subjects'])!=23 or set(subject_ids)&set(seal['subjects']):
            raise ValueError('Held subject overlap/count mismatch')
        if sha(modeldir/'normalization.npz')!=seal['normalization_sha256']:
            raise ValueError('Normalization changed')
        with np.load(modeldir/'normalization.npz',allow_pickle=False) as n:
            x=torch.from_numpy((raw-n['mu'])/n['sd'])
        indiv[seed]={}
        for name in MODELS:
            t=time.perf_counter()
            if name=='ridge':
                with np.load(modeldir/'ridge.npz',allow_pickle=False) as weights:
                    logits=x.numpy().reshape(len(y),-1).astype(np.float64)@weights['coef']+weights['bias']
            else:
                model=model_for(name,seed)
                model.load_state_dict(torch.load(modeldir/f'{name}.pt',map_location='cpu',weights_only=True))
                model.eval()
                with torch.inference_mode():
                    logits=torch.cat([output(model,name,b) for b in x.split(24)]).double().numpy()
            right=logits.argmax(1)==y
            if logits.shape!=(len(y),C) or not np.isfinite(logits).all():
                raise ArithmeticError('Invalid held logits')
            subject=group_correct(right,u)
            indiv[seed][name]=dict(accuracy=float(right.mean()),nll=float(np.mean(logsumexp(logits,axis=1)-logits[np.arange(len(y)),y])),
                    subject_balanced_accuracy=float(np.mean([v['accuracy'] for v in subject.values()])),
                    by_subject=subject,by_class=group_correct(right,y),restore_and_infer_seconds=time.perf_counter()-t)
            collected[f's{seed}_{name}']=logits
    np.savez_compressed(out/'held_logits.npz',y=y,subjects=u,ids=held['keys'],lighting=held['lighting'],**collected)
    pairs={}
    for name in ('credit_loss','off','lif','attention','ridge'):
        diff=np.mean([[indiv[s]['american_put']['by_subject'][str(a)]['accuracy']-
                       indiv[s][name]['by_subject'][str(a)]['accuracy'] for a in subject_ids] for s in SEEDS],axis=0)
        perm=np.asarray(list(itertools.product((-1,1),repeat=6)))
        p=float(np.mean(abs(perm@diff/6)>=abs(diff.mean())-1e-12))
        pairs[name]=dict(put_minus_comparator_by_subject=diff.tolist(),mean=float(diff.mean()),p=p)
    order=sorted(pairs,key=lambda nm:pairs[nm]['p']);largest=0.
    for i,name in enumerate(order):
        largest=max(largest,min(1.,(len(order)-i)*pairs[name]['p']));pairs[name]['holm_p']=largest
    report=dict(test_source=source,seeds=SEEDS,subjects=subject_ids.tolist(),per_seed=indiv,pairwise=pairs,
                scores_sha256=sha(out/'held_logits.npz'),mean={n:{k:float(np.mean([indiv[s][n][k] for s in SEEDS]))
                   for k in ('accuracy','nll','subject_balanced_accuracy')} for n in MODELS})
    record(out/'RESULTS.json',report);print(json.dumps(report['mean']),flush=True)


def main():
    ap=argparse.ArgumentParser()
    subs=ap.add_subparsers(dest='stage',required=True)
    f=subs.add_parser('fit');f.add_argument('--train',type=Path,required=True)
    f.add_argument('--seed',type=int,choices=SEEDS,required=True);f.add_argument('--out',type=Path,required=True)
    e=subs.add_parser('evaluate');e.add_argument('--test',type=Path,required=True)
    e.add_argument('--fits',type=Path,required=True);e.add_argument('--out',type=Path,required=True)
    a=ap.parse_args();torch.set_num_threads(1)
    if a.stage=='fit': fit(a.train,a.out,a.seed)
    else:evaluate(a.test,a.fits,a.out)

if __name__=='__main__':
    main()
