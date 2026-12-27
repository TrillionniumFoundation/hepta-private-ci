"""Encode intact annotations and existing numerical media, never export their features."""
import argparse
from collections import Counter
import json
import time
from pathlib import Path

import torch
import numpy as np
from PIL import Image
from transformers.video_utils import VideoMetadata
from tail_cache import stage,assets,configure,Tail,require,pool,output
from action_read import ACTION_SET,SHORT_SET,digest


def inputs(proc,mode,row,video,audio):
    duration=len(audio)/16000.
    require(duration in (.5,1.),'duration')
    if mode==0:
        task=dict(text=[row['text']])
    elif mode==1:
        task=dict(images=[Image.fromarray(video[2])],images_kwargs={'max_soft_tokens':70})
    elif mode==2:
        task=dict(audio=[audio],sampling_rate=16000)
    else:
        m=VideoMetadata(total_num_frames=4,fps=4./duration,width=224,height=224,duration=duration,
                        video_backend='epic-event-time-v1',frames_indices=[0,1,2,3])
        task=dict(videos=[video[[0,1,3,4]]],videos_kwargs={
            'video_metadata':[m],'do_sample_frames':False,'max_soft_tokens':70,
            'add_timestamps':False},return_metadata=True)
    t=proc(**task,return_tensors='pt',padding=True,truncation=False)
    t.pop('video_metadata',None)
    require(len(t['input_ids'])==1 and t['input_ids'].shape[1]<=1024 and
            all(torch.isfinite(x).all() for x in t.values()),"inputs")
    return t


def encode(model,source,selection,folder,out,report,start_clip=0,end_clip=16,short=False):
    configure()
    start=time.perf_counter()
    require(digest(selection)==(SHORT_SET if short else ACTION_SET) and 0<=start_clip<end_clip<=16,'actions')
    actions=json.loads(selection.read_bytes())
    out.mkdir(mode=0o700)
    _,_,_,revision,proc,enc=stage(model,source)
    net=Tail(enc)
    require(all(not p.requires_grad for p in enc.parameters()),'fixed')
    n=Counter()
    def count(k):
        def apply(a,b):
            n[k]+=1
        return apply
    hooks=[q.register_forward_pre_hook(count(k)) for k,q in (
       ('vision',enc.vision_tower),('audio',enc.audio_tower),('language',enc.language_model))]
    stash=[]
    def remember(m,args):
        require(len(args)==2,'PLE')
        stash.append(tuple(v.detach().clone() for v in args))
    hooks.append(net.ple.register_forward_pre_hook(remember))
    private={}
    elapsed=[0.]*4
    seen,tokens,used=0,0,0
    print('model',round(time.perf_counter()-start,2),flush=True)
    for i in range(start_clip,end_clip):
        path=folder/f'{i:02d}.npz'
        # Pipeline reads may precede the final seal. Require the exact bytes at completion.
        before=digest(path)
        with np.load(path,allow_pickle=False) as z:
            video=z['visual']
            audio=z['audio']
        require(video.shape==(len(actions[i]),5,224,224,3) and
                audio.shape==(len(actions[i]),8000 if short else 16000) and digest(path)==before,"panel")
        item=dict(source=before,activations=[])
        for j,r in enumerate(actions[i]):
            time0=time.perf_counter()
            with torch.no_grad():
                for mode in range(4):
                    step=time.perf_counter()
                    data=inputs(proc,mode,r,video[j],audio[j])
                    stash.clear()
                    y=enc(**data).last_hidden_state
                    require(len(stash)==1 and y.shape==(1,data['input_ids'].shape[1],768),'output')
                    h,x=stash[0]
                    require(torch.equal(net(h,x),y),'suffix')
                    mask=data['attention_mask'].unsqueeze(-1).float()
                    unit=pool(y,mask)[0]
                    require(torch.isfinite(unit).all() and abs(unit.norm().item()-1)<1e-5,'features')
                    dest=out/f'{i:02d}_{j:02d}_{mode}.pt'
                    with dest.open('xb') as f:
                        torch.save((h,x,mask,unit),f)
                    item['activations'].append(digest(dest))
                    tokens+=mask.numel()
                    used+=dest.stat().st_size
                    elapsed[mode]+=time.perf_counter()-step
            seen+=1
            print('event',seen,round(time.perf_counter()-time0,2),round(time.perf_counter()-start,2),flush=True)
        private[str(i)]=item
        output(out/f'{i:02d}.json',item)
    for h in hooks:
        h.remove()
    require(n==dict(vision=2*seen,audio=seen,language=4*seen) and assets(model)==revision,'coverage')
    seal=json.loads((folder/'seal.json').read_bytes())
    require(len(seal)==16 and all(seal[int(i)]==g['source'] for i,g in private.items()),"input seal")
    output(out/'identity.json',private)
    output(report,dict(events=seen,model=revision,seconds=time.perf_counter()-start,
                calls=dict(n),states=4*seen,tokens=tokens,activation_bytes=used,seconds_by_input=elapsed,
                execution='cpu',start=start_clip,end=end_clip,source_checked=True))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in ('model','source','selection','folder','out','report'):
        parser.add_argument(k,type=Path)
    parser.add_argument('--start-clip',type=int,default=0)
    parser.add_argument('--end-clip',type=int,default=16)
    parser.add_argument('--short',action='store_true')
    a=parser.parse_args()
    encode(a.model,a.source,a.selection,a.folder,a.out,a.report,a.start_clip,a.end_clip,a.short)
