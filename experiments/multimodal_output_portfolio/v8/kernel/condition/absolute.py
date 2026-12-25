"""Absolute-frame, movement and shared-reference controls for request matching."""
import json
from pathlib import Path
import sys

import torch
import specific as q

c=q.c
s=q.s


def stats(images,video,panel):
    x,y,plans,people=panel
    _,_,gt_i,gt_v=y
    im=x[1]
    i,v=images.mean(0),video.mean(0)
    v0=(255*video).round()/255
    fields={
        'image':(i,gt_i),
        'mean_frame':(v.mean(1),gt_v.mean(1)),
        'frames':(v,gt_v),
        'movement':(v.diff(dim=1),gt_v.diff(dim=1)),
        'residual':(v.mean(1)-im,gt_v.mean(1)-im),
        'one_uint8':(v0[0],gt_v),
        'motion_uint8':(v0[0].diff(dim=1),gt_v.diff(dim=1))}
    results={}
    for key,(a,b) in fields.items():
        r=q.paired(a.flatten(1),b.flatten(1),people)
        results[key]=dict(rate=r['rates'],rmse=float(c.rms((a-b).flatten())))
    return results


@torch.no_grad()
def run(entry,root,prefix,ancestor,weights,out):
    source=s.setup(entry,ancestor)
    d=json.loads((weights/'media.json').read_bytes())
    fit=c.Fit(s.data(root,prefix,'fit'))
    nets={(k,m):c.load(source,d,weights,m,k) for k in s.SEEDS for m in c.MODES}
    result={}
    for key in s.KEYS:
        panel=s.data(root,prefix,key)
        x,_,_,people=panel
        f,im,*_=x
        frame=im[:,None].expand(-1,4,-1,-1,-1)
        prior=fit.displacement(x)
        wrong=prior[c.rotation(people)]
        mu=f[:,1796:].view(-1,4,3,16,16)[:,:3].mean(1)
        same=torch.zeros_like(mu)
        for sp in sorted(set(people)):
            same[people==sp]=mu[people==sp].mean(0)
        def static(i):
            return stats(i[None],i[None,:,None].expand(1,-1,4,-1,-1,-1),panel)
        def pose(i,v,correction):
            return stats((i+correction[:,0]).clamp(0,1),(v+correction[:,1:]).clamp(0,1),panel)
        result[key]=dict(early=static(im),average=static(mu),constant=static(same),
                        projected=pose(im[None],frame[None],prior),models={})
        for seed in s.SEEDS:
            rows={}
            for mode in c.MODES:
                _,_,i,v=c.draw(nets[seed,mode],panel,seed)
                rows[mode]=dict(raw=stats(i,v,panel),specific=pose(i,v,prior),mispaired=pose(i,v,wrong))
            result[key]['models'][seed]=rows
        print(key,flush=True)
    with out.open('x') as file:
        json.dump(result,file,allow_nan=False)
    print(s.digest(out))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
