"""Measure full-weight compilation and ordinary BP to a fixed validation loss in independent processes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

def write(p,obj):
    t=p.with_suffix('.tmp');t.write_text(json.dumps(obj,allow_nan=False)+'\n');t.replace(p)

def execute(args):
    began=time.perf_counter()
    import hashlib
    import math
    import numpy as np
    import torch
    from torch.nn import functional as F
    from compiler import ROOT, Model, program, collection, log_table, forward_metric, code_error, BATCH, T
    os.sched_setaffinity(0,{args.core});torch.set_num_threads(1);torch.manual_seed(args.seed)
    data=collection(args.data);tables=json.loads((ROOT.parent/'tables.json').read_text())
    panels={k:a[torch.linspace(0,len(a)-1,512).round().long().numpy()] for k,a in data.items() if k!='train'}
    start=time.perf_counter();rng=np.random.default_rng(args.seed);indices=hashlib.sha256();clock=0.;validation_seconds=0.;history=[]
    dest=args.output/f'{args.seed}-{args.arm}';weight_path=dest.with_suffix('.pt')
    def batch():
        ids=rng.integers(0,len(data['train']),size=BATCH)
        indices.update(np.asarray(ids,dtype='<i8').tobytes())
        return data['train'][ids]
    ok=True
    if args.arm=='direct':
        tic=time.perf_counter();hist=np.zeros((256,256),dtype=np.int64);step=256
        for _ in range(step):
            r=batch()
            np.add.at(hist,(r[:,:-1].ravel(),r[:,1:].ravel()),1)
        m=program(log_table(hist),tables);clock=time.perf_counter()-tic
        tic=time.perf_counter();val=forward_metric(m,panels['validation'])['bpb'];validation_seconds+=time.perf_counter()-tic
        history.append([step,val,clock,validation_seconds])
    else:
        target=json.loads((args.output/f'{args.seed}-direct.json').read_text())['validation_bpb']
        m=Model('full',tables);opt=torch.optim.AdamW(m.parameters(),lr=.0006,weight_decay=.01)
        ok=False
        for step in range(1,1025):
            t=time.perf_counter();r=torch.from_numpy(batch()).long();m.train();opt.zero_grad(set_to_none=True)
            z=m(r[:,:-1]);loss=F.cross_entropy(z.flatten(0,1),r[:,1:].reshape(-1));loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True);opt.step()
            clock+=time.perf_counter()-t
            if step%16==0:
                t=time.perf_counter();val=forward_metric(m,panels['validation'])['bpb'];validation_seconds+=time.perf_counter()-t
                history.append([step,val,clock,validation_seconds])
                write(dest.with_suffix('.progress'),dict(step=step,validation_bpb=val,target=target,optimization_seconds=clock))
                if val<=target:ok=True;break
    t=time.perf_counter();tmp=weight_path.with_suffix('.partial');torch.save(m.state_dict(),tmp);tmp.replace(weight_path)
    save_seconds=time.perf_counter()-t
    ready=time.perf_counter()
    # Linux monotonic time is shared by parent and child. Include process creation and import.
    cold=ready-args.parent_start
    test=forward_metric(m,panels['test'])['bpb']
    h=hashlib.sha256()
    with weight_path.open('rb') as fp:
        for chunk in iter(lambda:fp.read(1<<20),b''):h.update(chunk)
    write(dest.with_suffix('.json'),dict(arm=args.arm,seed=args.seed,step=step,targets=step*BATCH*T,met_validation_gate=ok,validation_bpb=val,independent_test_bpb=test,
        prefix_sha256=indices.hexdigest(),cold_seconds=cold,process_creation_and_import_and_input_seconds=start-args.parent_start,
        training_seconds=clock,validation_seconds=validation_seconds,save_weights_seconds=save_seconds,
        serialized_bytes=weight_path.stat().st_size,serialized_sha256=h.hexdigest(),torch=torch.__version__,cpu_affinity=os.sched_getaffinity(0).pop(),
        dtype='float32',checkpoints=history,scoring_post_ready_seconds=time.perf_counter()-ready))
    print(args.seed,args.arm,step,val,test,cold,flush=True)

def driver(args):
    import fcntl
    args.output.mkdir(parents=True,exist_ok=True)
    lock=(args.output/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if args.core not in os.sched_getaffinity(0):raise ValueError('CPU not available')
    os.sched_setaffinity(0,{args.core})
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    for seed in (38071,38113,38287):
        for arm in ('direct','bp'):
            dest=args.output/f'{seed}-{arm}.json'
            if dest.exists():
                r=json.loads(dest.read_text())
                if r['arm']!=arm or r['seed']!=seed:raise ValueError('wrong receipt')
                continue
            argv=[sys.executable,str(Path(__file__).resolve()),'child','--data',str(args.data),'--output',str(args.output),'--core',str(args.core),'--seed',str(seed),'--arm',arm,'--parent-start',str(time.perf_counter())]
            subprocess.run(argv,env=env,check=True)
    rows=[json.loads((args.output/f'{s}-{a}.json').read_text()) for s in (38071,38113,38287) for a in ('direct','bp')]
    write(args.output/'complete.json',{'rows':rows,'device':'single physical CPU thread, warm file cache shared across participants'})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('role',choices=('driver','child'))
    p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--core',type=int,required=True)
    p.add_argument('--arm',choices=['direct','bp']);p.add_argument('--seed',type=int);p.add_argument('--parent-start',type=float)
    args=p.parse_args();(driver if args.role=='driver' else execute)(args)
