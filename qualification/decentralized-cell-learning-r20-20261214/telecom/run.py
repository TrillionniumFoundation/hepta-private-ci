"""Frozen entry point. Uses tool results only while the student is running."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
from time import monotonic
import numpy as np
from world import Suite, ACTIONS, READS, project, observe, act
from learn import build, atoms, encode

def policy(w,goal,keys,head,adaptive,limit=12):
    called = []
    queries = 0
    while len(called)<limit:
        if not called or adaptive:
            x = encode(keys, atoms(goal, observe(w)))
            queries += len(READS)+2
            values = x@head
        i = int(values.argmax())
        if values[i]<0.5:
            break
        name = ACTIONS[i]
        act(w,name)
        called.append(name)
        values[i] = -np.inf
        if adaptive:
            head = head.copy()
            head[:,i] = 0
    return called,queries

def fixed(w):
    seq = [k for k in ACTIONS if k not in ('toggle_data_saver_mode','toggle_wifi_calling')]
    for a in seq:
        act(w,a)
    return seq,0

def reference(s,k):
    gold = s.tasks[k]['evaluation_criteria']['actions']
    return [project(a['name'],a['arguments']) for a in gold]

def evaluate(s,keys,heads,groups,output,extensions=None):
    stats = defaultdict(lambda:defaultdict(Counter))
    for split in groups:
        outcomes = {}
        for i,k in enumerate(s.groups[split]):
            goal = s.goal(k)
            ref = reference(s,k)
            ok = None not in ref
            gold = set(ref)-{None}
            results = {}
            for label in ['none','reference','fixed',*heads,*(['feedback'] if heads else []),*(extensions or {})]:
                w = s.reset(k)
                if label == 'reference':
                    seq,n = [a for a in ref if a],0
                    for a in seq:
                        act(w,a)
                elif label=='none':
                    seq,n = [],0
                elif label=='fixed':
                    seq,n = fixed(w)
                elif extensions and label in extensions:
                    seq,n = extensions[label](w,goal)
                else:
                    adaptive = label=='feedback'
                    seq,n = policy(w,goal,keys,heads['win' if adaptive else label],adaptive)
                assert label=='reference' or (len(seq)<=12 and len(seq)==len(set(seq)))
                done = int(s.score(w,k))
                same = int(ok and gold==set(seq))
                extra = len(set(seq)-gold)
                miss = len(gold-set(seq))
                results[label]=[done, len(seq), extra, miss, same, n]
                for group in ['all',goal[0],'covered' if ok else 'outside']:
                    stats[split+'/'+group][label].update(dict(total=1,success=done,actions=len(seq),
                       extra=extra,miss=miss,exact=same,reads=n,clean=int(done and extra==0),
                       exact_and_success=same*done))
            outcomes[hashlib.sha256(k.encode()).hexdigest()]=results
        print(split, {k:v['success'] for k,v in stats[split+'/all'].items()},flush=True)
        if output:
            (output/(split+'.json')).write_text(json.dumps(outcomes,sort_keys=True))
    return stats

from collections import Counter
if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('output',type=Path)
    a = p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    s = Suite(a.repo)
    keys,heads,info = build(s)
    print(info,flush=True)
    out = dict(fit=info,scores=evaluate(s,keys,heads,['test','extra'],a.output))
    (a.output/'result.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
