"""Train a serial, cold-worker comparison and replay every held-out prediction."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import random
import resource
import subprocess
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
ARCHIVE = '1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'
SEEDS = (7193, 7529, 7901)
BUDGET = {'direct': (0,1,2,3), 'ste': (0,1,5,10,25,50,80)}


def write_json(path, obj):
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')
    temp.replace(path)


def labels(archive, split):
    import numpy as np
    from sklearn.model_selection import train_test_split
    with zipfile.ZipFile(archive) as f:
        whole = np.loadtxt(io.BytesIO(f.read('pendigits.tra')), delimiter=',')
        if split == 'test':
            validation = np.loadtxt(io.BytesIO(f.read('pendigits.tes')), delimiter=',')
            train = whole
        else:
            fit, hold = train_test_split(np.arange(len(whole)), test_size=.2, stratify=whole[:,-1], random_state=512)
            train, validation = whole[fit], whole[hold]
    return train[:,:-1], train[:,-1].astype(int), validation[:,:-1], validation[:,-1].astype(int)


def worker(args):
    import numpy as np
    import model
    source = args.archive.read_bytes()
    if hashlib.sha256(source).hexdigest() != ARCHIVE:
        raise ValueError('Unrecognized UCI archive')
    prepare = time.perf_counter()
    x_raw, y, xv_raw, yv = labels(args.archive, args.split)
    mean, scale = x_raw.mean(0), x_raw.std(0)
    x, xv = model.normalized(x_raw,mean,scale), model.normalized(xv_raw,mean,scale)
    target = np.eye(10)[y]
    t = model.lookup(args.representation)
    w1, w2 = model.initialize(args.seed)
    initial = (w1.copy(), w2.copy())
    adam = model.Adam((w1,w2)) if args.method == 'ste' else None
    order = np.random.default_rng(args.seed+90001)
    start = time.perf_counter()
    start_cpu = time.process_time()
    excluded_eval = excluded_cpu = 0.
    records = []
    previous = None
    for epoch in range(args.budget+1):
        if epoch:
            if args.method == 'direct':
                model.direct_sweep(x,target,w1,w2,t,head,order)
            else:
                gradients = model.ste_gradients(x,target,w2,t,cache,head)
                adam.update((w1,w2),gradients)
        cache = model.forward(x,w1,w2,t)
        head = model.ridge(cache[-1], target)
        if args.split == 'dev' and epoch in BUDGET[args.method] or args.split == 'test' and epoch == args.budget:
            stamp, cpu = time.perf_counter(), time.process_time()
            scores = cache[-1] @ head[0] + head[1]
            objective = (np.square(scores-target).sum()+np.square(head[0]).sum())/len(x)
            if previous is not None and args.method == 'direct':
                assert objective <= previous + 1e-10
            previous = objective
            out = model.forward(xv,w1,w2,t)[-1] @ head[0] + head[1]
            pred = np.argmax(out, axis=1)
            records.append(dict(epoch=epoch,train_objective=float(objective),
                                train_correct=int((scores.argmax(1)==y).sum()),eval_correct=int((pred==yv).sum()),
                                fit_wall_seconds=stamp-start-excluded_eval,
                                fit_cpu_seconds=cpu-start_cpu-excluded_cpu))
            excluded_eval += time.perf_counter()-stamp
            excluded_cpu += time.process_time()-cpu
    name = f'{args.seed}-{args.representation}-{args.method}'
    changed = {
        f'layer{i}.{name}': int(np.count_nonzero((w != ini)[slice(None,-1) if name == "weight" else -1]))
        for i,(w,ini) in enumerate(zip((w1,w2), initial),1) for name in ('weight','bias')
    }
    result = dict(seed=args.seed,representation=args.representation,method=args.method,split=args.split,
                  train_n=len(x),validation_n=len(xv),epochs=args.budget,checkpoints=records,
                  setup_seconds=start-prepare,peak_worker_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  changed_since_initial=changed)
    if args.split == 'test':
        cm = np.bincount(10*yv+pred,minlength=100).reshape(10,10)
        result['test_confusion'] = cm.tolist()
        result['test_prediction_sha256_i8'] = hashlib.sha256(pred.astype('i1').tobytes()).hexdigest()
        state_path = args.output / 'states' / (name + '.npz')
        state_path.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(state_path,w1=w1,w2=w2,coef=head[0],intercept=head[1],mean=mean,scale=scale,
                            lookup_cuts=t.cuts,lookup_centers=t.centers,lookup_values=t.values)
        result['state_sha256'] = hashlib.sha256(state_path.read_bytes()).hexdigest()
    output = args.output / 'runs' / (args.split+'-'+name+'.json')
    output.parent.mkdir(parents=True,exist_ok=True)
    write_json(output,result)


def replay(args):
    import numpy as np
    import model
    if hashlib.sha256(args.archive.read_bytes()).hexdigest()!=ARCHIVE:
        raise ValueError('Archive hash')
    _, _, x, y = labels(args.archive, 'test')
    checked = 0
    for path in sorted((args.output/'runs').glob('test-*.json')):
        d = json.loads(path.read_bytes())
        key = f"{d['seed']}-{d['representation']}-{d['method']}"
        state = args.output / 'states' / (key + '.npz')
        assert hashlib.sha256(state.read_bytes()).hexdigest()==d['state_sha256']
        with np.load(state,allow_pickle=False) as s:
            t=model.Lookup(s['lookup_cuts'],s['lookup_centers'],s['lookup_values'])
            t_expected=model.lookup(d['representation'])
            assert (t.values==t_expected.values).all() and (t.cuts==t_expected.cuts).all()
            xn=model.normalized(x,s['mean'],s['scale'])
            hidden=model.forward(xn,s['w1'],s['w2'],t)[-1]
            pred=(hidden@s['coef']+s['intercept']).argmax(1)
            assert hashlib.sha256(pred.astype('i1').tobytes()).hexdigest()==d['test_prediction_sha256_i8']
            assert np.bincount(10*y+pred,minlength=100).reshape(10,10).tolist()==d['test_confusion']
        checked += 1
    assert checked==12
    print(json.dumps(dict(states_checked=checked,individual_predictions_replayed=checked*len(y))))


def orchestrate(args):
    args.output.mkdir(parents=True,exist_ok=True)
    source_files = {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [HERE/'PROTOCOL.md', HERE/'train.py', HERE/'model.py', HERE/'verify.py']}
    report=dict(archive_sha256=ARCHIVE, source_sha256=source_files, platform=platform.platform(),
                python=platform.python_version(),blas_threads=1,clock='serial local CPU workers',runs=[])
    budgets={}
    env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
    for split in ('dev','test'):
        combinations=[(seed,rep,method) for seed in SEEDS for rep in ('native','plain') for method in ('direct','ste')]
        random.Random(128811 if split=='dev' else 993022).shuffle(combinations)
        for seed,rep,method in combinations:
            key=f'{seed}-{rep}-{method}'
            budget=max(BUDGET[method]) if split=='dev' else budgets[key]
            cmd=[sys.executable,str(Path(__file__).resolve()),str(args.archive),str(args.output),'--worker',
                 '--split',split,'--seed',str(seed),'--representation',rep,'--method',method,'--budget',str(budget)]
            begin=time.perf_counter()
            previous=resource.getrusage(resource.RUSAGE_CHILDREN)
            subprocess.run(cmd,check=True,env=env)
            usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            wall=time.perf_counter()-begin
            record=json.loads((args.output/'runs'/(split+'-'+key+'.json')).read_text())
            rec=dict(split=split,key=key,worker_wall_seconds=wall,
                     worker_cpu_seconds=usage.ru_utime+usage.ru_stime-previous.ru_utime-previous.ru_stime,
                     peak_worker_rss_kib=record['peak_worker_rss_kib'])
            if split=='dev':
                chosen=max(record['checkpoints'],key=lambda z:(z['eval_correct'],-z['epoch']))
                budgets[key]=chosen['epoch']
            else:
                chosen=record['checkpoints'][0]
            rec.update(selected_epoch=chosen['epoch'],eval_correct=chosen['eval_correct'],eval_n=record['validation_n'],
                       fit_wall_seconds=chosen['fit_wall_seconds'],fit_cpu_seconds=chosen['fit_cpu_seconds'],
                       changed_since_initial=record['changed_since_initial'])
            report['runs'].append(rec)
            write_json(args.output/'results.json',report)
            print(split,key,chosen['epoch'],chosen['eval_correct'],round(wall,2),flush=True)
    replay(args)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--worker',action='store_true')
    parser.add_argument('--replay',action='store_true')
    parser.add_argument('--split',choices=('dev','test'))
    parser.add_argument('--seed',type=int)
    parser.add_argument('--representation',choices=('native','plain'))
    parser.add_argument('--method',choices=('direct','ste'))
    parser.add_argument('--budget',type=int)
    a=parser.parse_args()
    if a.worker:
        worker(a)
    elif a.replay:
        replay(a)
    else:
        orchestrate(a)
