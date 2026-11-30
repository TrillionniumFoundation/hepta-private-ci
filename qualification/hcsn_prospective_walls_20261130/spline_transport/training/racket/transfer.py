"""One recording-held transfer of the existing two-layer HCSN to RacketSports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import torch
from torch.nn import functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'controls'))
import controls
curve = controls.curve
original = controls.old
SEEDS = (41, 83, 127)
NEURAL = ('banded', 'cache', 'lif', 'small', 'wide')
BUDGET = (24, 96, 192, 384)
PENALTIES = (.1, 1., 10., 100.)
LABELS = ('badminton_smash', 'badminton_clear', 'squash_forehandboast', 'squash_backhandboast')
FILE_SHA = {'TRAIN': 'f5374faaaf6a1aad9ca2ec26d0e39ba61f26b8a6d6bf1766a691027c1ca6f023',
            'TEST': 'c8179bbde0e45f41218ce4a46258524ae7abca7d0e7e45f4424a23d1b1d98d8d'}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load_raw(directory, split):
    p = directory / ('RacketSports_' + split + '.ts')
    assert digest(p) == FILE_SHA[split]
    rows = p.read_text().lower().split('@data')[-1].strip().splitlines()
    channels, labels = [], []
    for row in rows:
        parts = row.split(':')
        assert len(parts) == 7
        channels.append([np.fromstring(series, sep=',') for series in parts[:6]])
        labels.append(LABELS.index(parts[6].strip()))
    x, y = np.array(channels).transpose(0, 2, 1), np.asarray(labels)
    assert x.shape == ({'TRAIN': 151, 'TEST': 152}[split], 30, 6) and np.isfinite(x).all()
    return x, y

def data(args, score):
    x, y = load_raw(args.data, 'TRAIN')
    valid = np.sort(np.concatenate([np.flatnonzero(y == k)[:int((y == k).sum())//5] for k in range(4)]))
    train = np.setdiff1d(np.arange(len(y)), valid)
    mean, sd = x[train].mean((0, 1)), x[train].std((0, 1))
    assert np.all(sd > 0)
    def pack(v, labels):
        return torch.from_numpy((v-mean)/sd).transpose(0, 1), torch.from_numpy(labels)
    if score:
        return pack(*load_raw(args.data, 'TEST'))
    audit = dict(train_indices=train.tolist(), dev_indices=valid.tolist(), axis_mean=mean.tolist(),
                 axis_sd=sd.tolist(), fit_counts=np.bincount(y[train]).tolist(), dev_counts=np.bincount(y[valid]).tolist())
    return pack(x[train], y[train]), pack(x[valid], y[valid]), audit

def batches(seed, n):
    rng = np.random.default_rng(34000+seed)
    epochs = [rng.permutation(n) for _ in range((384*8+n-1)//n)]
    return np.concatenate(epochs)[:384*8].reshape(384, 8)

def make(args):
    if args.arm in ('banded','cache','random'):
        return curve.init(args)[0]
    net = controls.model(args.arm, args.seed)
    if args.arm in ('small','wide'):
        net.position = net.position[:30].clone()
    return net

def logits(net, x, arm):
    return net(x)[0].mean(0) if arm in ('banded','cache','random') else net(x)

def report(z, y):
    z = torch.as_tensor(z)
    pred = z.argmax(1)
    conf = torch.bincount(4*y+pred, minlength=16).reshape(4,4)
    recall = conf.diagonal()/conf.sum(1).double()
    acc = float((pred == y).double().mean())
    return dict(n=len(y), correct=int((pred == y).sum()), accuracy=acc, nll=F.cross_entropy(z,y).item(),
                macro_recall=recall.mean().item(), per_class_recall=recall.tolist(), confusion=conf.tolist(),
                gate=bool(acc >= .75 and recall.min() >= .5), logits=z.tolist(), labels=y.tolist())

def stat_features(x):
    unmodified = controls.features(x)
    z = x.transpose(0,1).numpy()
    power = abs(np.fft.rfft(z-z.mean(1,keepdims=True),axis=1))**2/z.shape[1]**2
    bands = [power[:,lo:hi+1].sum(1) for lo,hi in ((1,1),(2,2),(3,6),(7,15))]
    return np.concatenate((unmodified[:,:66], *bands), axis=1)

def physical_features(net, x):
    history = []
    hook = net.head.register_forward_pre_hook(lambda module, args: history.append(args[0]))
    try:
        with torch.no_grad():
            net(x)
    finally:
        hook.remove()
    assert len(history) == x.shape[0]
    return torch.stack(history).mean(0).numpy()

def ridge(args, train, dev, path):
    net = None
    if args.arm == 'random':
        net = make(args)
        net.requires_grad_(False)
    combine = stat_features if net is None else lambda x: physical_features(net,x)
    f, d = combine(train[0]), combine(dev[0])
    mu, sd = f.mean(0), np.maximum(f.std(0),1e-10)
    x = (f-mu)/sd
    y = np.eye(4)[train[1]]
    avg = y.mean(0)
    candidates, weights = {}, {}
    for lam in PENALTIES:
        w = np.linalg.solve(x.T@x+lam*np.eye(x.shape[1]), x.T@(y-avg))
        score = 4*((d-mu)/sd@w+avg)
        candidates[lam] = report(score, dev[1]);weights[lam] = w
    best = min(candidates, key=lambda p: (candidates[p]['nll'],p))
    w = weights[best]
    if net is None:
        np.savez(path, mu=mu, sd=sd, w=w, avg=avg)
    else:
        trunk = {k:v.clone() for k,v in net.state_dict().items() if not k.startswith('head.')}
        a = 4*w.T/sd
        net.head.weight.copy_(torch.from_numpy(a))
        net.head.bias.copy_(torch.from_numpy(4*avg-a@mu))
        assert all(torch.equal(net.state_dict()[k],v) for k,v in trunk.items())
        with torch.no_grad():
            real = logits(net, dev[0], args.arm)
        assert np.max(np.abs(real.numpy()-candidates[best]['logits'])) < 1e-8
        torch.save(net.state_dict(),path)
    return dict(selected=best, checks=candidates, dimensions=x.shape[1], hidden_gradient_steps=0)

def fit(args, path):
    train, dev, audit = data(args, False)
    if args.arm not in NEURAL:
        res = ridge(args, train, dev, path)
    else:
        net = make(args)
        opt = torch.optim.Adam(net.parameters(),lr=.01)
        seq = batches(args.seed, len(train[1]))
        t0 = time.perf_counter()
        checks, elapsed, best = {}, 0., None
        for step, ix in enumerate(seq, 1):
            t = time.perf_counter(); opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(logits(net, train[0][:,ix], args.arm), train[1][ix])
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
            if not torch.isfinite(norm): raise ArithmeticError('nonfinite graph gradient')
            opt.step(); elapsed += time.perf_counter()-t
            if step in BUDGET:
                with torch.no_grad(): devstats = report(logits(net, dev[0], args.arm), dev[1])
                checks[step] = dict(dev=devstats, optim_seconds=elapsed)
                if best is None or devstats['nll'] < checks[best]['dev']['nll']:
                    best = step
                    torch.save(net.state_dict(),path)
        res = dict(selected=best, checks=checks, params=sum(p.numel() for p in net.parameters()),
                   optimized_seconds=elapsed, search_seconds=time.perf_counter()-t0,
                   batch_digest=hashlib.sha256(seq.astype('<i8').tobytes()).hexdigest(),
                   label_exposures=np.bincount(train[1][seq.flatten()]).tolist())
    return dict(**res, audit=audit, sha256=digest(path))

def score(args, path):
    x,y = data(args, True)
    seal = json.loads((args.out/'seal.json').read_text())
    row = next(q for q in seal if (q['seed'],q['arm']) == (args.seed,args.arm))
    assert digest(path) == row['sha256']
    if args.arm == 'ridge':
        z = np.load(path)
        return report(4*((stat_features(x)-z['mu'])/z['sd']@z['w']+z['avg']), y)
    net = make(args);net.load_state_dict(torch.load(path,weights_only=True))
    with torch.no_grad():return report(logits(net,x,args.arm),y)

def main():
    p = argparse.ArgumentParser()
    for name in ('stage','data','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--arm',default='ridge');p.add_argument('--seed',type=int,default=0)
    p.add_argument('--mode',choices=('run','fit','score'),default='run')
    args = p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    if args.mode == 'run':
        seq = [(0,'ridge')] + [(s,arm) for i,s in enumerate(SEEDS)
                              for arm in np.roll(np.array(NEURAL+('random',)),2*i)]
        flags = sum((['--'+k,str(getattr(args,k))] for k in ('data','stage','out')),[])
        seal = []
        for mode in ('fit','score'):
            clocks = []
            for s,arm in seq:
                t = time.perf_counter()
                subprocess.run([sys.executable,__file__,*flags,'--mode',mode,'--arm',arm,'--seed',str(s)],check=True)
                elapsed = time.perf_counter()-t
                entry = dict(seed=s,arm=arm,process_seconds=elapsed)
                if mode == 'fit':
                    r = json.loads((args.out/f'{s}-{arm}-fit.json').read_text())
                    seal.append(dict(**entry,selected=r['selected'],sha256=r['sha256'],batch_digest=r.get('batch_digest')))
                clocks.append(entry);print(mode,s,arm,round(elapsed,3),flush=True)
            if mode == 'fit':
                assert len(seal) == 19
                for s in SEEDS:assert len({r['batch_digest'] for r in seal if r['seed']==s and r['arm'] in NEURAL})==1
                (args.out/'seal.json').write_text(json.dumps(seal,indent=2)+'\n')
            else:(args.out/'score-clocks.json').write_text(json.dumps(clocks,indent=2)+'\n')
        return
    for filename,sha in original.PINS.items():assert original.blob((args.stage/filename).read_bytes())==sha
    sys.path.insert(0,str(args.stage))
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    path = args.out / (f'{args.seed}-{args.arm}'+('.npz' if args.arm=='ridge' else '.pt'))
    result = fit(args,path) if args.mode=='fit' else score(args,path)
    (args.out/f'{args.seed}-{args.arm}-{args.mode}.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
