"""Development-only study. The official test member is never opened."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import random
import resource
import subprocess
import sys
import time
import zipfile

HERE=Path(__file__).resolve().parent
SEEDS=(8243,8513,8923)
ARCHIVE='1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'


def worker(args):
    import numpy as np
    from sklearn.model_selection import train_test_split
    from profile_fit import profiled_sweep
    import model
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==ARCHIVE
    with zipfile.ZipFile(args.archive) as f:
        data=np.loadtxt(io.BytesIO(f.read('pendigits.tra')),delimiter=',')
    fit,held=train_test_split(np.arange(len(data)),test_size=.2,stratify=data[:,-1],random_state=18203)
    xr, yr, xv, yv=data[fit,:-1],data[fit,-1].astype(int),data[held,:-1],data[held,-1].astype(int)
    mean, scale=xr.mean(0),xr.std(0)
    x=model.normalized(xr,mean,scale)
    xval=model.normalized(xv,mean,scale)
    target=np.eye(10)[yr]
    begin=time.perf_counter();c0=time.process_time()
    table=model.lookup(args.representation)
    w1,w2=model.initialize(args.seed)
    adam=model.Adam([w1,w2])
    order=np.random.default_rng(args.seed+90001)
    budget=(0,25,80) if args.method=='ste' else (0,1,2)
    logs=[];exclude=exclude_cpu=0.
    for epoch in range(budget[-1]+1):
        if epoch:
            if args.method=='profile':
                profiled_sweep(x,target,w1,w2,table,order)
            elif args.method=='direct':
                model.direct_sweep(x,target,w1,w2,table,head,order)
            else:
                adam.update([w1,w2],model.ste_gradients(x,target,w2,table,cache,head))
        cache=model.forward(x,w1,w2,table)
        head=model.ridge(cache[-1],target)
        if epoch in budget:
            stamp,cpu=time.perf_counter(),time.process_time()
            objective=(np.square(cache[-1]@head[0]+head[1]-target).sum()+np.square(head[0]).sum())/len(x)
            if logs and args.method!='ste':
                assert objective<=logs[-1]['train_objective']+1e-10
            pred=(model.forward(xval,w1,w2,table)[-1]@head[0]+head[1]).argmax(axis=1)
            logs.append(dict(epoch=epoch,fit_cpu_seconds=cpu-c0-exclude_cpu,fit_wall_seconds=stamp-begin-exclude,
                             train_objective=float(objective),held_correct=int((pred==yv).sum()),
                             prediction_sha256=hashlib.sha256(pred.astype('i1').tobytes()).hexdigest()))
            exclude+=time.perf_counter()-stamp;exclude_cpu+=time.process_time()-cpu
    return dict(representation=args.representation,method=args.method,seed=args.seed,train_n=len(x),held_n=len(xv),
                rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,checkpoints=logs)


def run(a):
    out={'archive_sha256':ARCHIVE,'train_partition_only':True,'protocol_sha256':hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest(),
         'sources_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                           (HERE/'profile_fit.py', HERE/'study_profile.py', HERE/'verify_profile.py',HERE.parent/'model.py')},'runs':[]}
    spec=[(seed,rep,m) for seed in SEEDS for rep in ('native','plain') for m in ('profile','direct','ste')]
    random.Random(1021982).shuffle(spec)
    for seed,rep,method in spec:
        cmd=[sys.executable,str(Path(__file__).resolve()),str(a.archive),str(a.output),'--worker','--method',method,
             '--representation',rep,'--seed',str(seed)]
        t=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
        r=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,text=True,
                         env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1'))
        record=json.loads(r.stdout)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(worker_wall_seconds=time.perf_counter()-t,worker_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        out['runs'].append(record)
        temp=a.output.with_suffix('.tmp')
        temp.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');temp.replace(a.output)
        print(seed,rep,method,record['checkpoints'][-1]['held_correct'],round(record['worker_wall_seconds'],2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--worker',action='store_true');parser.add_argument('--seed',type=int)
    parser.add_argument('--method',choices=('profile','direct','ste'));parser.add_argument('--representation',choices=('native','plain'))
    a=parser.parse_args()
    if a.worker:
        print(json.dumps(worker(a),allow_nan=False))
    else:
        run(a)
