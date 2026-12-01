"""Matched-byte training and sealed testing for continuous physical drive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from experiment import SEEDS,sha,split,eval_nll,mean_bits,store


def body(args):
    import numpy as np
    import torch
    from torch.nn import functional as F
    import filtered_cell as cell
    from language import ByteModel
    torch.set_num_threads(1);torch.set_num_interop_threads(1);cell.load(args.lib)
    raw,dev,_=split(args.corpus.read_bytes());data=np.frombuffer(raw,dtype=np.uint8)
    torch.manual_seed(args.seed);reference=ByteModel('native-phase')
    initial_hash=hashlib.sha256(b''.join(x.detach().numpy().tobytes() for x in reference.parameters())).hexdigest()
    del reference
    torch.manual_seed(args.seed);now=time.perf_counter();c0=time.process_time()
    net=cell.FilteredModel()
    h=hashlib.sha256(b''.join(x.detach().numpy().tobytes() for x in net.parameters())).hexdigest()
    assert h==initial_hash
    opt=torch.optim.AdamW(net.parameters(),lr=.002,betas=(.9,.99),weight_decay=.01)
    rng=np.random.default_rng(args.seed);digest=hashlib.sha256();offset=np.arange(33);gnorm=[]
    cell.reset_stats()
    for _ in range(512):
        starts=rng.integers(0,len(data)-32,size=16);digest.update(starts.astype('<i8').tobytes())
        batch=torch.from_numpy(data[starts[:,None]+offset].astype('int64'))
        opt.zero_grad(set_to_none=True)
        loss=F.cross_entropy(net(batch[:,:-1]).reshape(-1,256),batch[:,1:].reshape(-1))
        loss.backward()
        gnorm.append(float(torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)))
        opt.step()
    wall=time.perf_counter()-now;cpu=time.process_time()-c0
    training=dict(events=cell.EVENTS,minimum_transverse_speed=cell.MIN_RATE,
                  fraction_grad_norm_above_1=float(np.mean(np.array(gnorm)>1)),
                  gradient_norm_quantiles=np.quantile(gnorm,[0,.5,.9,1]).tolist())
    expected=json.loads((args.study/'runs'/f'{args.seed}-native-phase.json').read_bytes())
    assert digest.hexdigest()==expected['train_index_sha256_at512']
    cell.reset_stats()
    t=time.perf_counter();val,_=eval_nll(net,dev)
    dev_time=time.perf_counter()-t
    state=args.output/f'filtered-{args.seed}.npz'
    np.savez_compressed(state,**{k:v.detach().numpy() for k,v in net.state_dict().items()})
    return dict(seed=args.seed,initial_matches_parent_sha256=h,training_index_sha256=digest.hexdigest(),
                parameter_count=sum(x.numel() for x in net.parameters()),trained_targets=512*512,fit_wall_seconds=wall,fit_cpu_seconds=cpu,
                dev_bpc=mean_bits(val),dev_seconds=dev_time,train_dynamics=training,dev_events=cell.EVENTS,
                dev_minimum_transverse_speed=cell.MIN_RATE,state_file=state.name,state_sha256=sha(state),
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def run(args):
    args.output.mkdir(parents=True,exist_ok=True)
    t=time.perf_counter()
    subprocess.run(['c++','-O3','-std=c++17','-fPIC','-shared',str(HERE/'filtered.cpp'),'-o',str(args.lib)],check=True)
    compile_time=time.perf_counter()-t
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    report=dict(compile_seconds=compile_time,library_sha256=sha(args.lib),protocol_sha256=sha(HERE/'PROTOCOL.md'),runs=[])
    for seed in SEEDS:
        t=time.perf_counter();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        cmd=[sys.executable,str(Path(__file__).resolve()),str(args.corpus),str(args.study),str(args.output),str(args.lib),'--worker','--seed',str(seed)]
        result=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,text=True,check=True)
        r=json.loads(result.stdout);u=resource.getrusage(resource.RUSAGE_CHILDREN)
        r.update(cold_worker_seconds=time.perf_counter()-t,cold_cpu_seconds=u.ru_utime+u.ru_stime-cpu.ru_utime-cpu.ru_stime)
        report['runs'].append(r);print(seed,r['dev_bpc'],r['fit_wall_seconds'],flush=True)
    store(args.output/'seal.json',report)


def score(args):
    import numpy as np
    import torch
    import filtered_cell as cell
    torch.set_num_threads(1);torch.set_num_interop_threads(1);cell.load(args.lib)
    _,_,test=split(args.corpus.read_bytes())
    seal=json.loads((args.output/'seal.json').read_text());assert len(seal['runs'])==3
    parent=json.loads((args.study/'test.json').read_text())
    out=[]
    for r in seal['runs']:
        net=cell.FilteredModel();p=args.output/r['state_file'];assert sha(p)==r['state_sha256']
        with np.load(p,allow_pickle=False) as state: net.load_state_dict({k:torch.from_numpy(state[k]) for k in state.files})
        cell.reset_stats();t=time.perf_counter();loss,_=eval_nll(net,test);elapsed=time.perf_counter()-t
        primary=next(row['checkpoints']['512'] for row in parent['models'] if row['seed']==r['seed'] and row['arm']=='native-phase')
        out.append(dict(seed=r['seed'],test_bpc=mean_bits(loss),target_n=len(loss),parent_bpc=primary['test_bpc'],
                        bpc_delta=mean_bits(loss)-primary['test_bpc'],evaluation_seconds=elapsed,events=cell.EVENTS,
                        minimum_test_transverse_speed=cell.MIN_RATE,per_byte_loss_sha256=hashlib.sha256(loss.astype('<f4').tobytes()).hexdigest()))
    store(args.output/'results.json',dict(seal_sha256=sha(args.output/'seal.json'),runs=out))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('corpus','study','output','lib'):p.add_argument(k,type=Path)
    p.add_argument('--worker',action='store_true');p.add_argument('--score',action='store_true');p.add_argument('--seed',type=int)
    args=p.parse_args()
    if args.worker:print(json.dumps(body(args)))
    elif args.score:score(args)
    else:run(args)
