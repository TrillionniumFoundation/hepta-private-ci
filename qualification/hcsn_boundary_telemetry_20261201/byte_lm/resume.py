"""Resume one original worker, or seal all original training states, after an interrupted launch."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from experiment import SEEDS, ARMS, HERE,sha,store


def run(args):
    progress=args.output/'training_progress.json'
    meta=json.loads(progress.read_bytes())
    assert all(sha(HERE/k)==v for k,v in meta['source_hashes'].items())
    assert sha(args.lib)==meta['compiler']['library_sha256']
    assert sha(args.corpus)==meta['corpus_sha256']
    for name,digest in meta['workers'].items():
        record=args.output/'runs'/name
        assert sha(record)==digest
        for content in json.loads(record.read_bytes())['state_files'].values():
            assert sha(args.output/'states'/content['filename'])==content['sha256']
    env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    for seed,arm in meta['arm_order']:
        name=f'{seed}-{arm}.json'
        if name in meta['workers']:continue
        if args.seal:raise ValueError(f'Still unrun: {name}')
        cmd=[sys.executable,str(HERE/'experiment.py'),str(args.corpus),str(args.output),str(args.lib),'--worker','--arm',arm,'--seed',str(seed)]
        before=time.perf_counter();cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
        done=subprocess.run(cmd,check=False,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
        elapsed=time.perf_counter()-before
        if done.returncode:
            with (args.output/'recovery.jsonl').open('a') as log:
                log.write(json.dumps(dict(seed=seed,arm=arm,outcome='retry_failed',code=done.returncode,elapsed_seconds=elapsed,stderr=done.stderr[-1500:]))+'\n')
            raise RuntimeError(f'Worker exited with {done.returncode}')
        r=json.loads(done.stdout);u=resource.getrusage(resource.RUSAGE_CHILDREN)
        r.update(total_worker_wall_seconds=elapsed,total_worker_cpu_seconds=u.ru_utime+u.ru_stime-cpu.ru_utime-cpu.ru_stime)
        store(args.output/'runs'/name,r);meta['workers'][name]=sha(args.output/'runs'/name)
        store(progress,meta)
        print(json.dumps(dict(worker=name,complete=len(meta['workers']),seconds=elapsed,checkpoints=r['selected'])))
        return
    for seed in SEEDS:
        sample_ids={json.loads((args.output/'runs'/f'{seed}-{arm}.json').read_bytes())['train_index_sha256_at512'] for arm in ARMS}
        assert len(sample_ids)==1
    store(args.output/'validation_seal.json',meta)
    print('All 15 workers sealed.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('corpus','output','lib'):p.add_argument(k,type=Path)
    p.add_argument('--seal',action='store_true');run(p.parse_args())
