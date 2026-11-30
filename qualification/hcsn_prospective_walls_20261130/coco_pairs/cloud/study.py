"""Fixed-seed CUDA replication of all four original fits using train and dev only."""
from collections import Counter
import base64
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import time
import urllib.request

import numpy as np
import torch
import torch.nn.functional as F
from inputs import annotations
from fit import scores,embed
from model import Pair

URL='https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/9317ca4fd78595015f01ff737fc31c10ef4345d0/qualification/hcsn_prospective_walls_20261130/coco_pairs/train_dev_visuals.npz'
SHA='59b204e042055d7d0946f01264ae0ed3df8c79849bc588c1ed22949060908333'

def read_features():
    try:
        with urllib.request.urlopen(URL,timeout=45) as res:raw=res.read()
    except OSError:
        api='https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d4d5319882193c9d5a43daf765dd5f2aac0e115f'
        with urllib.request.urlopen(api,timeout=45) as res:raw=base64.b64decode(json.load(res)['content'])
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('incorrect visual features')
    return np.load(BytesIO(raw))


def prepare_cloud():
    features=read_features();ids=features['image_ids'];assert len(ids)==2304
    raw=annotations();assert hashlib.sha256(raw).hexdigest()=='afe3b30e403dd7f228e2373023abbd60042a6e10ec6874d3652df034d289ebb9'
    captions={int(i):[] for i in ids}
    for row in sorted(json.loads(raw)['annotations'],key=lambda r:r['id']):
        if row['image_id'] in captions:
            captions[row['image_id']].append(re.findall(r"[a-z0-9]+(?:'[a-z]+)?",row['caption'].lower())[:24])
    terms=Counter(w for i in ids[:2048] for cap in captions[int(i)] for w in cap)
    table={w:j+2 for j,(w,_) in enumerate(sorted(terms.items(),key=lambda a:(-a[1],a[0]))[:2048])}
    tensor=[];own=[]
    for j,i in enumerate(ids):
        for cap in captions[int(i)]:
            row=[table.get(w,1) for w in cap] or [1];tensor.append(row+[0]*(24-len(row)));own.append(j)
    imgs=features['images'];caps=np.asarray(tensor,np.int16);own=np.asarray(own,dtype=np.int64)
    hashes={key:hashlib.sha256(val.tobytes()).hexdigest() for key,val in [('images',imgs),('captions',caps),('owners',own)]}
    if hashes!=json.loads(Path('array_hashes.json').read_text()):raise ValueError('reconstructed arrays differ')
    return torch.from_numpy(imgs).cuda(),torch.from_numpy(caps.astype('int64')).cuda(),own,hashes


def cuda_study():
    assert torch.cuda.is_available() and 'T4' in torch.cuda.get_device_name()
    image,caps,owners,hashes=prepare_cloud();pool=[np.flatnonzero(owners==i) for i in range(2048)]
    quotes=json.loads(Path('quotes.json').read_text());rows={}
    for arm in ('price','lif','transformer','price_off'):
        rng=np.random.default_rng(17);torch.manual_seed(17)
        torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();origin=time.perf_counter()
        model=Pair(arm,2048,quotes).cuda();optimizer=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.001)
        points=[];elapsed=0.;losses=[]
        for step in range(1,257):
            ids=rng.choice(2048,size=32,replace=False);which=[rng.choice(pool[i]) for i in ids]
            model.train();torch.cuda.synchronize();start=time.perf_counter()
            a=model.img(image[ids]);b=model.txt(caps[which]);out=a@b.T/.10;y=torch.arange(32,device='cuda')
            loss=.5*(F.cross_entropy(out,y)+F.cross_entropy(out.T,y))
            if not torch.isfinite(loss):raise ValueError('invalid objective')
            optimizer.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),float('inf'),error_if_nonfinite=True);optimizer.step()
            torch.cuda.synchronize();elapsed+=time.perf_counter()-start;losses.append(loss.item())
            if step in (64,128,256):
                score=embed(model,image,caps,owners,2048,2304)
                points.append(dict(step=step,optimizer_seconds=elapsed,mean_loss=np.mean(losses),dev={k:np.asarray(v).tolist() for k,v in score.items() if k!='per_image'}));losses=[]
        states=[t.device.type for d in optimizer.state.values() for k,t in d.items() if k in ('exp_avg','exp_avg_sq')]
        assert states and set(states)=={'cuda'} and all(p.is_cuda for p in model.parameters())
        rows[arm]=dict(seed=17,steps=256,batch=32,points=points,selected=max(points,key=lambda p:p['dev']['mean'][1])['step'],optimizer_seconds=elapsed,model_init_fit_dev_seconds=time.perf_counter()-origin,cuda_adam_moment_tensors=len(states),peak_cuda_bytes=torch.cuda.max_memory_allocated())
    return dict(actual_device=torch.cuda.get_device_name(),capability=torch.cuda.get_device_capability(),torch=str(torch.__version__),cuda=torch.version.cuda,scope='train and development only, no held input',hashes=hashes,rows=rows)
