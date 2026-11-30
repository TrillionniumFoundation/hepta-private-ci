"""Train the original matched Transformer on the same one-thread CPU as the direct boundary compiler."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np
import torch


def atomic(out,obj):
    temp=out.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n');temp.replace(out)


def cpu_s():
    r=resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime+r.ru_stime


def main(legacy,bytes_dir,original,out,seed):
    start=time.perf_counter();proc_start=cpu_s()
    sys.path.insert(0,str(legacy/'scale'))
    from data import Stream
    from scale_model import model_for,update,score
    from run import optimize,parameter_receipt
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    out.mkdir(parents=True,exist_ok=True)
    orig=json.loads(original.read_bytes());record=orig['arms']['transformer-'+str(seed)]
    trainraw=(bytes_dir/'train.bin').read_bytes();valraw=(bytes_dir/'validation.bin').read_bytes()
    def digest(x):return hashlib.sha256(x).hexdigest()
    assert digest(trainraw)==orig['partitions']['train']['canonical_sha256']
    assert digest(valraw)==orig['partitions']['validation']['canonical_sha256']
    def as_windows(x):return torch.from_numpy(np.frombuffer(x,dtype='u1').copy()).unfold(0,22,21)
    train=as_windows(trainraw);valid=as_windows(valraw)
    idx=torch.linspace(0,len(valid)-1,512).round().long()
    assert digest(idx.numpy().astype('<i8').tobytes())==orig['panel_ids']['validation']['ids_sha256']
    validation=valid[idx].contiguous()
    assert digest(validation.numpy().tobytes())==orig['panel_ids']['validation']['data_sha256']
    device=torch.device('cpu');stops=[256,1024,3121,6242,12483,24966]
    stream=Stream(len(train),seed,stops,device)
    for k in stops:assert stream.digest(k)==record['points'][str(k)]['index_sha256']
    torch.manual_seed(seed)
    net=model_for('transformer',json.loads((legacy/'tables.json').read_bytes()))
    optimizer=optimize(net,device);initial=parameter_receipt(net)[0]
    assert sum(p.numel() for p in net.parameters())==record['parameters']
    report_path=out/f'cpu-transformer-{seed}.json';state_path=out/f'resume-{seed}.pt'
    n=0;opt_time=0.;opt_cpu=0.;overhead=0.;score_time=0.;past=0.;points={}
    if state_path.exists():
        saved=torch.load(state_path,weights_only=True,map_location='cpu',mmap=True)
        assert saved['seed']==seed and saved['digest']==stream.digest(saved['n'])
        net.load_state_dict(saved['net']);optimizer.load_state_dict(saved['opt']);torch.set_rng_state(saved['rng'])
        n=saved['n'];opt_time=saved['opt_time'];opt_cpu=saved['opt_cpu'];overhead=saved['overhead'];score_time=saved['score_time'];past=saved['elapsed'];points=saved['points']
        del saved
        if report_path.is_file():
            last=json.loads(report_path.read_bytes())
            if last['step']==n and not last['terminal']:
                past=max(past,last['elapsed_wall_s'])
                overhead=max(overhead,last['checkpoint_write_seconds'])
    initial_step=n
    setup=time.perf_counter()-start
    def snapshot(terminal=False):
        nonlocal overhead
        tick=time.perf_counter();elapsed=past+time.perf_counter()-start
        if not terminal:
            temporary=state_path.with_suffix('.writing')
            torch.save(dict(seed=seed,n=n,digest=stream.digest(n),net=net.state_dict(),opt=optimizer.state_dict(),rng=torch.get_rng_state(),
                            opt_time=opt_time,opt_cpu=opt_cpu,overhead=overhead,score_time=score_time,elapsed=elapsed,points=points),temporary)
            temporary.replace(state_path)
        overhead+=time.perf_counter()-tick
        obj=dict(seed=seed,torch=torch.__version__,device='Intel Xeon Platinum 8573C; torch CPU FP32',threads=torch.get_num_threads(),step=n,
            terminal=terminal,parameters=record['parameters'],initial_sha256=initial,old_t4_initial_sha256=record['training_metadata']['initial_sha256'],
            same_initial_as_t4=initial==record['training_metadata']['initial_sha256'],setup_seconds=setup,fit_wall_seconds=opt_time,
            fit_process_cpu_seconds=opt_cpu,scoring_seconds=score_time,checkpoint_write_seconds=overhead,elapsed_wall_s=past+time.perf_counter()-start,
            invocation_process_cpu_s=cpu_s()-proc_start,points=points)
        atomic(report_path,obj)
    snapstart=time.perf_counter()
    snapshot()
    for stop in stops:
        if n>=stop:continue
        net.train()
        while n<stop:
            tick=time.perf_counter();ct=cpu_s()
            batch=train[stream.tensor[n]].long()
            loss,norm=update(net,optimizer,batch,device)
            opt_cpu+=cpu_s()-ct;opt_time+=time.perf_counter()-tick;n+=1
            if n in (1,8,32) or n%128==0:
                print(seed,n,float(loss),round(opt_time,3),flush=True)
            if n%256==0 and n!=stop:snapshot()
            if n-initial_step>=384 and n!=stop:
                if n%256!=0:snapshot()
                return
        ts=time.perf_counter();v=score(net,validation,device)
        score_time+=time.perf_counter()-ts
        points[str(stop)]=dict(validation_bpb=v['bpb'],array_sha256=v['array_sha256'],exposures=stop*32*21,
            stream_sha256=stream.digest(stop),fit_wall_s=opt_time,fit_process_cpu_s=opt_cpu,elapsed_to_scored_s=past+time.perf_counter()-start)
        if v['bpb']<=2.35 or stop==stops[-1]:
            model_file=out/f'deployment-{seed}.pt';torch.save(net.state_dict(),model_file)
            fresh=model_for('transformer',json.loads((legacy/'tables.json').read_bytes()))
            fresh.load_state_dict(torch.load(model_file,weights_only=True,map_location='cpu'))
            check=score(fresh,validation,device)
            assert check['array_sha256']==v['array_sha256']
            points[str(stop)]['deployment_sha256']=digest(model_file.read_bytes())
            snapshot(True);return
        snapshot()
        if n-initial_step>=384:return


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for name in ['legacy','bytes_dir','original','out']:a.add_argument(name,type=Path)
    a.add_argument('seed',type=int);main(**vars(a.parse_args()))

