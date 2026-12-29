"""CPU-only four-stage local demonstration. No action, network or production installation."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from scipy.special import log_softmax,softmax

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_adaptive_20261229'))
from adapt import Local,Family,check,digest,Native
from byte_model import SIZES
from editor import TOL


def split(data):
    if not isinstance(data,bytes) or not 2<=len(data)<=65537:
        raise ValueError('section must contain 2..65537 bytes')
    return [data[j:j+65] for j in range(0,len(data)-1,64)]


def fixture():
    # Intentionally small and repetitive. Only a wiring test.
    pairs=[('PERC','observed'),('MEM','stored'),('PRED','predicted'),('VERIFY','checked')]
    return [((f'The {name} cell {verb} a value. A second cell received a message. '*4).encode(),
             (f'This cell {verb} a value. The {name} cell then returned a result. '*2).encode())
            for name,verb in pairs]


def file_tasks(folder):
    # Two distinct files per task. Query files are not opened until after editing.
    root=folder.resolve(strict=True)
    def read(item):
        p=root/item
        check(p.is_file() and not p.is_symlink() and 2<=p.stat().st_size<=65537,'missing or invalid '+item)
        return p.read_bytes()
    for i in range(1,5):
        yield read(f'support{i}.txt'),lambda i=i:read(f'query{i}.txt')


def edit(f,c,laws,alpha):
    w0=f.parents['M1']
    active=np.flatnonzero(c.sum(1)>0)
    target=np.log(np.einsum('skv,sk->sv',laws,alpha))
    target-=target.mean(1,keepdims=True)
    ix=active+1
    delta=target[active]-f.h[ix].astype('d')@w0.T
    physical=np.ascontiguousarray(w0+(f.ih[:,ix]@delta).T,dtype='<f4')
    got=f.h@physical.T
    ideal=f.base['M1'].copy().astype('d')
    ideal[ix]=target[active]
    err=float(np.max(abs(got-ideal)))
    check(err<TOL,'readout write')
    return physical,log_softmax(got.astype('d')[1:],axis=1),err


def replay(size,folder=None,op=None,export=None):
    f=Family(op,size)
    teacher=Local(f,op)
    tasks=file_tasks(folder) if folder else [(x,lambda y=y:y) for x,y in fixture()]
    arm='M1'
    fixed=digest(f.parents[arm])
    baseline=log_softmax(f.base[arm].astype('d')[1:],axis=1)
    records=[]
    for i,(support,read) in enumerate(tasks,1):
        c=f.support(split(support))
        laws=f.laws(arm,c)
        logits=teacher.read()
        alpha=softmax(logits['local'],axis=1)
        w,adapted,err=edit(f,c,laws,alpha)
        u,reset,err_reset=edit(f,c,laws,softmax(logits['reset'],axis=1))
        pre=dict(stage=i,outer=digest(teacher.w),candidate=digest(w),reset=digest(u),
                 write_error=err,reset_error=err_reset,support_bytes=len(support)-1,
                 affected=int((c.sum(1)>0).sum()))
        if i==1: check(pre['candidate']==pre['reset'],'cold start')
        if i>1: check(records[-1]['update']['after']==pre['outer'],'inheritance')
        # Only now consult the labels. No score is used for live adoption.
        rows=split(read())
        x=f.view(rows)
        y=f.observe(rows)
        metrics={k:float(-p[x,y].mean()) for k,p in
                 (('parent',baseline),('reset',reset),('local',adapted))}
        rec=dict(**pre,query_bytes=len(x),metrics=metrics)
        if i<4:
            rec['update']=teacher.update(x,np.log(laws[x,:,y]))
        records.append(rec)
    check(fixed==digest(f.parents[arm]) and len(records)==4,'unchanged parent')
    result=dict(size=size,mode='user_files' if folder else 'synthetic_wiring',
        native=op.report if op is not None else None,parent=fixed,static_keys=digest(f.h),
        episodes=records,automatic_adoption=False,external_actions=0)
    if export:
        # Only on explicit request. User data influence the resulting matrices.
        with export.open('xb') as dst:
            np.savez_compressed(dst,head=w,editor=teacher.w,parent=fixed,size=size,keys=digest(f.h))
        with np.load(export,allow_pickle=False) as src:
            check(np.array_equal(w,src['head']) and np.array_equal(teacher.w,src['editor']),'reload')
        result['export_sha256']=hashlib.sha256(export.read_bytes()).hexdigest()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('--source',type=Path,help='directory holding support1..4.txt and query1..4.txt')
    p.add_argument('--export',type=Path,help='optional new private .npz path')
    p.add_argument('--native',action='store_true')
    args=p.parse_args()
    if args.export: check(args.export.suffix=='.npz' and not args.export.exists(),'new .npz path required')
    with tempfile.TemporaryDirectory() as tmp:
        r=replay(args.size,args.source,Native(tmp) if args.native else None,args.export)
        print(json.dumps(r,indent=2,allow_nan=False))
