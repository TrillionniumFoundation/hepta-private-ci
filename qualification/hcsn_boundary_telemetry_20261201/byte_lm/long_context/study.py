"""Compare short and long training with byte-for-byte identical labels at each optimization step."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import resource
import subprocess
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from experiment import DIGEST, sha, store
SEEDS=(26111,26203,26309)
ARMS=('native-phase','native-drive','transformer')


def corpus(path):
    data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==DIGEST
    n=len(data);cut1=n*90//100;cut2=n*95//100
    return data[:cut1-128],data[cut1:cut2-128],data[cut2:]


def model(arm,seed):
    import torch
    from language import ByteModel
    torch.manual_seed(seed)
    net=ByteModel(arm)
    delattr(net,'pos')
    pos=torch.arange(128)[:,None];freq=torch.exp(-np.log(10000.)*torch.arange(0,32,2)/32)
    fixed=torch.empty(128,32)
    fixed[:,0::2]=.03*torch.sin(pos*freq)
    fixed[:,1::2]=.03*torch.cos(pos*freq)
    net.register_buffer('pos',fixed)
    return net


def evaluate(net,data,length,pos_offset):
    import torch
    from torch.nn import functional as F
    from memory import logits
    net.eval();raw=np.frombuffer(data,dtype=np.uint8);loss=[]
    starts=np.arange(0,len(raw)-113,16)
    with torch.no_grad():
        for b in range(0,len(starts),48):
            st=starts[b:b+48];ix=st[:,None]+128-length+np.arange(length)
            ids=torch.tensor(raw[np.minimum(ix,len(raw)-1)],dtype=torch.int64)
            ti=st[:,None]+np.arange(113,129)
            target=torch.tensor(raw[np.minimum(ti,len(raw)-1)],dtype=torch.int64)
            z=logits(net,ids,pos_offset)[:,-16:]
            nll=F.cross_entropy(z.reshape(-1,256),target.ravel(),reduction='none').reshape(target.shape)
            loss.extend(nll.numpy()[ti<len(raw)].tolist())
    assert len(loss)==len(raw)-113
    a=np.array(loss,dtype='<f4')
    return dict(bpc=float(a.mean(dtype=np.float64)/np.log(2)),n=len(a),loss_sha256=hashlib.sha256(a.tobytes()).hexdigest())


def worker(args):
    import torch
    from torch.nn import functional as F
    from language import load_fused
    torch.set_num_threads(1);torch.set_num_interop_threads(1);load_fused(args.lib)
    raw,dev,_=corpus(args.corpus)
    data=np.frombuffer(raw,dtype=np.uint8);begin=time.perf_counter();cpu=time.process_time()
    net=model(args.arm,args.seed)
    initial=hashlib.sha256(b''.join(p.detach().numpy().tobytes() for p in net.parameters())).hexdigest()
    opt=torch.optim.AdamW(net.parameters(),lr=.002,betas=(.9,.99),weight_decay=.01)
    rng=np.random.default_rng(args.seed)
    ix_stream=hashlib.sha256();target_stream=hashlib.sha256()
    window=np.arange(129)
    for _ in range(1024):
        starts=rng.integers(0,len(data)-128,size=4)
        ix_stream.update(starts.astype('<i8').tobytes())
        part=data[starts[:,None]+window];target_stream.update(np.ascontiguousarray(part[:,1:]).tobytes())
        x=torch.tensor(part[:,:-1],dtype=torch.int64).reshape(-1,args.length)
        y=torch.tensor(part[:,1:],dtype=torch.int64).reshape(-1,args.length)
        opt.zero_grad(set_to_none=True)
        loss=F.cross_entropy(net(x).reshape(-1,256),y.ravel())
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True);opt.step()
    fit=time.perf_counter()-begin;fit_cpu=time.process_time()-cpu
    net.eval();t=time.perf_counter()
    val=evaluate(net,dev,args.length,0)
    p=args.output/'states'/f'{args.seed}-{args.arm}-{args.length}.npz';p.parent.mkdir(exist_ok=True)
    np.savez_compressed(p,**{k:v.detach().numpy() for k,v in net.state_dict().items()})
    return dict(seed=args.seed,arm=args.arm,length=args.length,trainable_parameters=sum(p.numel() for p in net.parameters()),
                initial_parameters_sha256=initial,training_offset_sha256=ix_stream.hexdigest(),training_target_bytes_sha256=target_stream.hexdigest(),
                targets_observed=4*128*1024,fit_seconds=fit,fit_cpu_seconds=fit_cpu,dev=val,dev_and_save_seconds=time.perf_counter()-t,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,state_file=p.name,state_sha256=sha(p))


def run(args):
    args.output.mkdir(exist_ok=True,parents=True)
    p=args.output/'train_progress.json'
    order=[(s,a,k) for s in SEEDS for a in ARMS for k in (32,128)];random.Random(310041).shuffle(order)
    report=json.loads(p.read_text()) if p.exists() else dict(runs=[],protocol_sha256=sha(HERE/'PROTOCOL.md'),arm_order=order)
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    for s,a,k in order:
        if any((s,a,k)==(r['seed'],r['arm'],r['length']) for r in report['runs']):continue
        cmd=[sys.executable,str(Path(__file__).resolve()),str(args.corpus),str(args.output),str(args.lib),
             '--worker','--seed',str(s),'--arm',a,'--length',str(k)]
        start=time.perf_counter();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        r=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,text=True,env=env)
        u=resource.getrusage(resource.RUSAGE_CHILDREN)
        row=json.loads(r.stdout)
        row.update(cold_worker_seconds=time.perf_counter()-start,cold_cpu_seconds=u.ru_utime+u.ru_stime-cpu.ru_utime-cpu.ru_stime)
        report['runs'].append(row);store(p,report)
        print(s,a,k,round(row['dev']['bpc'],4),round(row['cold_worker_seconds'],2),flush=True)
    for s in SEEDS:
        rows=[r for r in report['runs'] if r['seed']==s]
        assert len({r['training_target_bytes_sha256'] for r in rows})==1
        assert len({r['training_offset_sha256'] for r in rows})==1
        for a in ARMS:
            assert len({r['initial_parameters_sha256'] for r in rows if r['arm']==a})==1
    store(args.output/'seal.json',report)


def score(args):
    import torch
    from language import load_fused
    torch.set_num_threads(1);torch.set_num_interop_threads(1);load_fused(args.lib)
    _,_,test=corpus(args.corpus)
    report=json.loads((args.output/'seal.json').read_text());assert len(report['runs'])==18
    results=[]
    for r in report['runs']:
        net=model(r['arm'],r['seed']);p=args.output/'states'/r['state_file'];assert sha(p)==r['state_sha256']
        with np.load(p,allow_pickle=False) as weights:net.load_state_dict({k:torch.from_numpy(weights[k]) for k in weights.files})
        now=time.perf_counter()
        result=dict(seed=r['seed'],arm=r['arm'],length=r['length'],test=evaluate(net,test,r['length'],0))
        if r['length']==128:
            result['fixed_weight_truncated_32']=evaluate(net,test,32,96)
        result['scoring_seconds']=time.perf_counter()-now
        results.append(result);store(args.output/'test.json',dict(seal_sha256=sha(args.output/'seal.json'),runs=results))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('corpus','output','lib'):p.add_argument(k,type=Path)
    p.add_argument('--worker',action='store_true');p.add_argument('--score',action='store_true');p.add_argument('--arm',choices=ARMS)
    p.add_argument('--seed',type=int);p.add_argument('--length',type=int,choices=(32,128))
    args=p.parse_args()
    if args.worker:print(json.dumps(worker(args)))
    elif args.score:score(args)
    else:run(args)
