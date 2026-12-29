"""Fixed BANKING77 program split across hidden layers. No dataset access here."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import resource
from time import perf_counter_ns

import numpy as np
from tools.hcsn.internal_edit_20261228.local import Local
from tools.hcsn.intent77_20261228.field import rules,basis,dig,require

D,L=1024,24
SOURCE=range(773,848)
CODE=range(848,922)
OUTPUT=range(922,999)
BLOCKS=(5,11,17)
SITES=('drive','time','gate','out')
SIZE='0.1B'
PARENT='d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'
MANIFEST='bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae'
DRIVE='e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861'
PINS={
    'research/hcsn_intent77_20261228/installed.json':'39bb90c22f492cebbeb1739e70aad29f3c3566f96fd6e8f7e035d5f4987ff33c',
    'research/hcsn_intent77_20261228/FREEZE.md':'89c0fdb4357154b6ff508d58d314cd815889c29291e7d0b884126dc196574a3a',
    'research/hcsn_intent77_20261228/scored.json':'0eea6f185794af086ed68b1a4a0695a3382ee5677ae57245131cc226dfa47874',
    'tools/hcsn/intent77_20261228/field.py':'76f7aa66f912840847152366089448a34b11e331ed281eb9480acc94a996bf12',
    'tools/hcsn/intent77_20261228/program.tsv':'d7ec1d30b0ccc9e0c0bc6831a46d0abffe087917b3e481e199d606fac13a8a50',
    'tools/hcsn/intent77_20261228/vocabulary.tsv':'3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17',
    'tools/hcsn/intent77_20261228/evaluate.py':'982326dab24f6926fdd06d4226dbdd57a4b9b1ecd5ebc12adc4f34f2b03ad5b5',
    'tools/hcsn/renewal_evidence_20261228/runtime.py':'98b91862d51003aadb4286854df2a5652449584b0dca234d864d0d38545cd66d',
}


def file_hash(p):
    return sha256(p.read_bytes()).hexdigest()


def check_repo(repo):
    for k,v in PINS.items():
        require(file_hash(repo/k)==v,k)


def parent(models,installed):
    m=Local(models/SIZE,installed/SIZE,DRIVE)
    require(m.identity==MANIFEST and m.cfg.width==D and m.cfg.layers==L,'checkpoint')
    return m


def selected(block):
    require(block in BLOCKS,'block')
    return np.arange(77) if block==17 else np.arange(block==11,74,2)


def rows(block):
    # Equal clock group, lane and parity in each pair.
    j=np.arange(len(selected(block)))
    a=16*(j//8)+j%8
    return np.column_stack((a,a+160)).ravel()


def pulse(x):
    """Closed-form one-step boundary at dt=0.91, initial b=u=0.5."""
    dt=.91
    y=.825-x
    z=math.exp(-y)
    k=1-z
    call=k*k*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*z**4-k)
    put=(1+3*y)*math.exp(-3*y)
    hit=(.625+.5*y)*z*z
    rate=.5+hit
    steady=.5/rate
    target=(3*call+9*put+4*steady*hit)/16
    db=math.exp(-.75*dt)
    cross=(3/16)*hit*(db-math.exp(-rate*dt))/(rate-.75)
    return 6*(db*.5+(1-db)*target+cross*(.5-steady)-.375)


GAIN=.5*(pulse(.4)-pulse(-.4))


def design(block,site,c,parent_columns,bias):
    """Rows of drive, time, gate or transposed out, in pair order."""
    q=selected(block)
    m=rows(block)
    source=block!=17
    z=parent_columns.astype(float)
    if site=='out':
        dst=(848 if source else 922)+q
        alpha=math.sqrt(L)*(1/GAIN if source else 2.)
        pair=(alpha*c[:,dst].T)[:,None,:]*np.array([1.,-1.])[None,:,None]
        return (z+pair.reshape(z.shape)).astype('<f4')
    require(np.array_equal(bias[m[::2]],bias[m[1::2]]),'matched bias')
    shared=np.repeat(z.reshape(-1,2,D).mean(axis=1),2,axis=0)
    u=c[:,773:999]
    target=np.zeros((len(m),u.shape[1]))
    if site=='drive':
        if source:
            target[np.arange(len(m)),np.repeat(q,2)]=np.tile([.4,-.4],len(q))/math.sqrt(D/75.)
        else:
            target[:,75:149]=rules()[0][:,:,:74].reshape(-1,74)
    elif site=='time':
        if source:
            target[:,0]=(math.log(.86/.09)-bias[m].astype(float))/math.sqrt(D/75.)
        else:
            target[:,75:149]=rules()[1][:,:,:74].reshape(-1,74)
            target[:,75]-=bias[m].astype(float)
    else:
        require(site=='gate' and not bias[m].any(),'gate')
    return np.ascontiguousarray(shared+(target-shared@u)@u.T,dtype='<f4')


def name(block,site):
    return f'blocks.{block}.{site}.weight'


def view(w,site):
    return w.T if site=='out' else w


def install(w,block,site,folder,row):
    m=rows(block)
    path=folder/(name(block,site)+'.f32')
    require(w.shape==(D,D) and w.dtype=='<f4' and dig(w)==row['before'],'parent matrix')
    require(path.stat().st_size==4*len(m)*D and file_hash(path)==row['patch'],'patch file')
    view(w,site)[m]=np.fromfile(path,dtype='<f4').reshape(len(m),D)
    require(dig(w)==row['after'],'installed matrix')


def build(args):
    check_repo(args.repo)
    start=perf_counter_ns()
    c=basis(D)
    args.patch.mkdir(parents=True)
    before,after,rollback=[sha256() for _ in range(3)]
    patches={}
    sites={name(j,k):(j,k) for j in BLOCKS for k in SITES}
    with parent(args.models,args.installed) as model:
        for key in model.tensors:
            w=model.weight(key)
            before.update(w.data)
            if key in sites:
                block,site=sites[key]
                b=model.weight(key[:-6]+'bias')
                m=rows(block)
                seed=dig(w)
                saved=view(w,site)[m].copy()
                post=design(block,site,c,saved,b)
                path=args.patch/(key+'.f32')
                with path.open('xb') as fp:
                    fp.write(post.tobytes())
                view(w,site)[m]=post
                row=dict(before=seed,after=dig(w),patch=dig(post),block=block,site=site,
                         axis=int(site=='out'),indices=m.tolist(),words=post.size,
                         changed=int(np.count_nonzero(saved.view('<u4')!=post.view('<u4'))))
                view(w,site)[m]=saved
                install(w,block,site,args.patch,row)
                after.update(w.data)
                plus=view(w,site)[m]
                minus=plus-(plus-saved)
                row['subtraction_mismatch']=int(np.count_nonzero(minus.view('<u4')!=saved.view('<u4')))
                row['subtraction_peak']=float(abs(minus-saved).max())
                view(w,site)[m]=saved
                require(dig(w)==seed,'rollback')
                patches[key]=row
            else:
                after.update(w.data)
            rollback.update(w.data)
        require(before.hexdigest()==rollback.hexdigest()==PARENT and len(model.used)==208 and
                model.modified=={'blocks.0.drive.weight'} and len(patches)==12,'whole model')
    result=dict(parent=PARENT,edited=after.hexdigest(),restored=rollback.hexdigest(),
                patches=patches,total_changed=sum(r['changed'] for r in patches.values()),
                patch_bytes=sum(4*r['words'] for r in patches.values()),source=PINS,
                gain=GAIN,script=file_hash(Path(__file__)),plan=file_hash(args.plan))
    print(json.dumps(dict(manifest=result,write_and_check_ns=perf_counter_ns()-start,
                          max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                     indent=2,allow_nan=False,sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','models','installed','patch','plan'):
        p.add_argument(key,type=Path)
    build(p.parse_args())
