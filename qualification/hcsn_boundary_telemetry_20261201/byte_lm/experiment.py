"""Train, seal validation choices, then score contiguous held byte streams."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
DIGEST='86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed'
ARMS=('native-phase','ordinary-phase','native-drive','lif','transformer')
SEEDS=(25013,25031,25057)
T,BATCH,TOKEN_UPDATES,WALL=32,16,512,45.


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def store(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
    tmp.replace(path)


def split(raw):
    assert len(raw)==1115394 and hashlib.sha256(raw).hexdigest()==DIGEST
    cut1=len(raw)*90//100;cut2=len(raw)*95//100
    return raw[:cut1-T],raw[cut1:cut2-T],raw[cut2:]


def state(model):
    return {key:t.detach().clone() for key,t in model.state_dict().items()}


def eval_nll(model,raw):
    import numpy as np
    import torch
    import torch.nn.functional as F
    data=np.frombuffer(raw,dtype=np.uint8)
    starts=np.arange(0,len(data)-1,T//2,dtype=np.int64)
    losses=np.full(len(data)-1,np.nan,dtype=np.float32)
    contexts=np.zeros(len(data)-1,dtype=np.uint8)
    model.eval()
    with torch.no_grad():
        for q in range(0,len(starts),64):
            start=starts[q:q+64]
            idx=start[:,None]+np.arange(T)
            safe=np.minimum(idx,len(data)-1)
            tokens=torch.from_numpy(data[safe].astype('int64'))
            target=torch.from_numpy(data[np.minimum(idx+1,len(data)-1)].astype('int64'))
            logits=model(tokens)
            nll=F.cross_entropy(logits.view(-1,256),target.view(-1),reduction='none').view(-1,T).numpy()
            keep=(idx<len(data)-1)&((start[:,None]==0)|(np.arange(T)[None,:]>=T//2))
            assert np.isnan(losses[idx[keep]]).all()
            losses[idx[keep]]=nll[keep]
            contexts[idx[keep]]=np.broadcast_to(np.arange(1,T+1),idx.shape)[keep]
    assert np.isfinite(losses).all() and (contexts>0).all()
    return losses, contexts


def mean_bits(nats,mask=None):
    import numpy as np
    return float((nats if mask is None else nats[mask]).mean(dtype=np.float64)/np.log(2))


def exact_novel_mask(train,test):
    import numpy as np
    # Each fixed-width record contains its full context and target. NUL-safe bytewise equality.
    def record_view(data):
        a=np.frombuffer(data,dtype=np.uint8)
        windows=np.lib.stride_tricks.sliding_window_view(a,T+1)
        return np.ascontiguousarray(windows).view(np.dtype((np.void,T+1))).ravel()
    bank=np.unique(record_view(train))
    matches=np.isin(record_view(test),bank,assume_unique=False)
    novel=np.zeros(len(test)-1,dtype=bool);novel[T-1:]=~matches
    return novel,dict(context_plus_target_bytes=T+1,train_distinct=len(bank),full_test_windows=len(matches),
                      test_matched_train_33byte_windows=int(matches.sum()),test_unseen_windows=int((~matches).sum()))


def worker(args):
    import numpy as np
    import torch
    from torch.nn import functional as F
    from language import ByteModel,load_fused
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    load_fused(args.lib)
    t=time.perf_counter();train,dev,_=split(args.corpus.read_bytes())
    train=np.frombuffer(train,dtype=np.uint8)
    read_seconds=time.perf_counter()-t
    torch.manual_seed(args.seed)
    start,c0=time.perf_counter(),time.process_time()
    net=ByteModel(args.arm)
    opt=torch.optim.AdamW(net.parameters(),lr=.002,betas=(.9,.99),weight_decay=.01)
    init_wall=time.perf_counter()-start;init_cpu=time.process_time()-c0
    prior_eval=prior_cpu=0.
    rng=np.random.default_rng(args.seed)
    states={0:state(net)};wall_step=0;wall_state=states[0]
    logs=[dict(step=0,fit_seconds=init_wall,fit_cpu_seconds=init_cpu)]
    step=0;reached_wall=False
    order_digest=hashlib.sha256();hash512=None;last_wall_hash=None
    offsets=np.arange(T+1)
    while step<TOKEN_UPDATES or not reached_wall:
        step+=1
        starts=rng.integers(0,len(train)-T,size=BATCH)
        order_digest.update(starts.astype('<i8').tobytes())
        batch=torch.from_numpy(train[starts[:,None]+offsets].astype('int64'))
        opt.zero_grad(set_to_none=True)
        logits=net(batch[:,:-1])
        loss=F.cross_entropy(logits.reshape(-1,256),batch[:,1:].reshape(-1))
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.0,error_if_nonfinite=True);opt.step()
        if step%16==0:
            now,cpu=time.perf_counter(),time.process_time()
            elapsed=now-start-prior_eval
            logs.append(dict(step=step,fit_seconds=elapsed,fit_cpu_seconds=cpu-c0-prior_cpu,train_batch_nll=loss.item()))
            if step in (128,TOKEN_UPDATES):
                states[step]=state(net)
            if elapsed<=WALL:
                wall_step=step;wall_state=state(net);last_wall_hash=order_digest.hexdigest()
            else:
                reached_wall=True
            if step==TOKEN_UPDATES:
                hash512=order_digest.hexdigest()
            prior_eval+=time.perf_counter()-now;prior_cpu+=time.process_time()-cpu
    states[wall_step]=wall_state
    log_by_step={i['step']:i for i in logs}
    assert hash512 is not None and last_wall_hash is not None
    tag=f'{args.seed}-{args.arm}'
    dev_start=time.perf_counter()
    vals={};state_files={}
    for k,w in sorted(states.items()):
        net.load_state_dict(w)
        nll,_=eval_nll(net,dev)
        vals[k]=mean_bits(nll)
    eligible_fixed=[k for k in vals if k<=TOKEN_UPDATES]
    eligible_wall=[k for k in vals if log_by_step[k]['fit_seconds']<=WALL]
    chosen=dict(equal_tokens=TOKEN_UPDATES,equal_wall=wall_step,
                dev_selected_tokens=min(eligible_fixed,key=lambda k:(vals[k],k)),
                dev_selected_wall=min(eligible_wall,key=lambda k:(vals[k],k)))
    validation_seconds=time.perf_counter()-dev_start
    save=time.perf_counter()
    (args.output/'states').mkdir(parents=True,exist_ok=True)
    for k in set(chosen.values()):
        filename=f'{tag}-s{k}.npz'
        dest=args.output/'states'/filename
        np.savez_compressed(dest,**{p:v.numpy() for p,v in states[k].items()})
        state_files[k]=dict(filename=filename,sha256=sha(dest))
    return dict(arm=args.arm,seed=args.seed,parameter_count=sum(p.numel() for p in net.parameters()),trainable_bytes=sum(p.numel()*p.element_size() for p in net.parameters()),
                model_initialization_wall=init_wall,corpus_load_seconds=read_seconds,fit_records=logs,
                checkpoint_copy_and_logging_seconds=prior_eval,validation_bpc=vals,validation_seconds=validation_seconds,
                selected=chosen,state_files=state_files,serialization_seconds=time.perf_counter()-save,
                train_index_sha256_at512=hash512,train_index_sha256_at_wall=last_wall_hash,
                process_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                pytorch=str(torch.__version__),numpy=np.__version__,cpu_threads=torch.get_num_threads())


def held_scores(args):
    import numpy as np
    import torch
    from language import ByteModel,load_fused
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    load_fused(args.lib)
    train,_,test=split(args.corpus.read_bytes())
    seal=json.loads((args.output/'validation_seal.json').read_bytes())
    assert len(seal['workers'])==len(ARMS)*len(SEEDS)
    novel,diag=exact_novel_mask(train,test)
    result=dict(split=diag,models=[],validation_seal_sha256=sha(args.output/'validation_seal.json'))
    for filename,digest in seal['workers'].items():
        worker_path=args.output/'runs'/filename
        assert sha(worker_path)==digest
        w=json.loads(worker_path.read_text())
        net=ByteModel(w['arm'])
        metrics={}
        for step,info in w['state_files'].items():
            path=args.output/'states'/info['filename'];assert sha(path)==info['sha256']
            with np.load(path,allow_pickle=False) as s:
                net.load_state_dict({k:torch.from_numpy(s[k]) for k in s.files})
            t=time.perf_counter()
            losses,contexts=eval_nll(net,test)
            record=dict(test_bpc=mean_bits(losses),test_targets=len(losses),scoring_seconds=time.perf_counter()-t,
                        losses_sha256_f32=hashlib.sha256(losses.astype('<f4').tobytes()).hexdigest(),
                        novel_full_string_bpc=mean_bits(losses,novel),
                        supplied_32_bytes_novel_bpc=mean_bits(losses,novel&(contexts==T)),
                        supplied_32_bytes_novel_count=int((novel&(contexts==T)).sum()),
                        context_17_to_23_bpc=mean_bits(losses,(contexts>=17)&(contexts<=23)),
                        context_24_to_32_bpc=mean_bits(losses,contexts>=24))
            metrics[step]=record
        result['models'].append(dict(arm=w['arm'],seed=w['seed'],selected=w['selected'],checkpoints=metrics))
        store(args.output/'test.json',result)


def run(args):
    args.output.mkdir(parents=True,exist_ok=True);(args.output/'runs').mkdir(exist_ok=True)
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    order=[(s,a) for s in SEEDS for a in ARMS];random.Random(241918).shuffle(order)
    compile0=time.perf_counter()
    subprocess.run(['c++','-O3','-std=c++17','-fPIC','-shared',str(HERE/'cell.cpp'),'-o',str(args.lib)],check=True)
    compiler=dict(seconds=time.perf_counter()-compile0,version=subprocess.check_output(['c++','--version'],text=True).splitlines()[0],
                  cpp_sha256=sha(HERE/'cell.cpp'),library_sha256=sha(args.lib))
    meta=dict(pinned_original_commit='6f9487a6fe5b420b7ca9afb0d7c078e37c1d1b4e',corpus_sha256=sha(args.corpus),
              split_bytes=[len(b) for b in split(args.corpus.read_bytes())],compiler=compiler,
              source_hashes={p.name:sha(p) for p in (HERE/'cell.cpp',HERE/'language.py',HERE/'experiment.py',HERE/'PROTOCOL.md')},
              platform=platform.platform(),arm_order=order,workers={})
    for seed,arm in order:
        file=f'{seed}-{arm}.json'
        cmd=[sys.executable,str(Path(__file__).resolve()),str(args.corpus),str(args.output),str(args.lib),'--worker','--arm',arm,'--seed',str(seed)]
        before=time.perf_counter();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        result=subprocess.run(cmd,check=True,stdout=subprocess.PIPE,text=True,env=env)
        current=resource.getrusage(resource.RUSAGE_CHILDREN)
        record=json.loads(result.stdout)
        record.update(total_worker_wall_seconds=time.perf_counter()-before,
                      total_worker_cpu_seconds=current.ru_utime+current.ru_stime-cpu.ru_utime-cpu.ru_stime)
        store(args.output/'runs'/file,record)
        meta['workers'][file]=sha(args.output/'runs'/file)
        store(args.output/'training_progress.json',meta)
        print(seed,arm,record['selected'],round(record['total_worker_wall_seconds'],2),flush=True)
    for seed in SEEDS:
        orders={json.loads((args.output/'runs'/f'{seed}-{arm}.json').read_bytes())['train_index_sha256_at512'] for arm in ARMS}
        assert len(orders)==1
    store(args.output/'validation_seal.json',meta)
    cmd=[sys.executable,str(Path(__file__).resolve()),str(args.corpus),str(args.output),str(args.lib),'--score']
    t=time.perf_counter();subprocess.run(cmd,check=True,env=env)
    store(args.output/'scoring_cost.json',dict(seconds=time.perf_counter()-t))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('corpus',type=Path);ap.add_argument('output',type=Path);ap.add_argument('lib',type=Path)
    ap.add_argument('--worker',action='store_true');ap.add_argument('--score',action='store_true');ap.add_argument('--arm',choices=ARMS);ap.add_argument('--seed',type=int)
    args=ap.parse_args()
    if args.worker: print(json.dumps(worker(args),allow_nan=False))
    elif args.score: held_scores(args)
    else: run(args)
