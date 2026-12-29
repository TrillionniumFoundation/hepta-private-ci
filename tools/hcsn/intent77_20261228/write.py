"""Write and reread the two replacement fields before obtaining any queries."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from .field import ROWS, SIZES, basis, trunk, design, dig, apply, require, physical, directly, features
from ..standalone_20261228.hcsn import PINS,pinned


def source(drive,size):
    c=basis(SIZES[size][0])
    _,body,factor=PINS[size]
    root=drive/size
    contents=json.loads(pinned(root/'body.json',body))
    pinned(root/'factors.npy',factor)
    base=trunk(size,c,np.load(root/'factors.npy',allow_pickle=False))
    require(dig(base['drive'][0])==contents['edited'][0]['post'],'first drive')
    return c,base


def open_patch(out,size,row):
    patch={}
    for k in ('drive','time'):
        p=out/size/(k+'.f32')
        require(p.stat().st_size==154*SIZES[size][0]*4,'extent')
        val=np.fromfile(p,'<f4').reshape(154,-1)
        require(dig(val)==row[k]['after'],'patch digest')
        patch[k]=val
    return patch


def create(drive,out,size):
    location=out/size
    location.mkdir(parents=True)
    c,base=source(drive,size)
    patch,stats=design(size,base,c)
    for key in ('drive','time'):
        stats[key]['parent_tensor']=dig(base[key][0])
        patch[key].tofile(location/(key+'.f32'))
    apply(base,open_patch(out,size,stats))
    for key in ('drive','time'):
        stats[key]['post_tensor']=dig(base[key][0])
    x=features(['cash machine','new physical card by mail','pin','wrong fee on transfer',''])
    errors=[float(abs(a-b).max()) for a,b in zip(physical(x,c,base),directly(x),strict=True)]
    require(max(errors)<1.e-4,'interface')
    return dict(**stats,smoke=errors)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('drive',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    result={k:create(a.drive,a.out,k) for k in SIZES}
    print(json.dumps(result,allow_nan=False,indent=2))
