"""Original LoopedWSP runner. Inputs and generated answers stay in memory."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import sys
import time
import warnings
from sources import TASKS, HERE, DATA_FILE, sha256, checked

import numpy as np

PILOT = '1bfbaaa8631c8f2e5e85f99f0ade7bf87c2f0e73da69ab74f88108fb55f34365'


class BudgetError(Exception):
    pass


def timeout(*_):
    raise BudgetError()


def file_sha(path):
    return sha256(path.read_bytes())


def load_runner(root):
    pins = json.loads((HERE.parent/'looped/pins.json').read_text())
    assert pins['commit']=='faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd'
    for file, value in pins['sha256'].items():
        assert file_sha(root/file) == value, file
    spec = importlib.util.spec_from_file_location('looped_official',root/'weights/run.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def score(name, guess, answer, official):
    literal = guess == answer
    folded = ' '.join(guess.split()).casefold() == ' '.join(answer.split()).casefold()
    task_metric = literal if name in TASKS[:2] else official(guess, answer)
    return dict(literal=literal, folded=folded, metric=task_metric,
        category=('literal' if literal else 'official_format' if task_metric else
                  'layout_only' if folded else 'mismatch'))


def token_shape(mod, net, tokens):
    c = net['cfg']
    return dict(tokens=len(tokens), loops=mod.loops(c['loops'],len(tokens),len(tokens)),
                context=c['max_tokens'])


def predict(mod, net, name, prompt, cpu):
    io = net['cfg']['io']
    row = {}
    start = time.process_time()
    wall = time.monotonic()
    output = None
    signal.setitimer(signal.ITIMER_PROF,cpu)
    try:
        # No changes to activations, decoding, weights, or loop count.
        with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
            tokens = mod.prompt(name,io,prompt)
            row.update(token_shape(mod, net, tokens))
            ids = mod.generate(net,tokens)
            output = mod.answer(name,io,ids)
            row.update(generated=len(ids), generated_chars=len(output), cap=len(ids)==net['cfg']['max_new'],
                       digest=sha256(json.dumps([ids,output], ensure_ascii=False).encode()))
    except BudgetError:
        row.update(category='timeout')
    except FloatingPointError:
        row.update(category='nonfinite')
    except (ValueError, IndexError, MemoryError, KeyError, OverflowError) as exc:
        row.update(category='context' if row.get('tokens',0)>net['cfg']['max_tokens']
                   else 'exception', exception=type(exc).__name__)
    finally:
        signal.setitimer(signal.ITIMER_PROF,0.)
    row.update(cpu_ms=round((time.process_time()-start)*1000,2),
               elapsed_ms=round((time.monotonic()-wall)*1000,2))
    return row, output


def summarize(rows):
    s = dict(n=len(rows),completed=sum('metric' in r for r in rows))
    for key in ('literal','folded','metric','cap'):
        s[key]=sum(bool(r.get(key)) for r in rows)
    s.update(categories={k:sum(r['category']==k for r in rows)
                          for k in sorted(set(r['category'] for r in rows))},
             cpu_s=round(sum(r['cpu_ms'] for r in rows)/1000,3),
             max_tokens=max(r.get('tokens',0) for r in rows),
             max_loops=max(r.get('loops',0) for r in rows))
    deterministic = [{k:v for k,v in r.items() if k not in ('cpu_ms','elapsed_ms')} for r in rows]
    s['rows_sha256'] = sha256(json.dumps(deterministic, sort_keys=True).encode())
    return s


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--data-root',type=Path)
    parser.add_argument('--extension',type=Path)
    args=parser.parse_args()
    assert file_sha(HERE/'PILOT.md') == PILOT
    if args.extension:
        plan=json.loads(args.extension.read_text())
        phase=plan['phase']
        counts=plan['ranges']
        assert all(t in TASKS and 2 <= r[0] < r[1] and r[2] > 0 for t,r in counts.items())
    else:
        phase='pilot'
        counts={t:[0,2,240] for t in TASKS}
    signal.signal(signal.SIGPROF,timeout)
    mod=load_runner(args.root)
    dataset,official=checked(args.data_root)
    summary={}
    pins = {f:file_sha(HERE/f) for f in ('sources.py','sources.json','PILOT.md',
                                            'evaluate.py','../looped/pins.json')}
    if args.extension:
        pins[args.extension.name]=file_sha(args.extension)
    stamp=dict(phase=phase,pins=pins,python=sys.version.split()[0],numpy=np.__version__)
    print(json.dumps(stamp),flush=True)
    for task,(a,b,cpu) in counts.items():
        assert b <= len(dataset[task])
        net=mod.load(task)
        rows=[]
        for i in range(a,b):
            data=dataset[task][i]
            row,out=predict(mod,net,task,data['input'],cpu)
            if out is not None:
                row.update(score(task,out,data['target'],official))
            row.update(i=i)
            rows.append(row)
            print(json.dumps(dict(task=task,**row),separators=(',',':')),flush=True)
        summary[task]=summarize(rows)
        del net
    print(json.dumps(dict(summary=summary,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True)


if __name__=='__main__':
    main()
