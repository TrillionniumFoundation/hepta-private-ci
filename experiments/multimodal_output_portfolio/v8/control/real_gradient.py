"""Check directional derivatives through the selected policy and the actual four-head network."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
from fit_real import nt, mixing, objective


def check(root,folder):
    nt.configure()
    torch.manual_seed(761456)
    x=nt.first(root,folder,'fit')
    pm=nt.mid(root,'fit',range(96))
    z=nt.reveal(root,'fit',range(96))
    y=nt.targets(root,'fit')
    fit=nt.features(x,pm,z)
    pair=nt.read_pair(root,folder,nt.SEEDS[0])
    groups={}
    params={}
    for name,model in zip(['early','late'],pair[:2]):
        for k,p in model.named_parameters():
            if not k.startswith('route.'):
                p.requires_grad_(True)
                params[name+'/'+k]=p
                kind='head' if k.startswith('heads.') else ('encoder' if k.startswith('encode.') else 'state')
                groups.setdefault(name+'/'+kind,[]).append(name+'/'+k)
    init={name:p.detach().clone() for name,p in params.items()}
    d={name:torch.randn_like(p) for name,p in params.items()}
    for keys in groups.values():
        norm=sum(d[k].square().sum() for k in keys).sqrt()
        for k in keys:
            d[k]/=norm
    items=[]
    for n,h in [(8,5),(16,8)]:
        mix=mixing(fit,np.random.default_rng(3097).choice(96,n,replace=False))
        def score():
            return objective(mix,nt.score_matrices(pair,x,pm,z,y),mode,h)
        for mode in ['uniform','optimal','adverse']:
            for p in params.values():
                p.grad=None
            value=score()
            value.backward()
            paths=groups if n==8 else {'all':list(params)}
            with torch.no_grad():
                for tag,keys in paths.items():
                    true=sum(float((params[k].grad*d[k]).sum()) for k in keys)
                    step=1.e-5
                    def reeval(sign):
                        for k in keys:
                            params[k].copy_(init[k]+sign*step*d[k])
                        return float(score())
                    fd=(reeval(1)-reeval(-1))/(2*step)
                    for k in keys:
                        params[k].copy_(init[k])
                    items.append(dict(n=n,h=h,mode=mode,section=tag,gradient=true,
                                      difference=fd,error=abs(fd-true)))
    print(json.dumps(dict(items=items,worst=max(r['error'] for r in items)),allow_nan=False))


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
