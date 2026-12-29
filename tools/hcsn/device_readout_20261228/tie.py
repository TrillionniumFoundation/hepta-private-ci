"""Build two-lane competition grids once on CPU. GPU receives immutable inputs."""
import argparse
import base64
import inspect
from itertools import combinations
import json
from pathlib import Path
import tempfile
import zlib
import numpy as np

if __package__:
    from . import package
    from .device import GPU,CPU,prepare,encode,panel_input,forward
    from .emit import HEADS,SIZES,basis,dig
    from .interval import certified
    from .margin import OFFSETS


def paired_inputs(charges):
    fees=np.array(charges,dtype='<f4')
    if fees.shape not in ((18,),(234,)) or not ((fees>=0)&(fees<=1)).all():
        raise ValueError('invalid charges')
    pairs=list(combinations(range(4),2))
    width=len(fees)//18
    i,j=np.repeat(pairs,3*width,axis=0).T
    y=np.repeat(np.tile([-1,0,1],6),width)
    r=np.arange(len(i))
    obs=np.zeros((len(i),4),'<f4')
    obs[r,i]=obs[r,j]=y
    cost=np.full_like(obs,.5)
    cost[r,i]=.125
    cost[r,j]=fees
    legal=np.zeros_like(obs)
    legal[r,i]=legal[r,j]=1.
    x=encode(np.column_stack((obs,np.abs(obs),cost,legal))[:,None,:])
    return x,i,j,legal.astype(bool)


def race(size,params,backend,x,i,j):
    def affine(x,key):
        return backend.linear(x,*params[key])
    h=affine(x,'input_projection')
    for k in range(SIZES[size][1]):
        key='blocks.'+str(k)+'.'
        z=backend.norm(h)
        y,_=backend.renewal(affine(z,key+'drive'),affine(z,key+'time'))
        blend=backend.join(y,affine(z,key+'gate'),0.)
        h=backend.join(h,affine(blend,key+'out'),SIZES[size][1]**-.5)
    all_heads={name:affine(h,'heads.'+name)[:,0] for name in HEADS}
    if not all(np.isfinite(v).all() for v in all_heads.values()):
        raise ValueError('nonfinite')
    r=np.arange(len(i))
    return np.column_stack([all_heads[name][r,lane] for name in ('ACT','VERIFY')
                            for lane in (i,j)]).astype('<f4')


def pack(x):
    return base64.b64encode(zlib.compress(x.tobytes(),9)).decode()


def gpu_race(record,code,fees,expected):
    size=record['size']
    x,i,j,_=paired_inputs(fees)
    if dig(x)!=expected:
        raise ValueError('CPU/GPU inputs differ')
    params,_=prepare(size,record,basis(SIZES[size][0]))
    with tempfile.TemporaryDirectory() as tmp:
        backend=GPU(Path(tmp),code)
        values=race(size,params,backend,x,i,j)
        backend.lib.finish()
    return dict(size=size,inputs=dig(x),sha256=dig(values),raw=pack(values))


def build_race(record,out):
    size=record['size']
    c=basis(SIZES[size][0])
    params,_=prepare(size,record,c)
    fees=np.full(18,.125,'<f4')
    cpu=CPU()
    for _ in range(2):
        x,i,j,_=paired_inputs(fees)
        a,b,_,_=race(size,params,cpu,x,i,j).T
        fees=np.clip(fees+(b-a),0.,1.)
    charges=np.clip(fees[:,None]+OFFSETS,0.,1.).ravel()
    x,i,j,_=paired_inputs(charges)
    scores=race(size,params,cpu,x,i,j)
    cpu_data=dict(size=size,fees=charges.tolist(),inputs=dig(x),
                  sha256=dig(scores),raw=pack(scores))
    ordinary,legal=panel_input(record['outcomes'])
    logits=forward(size,params,cpu,ordinary,c)
    verify,act=logits['VERIFY'],logits['ACT']
    normal=certified(act,verify,legal)
    cpu_data.update(normal_defer=int((normal<0).sum()),normal_count=normal.size,
                    normal=pack(np.concatenate([act,verify,legal],axis=-1).astype('<f4')))
    script=package.package(record).rsplit('print(json.dumps(run(pins,cu)',1)[0]
    script+='\nfrom itertools import combinations\n'
    for fn in [paired_inputs,race,pack,gpu_race]:
        script+=inspect.getsource(fn)+'\n'
    script+='fees='+repr(charges.tolist())+'\n'
    script+='print(json.dumps(gpu_race(pins,cu,fees,'+repr(dig(x))+')),flush=True)\n'
    compile(script,'tie_grid','exec')
    (out/('tie_'+size+'.py')).write_text(script)
    (out/('tie_cpu_'+size+'.json')).write_text(json.dumps(cpu_data,allow_nan=False)+'\n')
    print(size,cpu_data['normal_defer'],cpu_data['sha256'],flush=True)


if __name__=='__main__' and __package__:
    p=argparse.ArgumentParser()
    for k in ('models','drive','panel','out'):
        p.add_argument(k,type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    for size in args.sizes:
        build_race(package.pins(args.models,args.drive,args.panel,size),args.out)
