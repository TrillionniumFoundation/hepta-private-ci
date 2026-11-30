"""Train only on the assigned train partition and select on development retrieval."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import os

MODULE_START=time.perf_counter()

import numpy as np
import torch
import torch.nn.functional as F
from model import Pair
from binding import binding,digest

ROOT=Path(__file__).parent
ARMS=('price','price_off','lif','transformer');SEEDS=(17,41,73);POINTS=(64,128,256)


def collate(dataset,device):
    image=torch.tensor(dataset['images'],dtype=torch.float32,device=device)
    caps=torch.tensor(dataset['captions'],dtype=torch.long,device=device)
    return image,caps,np.array(dataset['owners'])


def scores(a,b,owner):
    sim=a@b.T; n=len(a); ks=(1,5,10)
    if not np.isfinite(sim).all():raise ValueError('nonfinite retrieval similarities')
    boundaries=np.asarray([sim[i,owner==i].max() for i in range(n)])
    # If positive scores tie, give the mean inclusion probability under uniform tie order.
    image_scores=[];text_scores=[];caption_scores=[]
    for k in ks:
        im=[]
        for i,level in enumerate(boundaries):
            greater=np.sum(sim[i]>level);eq=sim[i]==level;c=int(np.sum(eq));p=int(np.sum(eq&(owner==i)));draws=max(0,min(c,k-int(greater)))
            if draws==0:im.append(0.)
            elif c-p<draws:im.append(1.)
            else:im.append(float(1-np.prod([(c-p-j)/(c-j) for j in range(draws)])))
        target=sim[owner,np.arange(len(owner))];g=(sim>target[None,:]).sum(0);t=(sim==target[None,:]).sum(0)
        values=np.clip((k-g)/t,0,1); per_image=np.bincount(owner,weights=values,minlength=n)/np.bincount(owner,minlength=n)
        image_scores.append(im);text_scores.append(per_image);caption_scores.append(values.mean())
    image_scores=np.asarray(image_scores).T;text_scores=np.asarray(text_scores).T
    return dict(image_to_text=image_scores.mean(0).tolist(),text_to_image=text_scores.mean(0).tolist(),text_to_image_caption_weighted=caption_scores,mean=.5*(image_scores.mean(0)+text_scores.mean(0)),per_image=.5*(image_scores+text_scores))


@torch.no_grad()
def embed(model,images,caps,owners,lo,hi):
    model.eval();inds=np.nonzero((owners>=lo)&(owners<hi))[0]
    a=torch.cat([model.img(x) for x in images[lo:hi].split(64)]).cpu().numpy();tokens=caps[torch.from_numpy(inds).to(caps.device)]
    b=torch.cat([model.txt(x) for x in tokens.split(64)]).cpu().numpy();return scores(a,b,owners[inds]-lo)


def jsonify(report):return {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in report.items()}


def train(arm,seed,data_dir,output,device):
    output.mkdir(parents=True,exist_ok=True)
    for _ in range(120):
        if (ROOT/'working/train_dev_binding.json').is_file():break
        time.sleep(1)
    identity=binding()
    if data_dir.resolve()!=(ROOT/'working/train_dev.npz').resolve():raise ValueError('only the physically separated training file is supported')
    data=np.load(data_dir);owners=data['owners'];source=json.loads((ROOT/'source.json').read_text());quotes=json.loads((ROOT/'quotes.json').read_text());vocab=source['vocab']
    # Keep official research-held content out of the training process.
    if len(data['images'])!=2304 or (owners>=2304).any():raise ValueError('training input contains held owners')
    images,caps,owners=collate(data,device)
    pool=[np.flatnonzero(owners==i) for i in range(2048)];rng=np.random.default_rng(seed);torch.manual_seed(seed);model=Pair(arm,vocab,quotes).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=.002,weight_decay=.001);state=dict(arm=arm,seed=seed,binding=identity,parameters=sum(p.numel() for p in model.parameters()),trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),torch=torch.__version__,device=str(device),curves=[],steps=0,batch=32)
    start=time.perf_counter();optimizer_seconds=0.;slabs=[];best=-1.
    for j in range(1,257):
        ids=rng.choice(2048,size=32,replace=False);choice=[rng.choice(pool[i]) for i in ids];model.train();timer=time.perf_counter()
        a=model.img(images[ids]);b=model.txt(caps[choice]);logits=a@b.T/.10;target=torch.arange(len(a),device=device);loss=(F.cross_entropy(logits,target)+F.cross_entropy(logits.T,target))/2
        if not torch.isfinite(loss):raise FloatingPointError('nonfinite training loss')
        opt.zero_grad();loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),float('inf'),error_if_nonfinite=True)
        opt.step()
        if j in (1,256):state.setdefault('parameters_with_gradient_tensor',{})[j]=sum(p.numel() for p in model.parameters() if p.grad is not None)
        if device.type=='cuda':torch.cuda.synchronize()
        optimizer_seconds+=time.perf_counter()-timer;slabs.append(loss.detach().item());state['steps']=j
        if j in POINTS:
            dev=embed(model,images,caps,owners,2048,2304);key=float(dev['mean'][1]);record=dict(step=j,avg_train_loss=float(np.mean(slabs)),optimizer_seconds=optimizer_seconds,dev={k:v for k,v in jsonify(dev).items() if k!='per_image'})
            temp=output/'candidate.tmp';torch.save(model.state_dict(),temp);record['weights_sha256']=digest(temp)
            if key>best:
                best=key;temp.replace(output/'selected.pt');state['selected']=j
            else:temp.unlink()
            state['curves'].append(record);slabs=[];print(arm,seed,j,key,flush=True)
        if j%16==0:(output/'progress.json').write_text(json.dumps({'step':j,'mean_loss':float(loss.detach()),'seconds':optimizer_seconds})+'\n')
    if Path('/proc/self/stat').is_file() and hasattr(time,'CLOCK_BOOTTIME'):
        start_ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])
        state['cold_process_to_seal_seconds']=time.clock_gettime(time.CLOCK_BOOTTIME)-start_ticks/os.sysconf('SC_CLK_TCK')
    state['module_import_to_seal_seconds']=time.perf_counter()-MODULE_START
    state.update(optimizer_seconds=optimizer_seconds,fit_plus_development_seconds=time.perf_counter()-start,selected_sha256=hashlib.sha256((output/'selected.pt').read_bytes()).hexdigest());(output/'seal.json').write_text(json.dumps(state,indent=2)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('arm',choices=ARMS);ap.add_argument('seed',type=int,choices=SEEDS);ap.add_argument('--cohort',type=Path,default=ROOT/'working/train_dev.npz');ap.add_argument('--device',default='cpu');args=ap.parse_args()
    torch.set_num_threads(1);train(args.arm,args.seed,args.cohort,ROOT/'working'/f'{args.arm}-{args.seed}',torch.device(args.device))
