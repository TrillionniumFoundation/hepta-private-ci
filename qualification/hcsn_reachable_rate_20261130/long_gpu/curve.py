"""Resumable, matched-clock, full-network comparison on the immutable Flickr8k panel."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch

THIS = Path(__file__).resolve().parent
DRIVER = Path(os.environ.get('HCSN_FLICKR_DRIVER', str(THIS.parent/'driver')))
sys.path.insert(0, str(DRIVER))
import run as base
from panel import START_PATH, file_sha, module_and_panel

SEEDS = (1543, 1559, 1571)
ARMS = ('full', 'noprice', 'lif', 'attention')
BUDGETS = (60, 240, 960, 3840, 6120)
UPDATES = (16, 64, 256)


def schedule(seed, step):
    """The caption assignment cycles through 0..4 once in every five epochs."""
    epoch, batch = divmod(step, 250)
    rng = np.random.default_rng([seed, epoch, 20261129])
    permutation = rng.permutation(6000)
    photo = permutation[batch*24:(batch+1)*24]
    shifts = np.random.default_rng([seed, epoch//5, 20261130]).integers(0, 5, 6000)
    clips = 5*photo + (shifts[photo] + epoch%5)%5
    return [photo, clips, clips]


def fingerprint():
    return {p.name:file_sha(p) for p in (
        Path(__file__), THIS/'PROTOCOL.md', DRIVER/'panel.py',
        DRIVER/'run.py', DRIVER/'readout.py', DRIVER/'strict_bank.json')}


def atomic_save(obj, path):
    pending=path.with_suffix('.pending')
    torch.save(obj,pending)
    os.replace(pending,path)


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())


def one_stage(kernel, root, seed, arm, seconds_target):
    folder=root/f'{seed}-{arm}'
    folder.mkdir(exist_ok=True)
    state_path=folder/'resume.pt'
    torch.manual_seed(seed)
    net=kernel.ScaleNet(arm).cuda()
    if sum(p.numel() for p in net.parameters())!=1000244:
        raise ValueError('trainable parameter count mismatch')
    opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.01)
    if state_path.exists():
        state=torch.load(state_path,weights_only=True,map_location='cuda')
        net.load_state_dict(state.pop('model'))
        opt.load_state_dict(state.pop('optimizer'))
    else:
        start=base.tic()
        track=base.model_hash(net,'trainable')
        features=kernel.collect(net,base.train_pairs(seed),False)
        means,maps=kernel.cca(features)
        with torch.no_grad():
            for j,(mu,w) in enumerate(zip(means,maps,strict=True)):
                net.center[j].copy_(mu);net.head[j].weight.copy_(w.T)
        init_s=base.tic()-start
        del features
        state={'step':0,'active_s':0.,'points':{},'initial_trainable_sha256':track,
               'cca_seconds':init_s,'began':utc(),'last_loss':None}
        state['points']['direct']={'sha256':base.saved(net,folder/'direct.pt'),'step':0,'active_s':0.}
    def save():
        atomic_save({**state,'model':net.state_dict(),'optimizer':opt.state_dict()},state_path)
        base.write(folder/'progress.json',dict(**state,updated=utc(),arm=arm,seed=seed))
    if 'last' not in state:
        state['last']=utc()
        save()
    checkpoint_clock=state['active_s']
    while state['active_s']<seconds_target:
        start=base.tic()
        ids=schedule(seed,state['step'])
        opt.zero_grad(set_to_none=True)
        loss=kernel.cached(net,ids,mb=8)
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        state['active_s']+=base.tic()-start
        state['step']+=1
        if not math.isfinite(loss): raise FloatingPointError('non-finite contrastive objective')
        state['last_loss']=float(loss)
        points=[f'u{n}' for n in UPDATES if state['step']==n]
        if state['active_s']>=seconds_target: points.append(f's{seconds_target}')
        for key in points:
            state['points'][key]=dict(sha256=base.saved(net,folder/f'{key}.pt'),
                                      active_s=state['active_s'],step=state['step'])
        if points or state['active_s']-checkpoint_clock>=120:
            state['last']=utc()
            save()
            checkpoint_clock=state['active_s']
    print(utc(),seed,arm,state['step'],round(state['active_s'],2),flush=True)
    del net,opt
    torch.cuda.empty_cache()


def study(root):
    root.mkdir(parents=True,exist_ok=True)
    binding=fingerprint(); marker=root/'BINDING.json'
    if marker.exists() and json.loads(marker.read_text())!=binding:raise ValueError('source fingerprint changed')
    base.write(marker,binding)
    torch.set_num_threads(1);torch.backends.cuda.matmul.allow_tf32=False
    if not torch.cuda.is_available() or not torch.version.hip or '8060S' not in torch.cuda.get_device_name(0):
        raise ValueError('requires the verified Radeon 8060S')
    if set(os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'))!={'1'}:
        raise ValueError('one CPU BLAS thread required')
    k,p=module_and_panel(START_PATH,DRIVER/'strict_bank.json',True)
    ident=root/'NORMALIZATION.json'
    data_key={n:p[n] for n in ('normalized_training_tensor_sha256','normalization_sha256')}
    if ident.exists() and json.loads(ident.read_text())!=data_key: raise ValueError('training inputs changed')
    base.write(ident,data_key)
    for j,t in enumerate(BUDGETS):
        for i in range(3):
            seed=SEEDS[(i+j)%3]
            for k_arm in range(4):one_stage(k,root,seed,ARMS[(k_arm+i+j)%4],t)
    del k
    torch.cuda.empty_cache()
    seal={}
    for seed in SEEDS:
        for arm in ARMS:
            key=f'{seed}-{arm}'
            record=json.loads((root/key/'progress.json').read_text())
            assert record['active_s']>=BUDGETS[-1]
            assert all(f's{t}' in record['points'] for t in BUDGETS)
            if arm=='noprice':
                full=json.loads((root/f'{seed}-full'/'progress.json').read_text())
                assert full['initial_trainable_sha256']==record['initial_trainable_sha256']
            for pt,meta in record['points'].items():
                assert file_sha(root/key/(pt+'.pt'))==meta['sha256']
            seal[key]=record
    base.write(root/'TRAIN.json',seal)
    k,p2=module_and_panel(START_PATH,DRIVER/'strict_bank.json',False)
    if any(p2[n]!=v for n,v in data_key.items()):raise ValueError('test preprocessing changed')
    held=base.testsets(); rows={}
    for key,meta in seal.items():
        seed=meta['seed'];arm=meta['arm'];folder=root/key
        torch.manual_seed(seed); net=k.ScaleNet(arm).cuda()
        for pt,checkpoint in meta['points'].items():
            fp=folder/f'{pt}.pt';assert file_sha(fp)==checkpoint['sha256']
            net.load_state_dict(torch.load(fp,weights_only=True,map_location='cuda'))
            start=base.tic()
            z=k.collect(net,held,True);v,arr=k.six(z);clock=base.tic()-start
            assert all(a.shape==(1000,4) and np.isfinite(a).all() for a in arr.values())
            np.savez_compressed(folder/f'held-{pt}.npz',**arr)
            mean=np.stack([v['directions'][r] for r in base.ROLES]).mean(0)
            rows[f'{key}/{pt}']=dict(**checkpoint,metrics=mean.tolist(),eval_s=clock,
                                      directions=v['directions'],array_sha256=file_sha(folder/f'held-{pt}.npz'))
        del net,z
        torch.cuda.empty_cache()
        base.write(root/'scores-partial.json',rows)
    boot=np.random.default_rng(2443187).integers(1000,size=(2500,1000),dtype=np.int16)
    pairs={}
    for pt in ['direct',*(f's{b}' for b in BUDGETS),*(f'u{n}' for n in UPDATES)]:
        for arm in ('noprice','lif','attention'):
            diffs=[]
            for seed in SEEDS:
                fs=[root/f'{seed}-{k}'/f'held-{pt}.npz' for k in ('full',arm)]
                if not all(f.exists() for f in fs):continue
                with np.load(fs[0]) as left,np.load(fs[1]) as right:
                    diffs.append(np.stack([left[r]-right[r] for r in base.ROLES]).mean(0))
            if len(diffs)==3:
                by_photo=np.mean(diffs,axis=0)
                ci=np.percentile(by_photo[boot].mean(1),[2.5,97.5],axis=0)
                pairs[f'full-{arm}/{pt}']={'mean':by_photo.mean(0).tolist(),'photo_ci':ci.T.tolist()}
    base.write(root/'VERIFIED.json',dict(metrics=rows,paired=pairs,finished=utc(),
            active_optimizer_seconds=sum(a['active_s'] for a in seal.values()),binding=binding))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/'run.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        study(args.out)
