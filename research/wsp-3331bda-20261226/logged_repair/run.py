"""Seal every proposal before scoring. Only public aggregate receipts leave stdout."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

import sim as env
from sim import require,pack,sha

HERE=Path(__file__).resolve().parent
DEV,SEED,BOOT=730610017,906419803751,468112369
N=16
TRIALS=500
WORKERS=2
METHODS=('original','direct','adapter','forced','strict','no_reward','rotated',
         'no_last','no_emission','no_belief','bp_raw','bp_warm','bp_sign',
         'parity','safe','safe_decoder')
STATS=['J','mean','CVaR95','calls','success','submitted','fee']
NAMES=('clean','actuator','sensor','both','physics','physics_actuator',
       'physics_sensor','physics_both')
SCRIPTS=('PROTOCOL.md','QUOTIENT.md','editor.py','sim.py','run.py')

def logs(root,block,case,purpose,n):
    return [env.play(e,env.BASE)[0] for e in env.episodes(root,block,case,purpose,n)]

def anonymous_packet(root,block,case):
    packet=dict(policy=env.VISIBLE,source=logs(root,block,case,0,100),
                target=logs(root,block,case,1,20))
    return pack(packet)

def worker(raw):
    args=[sys.executable,'-I','-B',str(HERE/'editor.py')]
    proc=subprocess.run(args,input=raw,stdout=subprocess.PIPE,check=True,
                        env={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')})
    return json.loads(proc.stdout)

def solve(task):
    root,block,case=task
    raw=anonymous_packet(root,block,case)
    proposal=worker(raw)
    require(set(proposal['plans'])==set(METHODS),'arm registry')
    require(max(proposal['residual'])<1.e-6,'BP convergence')
    return (block,case,sha(raw),proposal)

def seal(root,blocks):
    start=time.monotonic()
    tasks=[(root,i,j) for i in range(blocks) for j in range(8)]
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        runs=list(pool.map(solve,tasks))
    require(len(set(row[2] for row in runs))==len(runs),'independent log packets')
    receipt=dict(root=root,blocks=blocks,source=100,target=20,holdout=TRIALS,
                 programs={f:sha((HERE/f).read_bytes()) for f in SCRIPTS},
                 policy=env.PIN,visible=sha(pack(env.VISIBLE)),sources=sha(env.PINS.read_bytes()),
                 proposals=sha(pack(runs)),editor_received_scenarios=False,
                 simulator_calls_by_editor=0,labels_before_freeze='success_and_payoff_of_logged_actions_only',
                 max_bp_residual=np.max([z[-1]['residual'] for z in runs],axis=0).tolist())
    print('proposal seconds',round(time.monotonic()-start,3),file=sys.stderr)
    return receipt,runs

@lru_cache(maxsize=40)
def materialize(blob):
    return env.patch(json.loads(blob))

def instantiate(proposals):
    actors={}
    changes={}
    for name in METHODS:
        spec=proposals['plans'][name]
        if name in ('adapter','safe_decoder'):
            require(spec['emission']==spec['last'],'adapter code')
            code=(2*spec['emission']+spec['terminal'] if name=='adapter' else 4*spec['terminal'])
            actors[name]=(env.BASE,code)
            changes[name]=[0.,0.,0.]
        else:
            actor,rec=materialize(pack(spec))
            actors[name]=(actor,0)
            changes[name]=[rec['network'],rec['table'],rec['norm']]
    return actors,changes

def off_policy(root,block,case,actor):
    options=[]
    logged=[]
    actual=[]
    missing=0
    multiple=0
    for ep in env.episodes(root,block,case,1,20):
        ref=env.play(ep,env.BASE)[0]
        poss,unknown=env.possibilities(ep[0],ref,actor)
        missing+=int(unknown)
        multiple+=int(len(poss)>1)
        options.append(poss)
        after=env.play(ep,actor)[0]
        require((after['return'],len(after['actions'])) in poss,'counterfactual completion')
        actual.append(env.returns(after))
        logged.append(env.returns(ref))
    lo,hi=env.range20(options)
    base=env.metric(logged)[0]
    true=env.metric(actual)[0]
    require(lo-1.e-11<=true<=hi+1.e-11,'completion bounds')
    return [missing,multiple,lo-base,hi-base,true-base]

def same_execution(a,b):
    return a['actions']==b['actions'] and a['return']==b['return'] and a['success']==b['success']

def clean_equivalence(rec,clean,case):
    path=list(clean['actions'])
    if case%2 and path[-1] in (4,5):
        path[-1]=9-path[-1]
    return rec['actions']==path and rec['return']==clean['return']

def evaluate(task):
    root,block,case,plan=task
    t0=time.process_time()
    actors,changes=instantiate(plan)
    interval=off_policy(root,block,case,actors['direct'][0])
    ts=time.process_time()
    results={name:[] for name in (*METHODS,'clean_reference')}
    mismatches=Counter()
    tests=Counter()
    for ep in env.episodes(root,block,case,2,TRIALS):
        # Cached only for identical, fully reloaded weights and equal adapters.
        trials={}
        runs={}
        for name,(actor,code) in actors.items():
            key=id(actor),code
            if key not in trials:
                trials[key]=env.play(ep,actor,code)[0]
            runs[name]=trials[key]
            results[name].append(env.returns(runs[name]))
        clean=env.play(ep,env.BASE,clean=True)[0]
        results['clean_reference'].append(env.returns(clean))
        for name,ref in [('direct','adapter'),('safe','safe_decoder')]:
            tests[name]+=1
            mismatches[name]+=int(not same_execution(runs[name],runs[ref]))
        if plan['primary']==case%4:
            tests['recognized']+=1
            mismatches['recognized']+=int(not clean_equivalence(runs['direct'],clean,case))
        if plan['plans']['safe_decoder']['terminal']:
            a,b=runs['original'],runs['safe_decoder']
            require(a['actions'][:-1]==b['actions'][:-1] and
                    (a['actions'][-1]==b['actions'][-1]==0 or a['success']+b['success']==1),
                    'terminal reversal')
    metrics={k:env.metric(v) for k,v in results.items()}
    return dict(case=case,block=block,metrics=metrics,interval=interval,
                mismatch=dict(mismatches),checked=dict(tests),
                changes=changes,cpu=[ts-t0,time.process_time()-ts],plan=plan)

def compact(rows):
    return {name:np.mean([v['metrics'][name] for v in rows],axis=0).tolist()
            for name in (*METHODS,'clean_reference')}

def delta(rows,first,second):
    return np.array([v['metrics'][first][0]-v['metrics'][second][0] for v in rows])

def summarize(report,rows):
    n=report['blocks']
    require([(v['block'],v['case']) for v in rows]==[(i,j) for i in range(n) for j in range(8)],'order')
    boot=np.random.default_rng(BOOT).integers(0,n,size=(4096,n))
    total=compact(rows)
    paired={}
    for name in (*METHODS,'clean_reference'):
        d=delta(rows,'direct',name)
        boots=d.reshape(n,8).mean(1)[boot].mean(1)
        paired[name]=dict(delta=float(d.mean()),interval=np.quantile(boots,[.025,.975]).tolist(),
                          wins=int(sum(d>1.e-12)),losses=int(sum(d< -1.e-12)))
    shifts={}
    for j,title in enumerate(NAMES):
        group=[v for v in rows if v['case']==j]
        s=compact(group)
        shifts[title]=dict(J={k:a[0] for k,a in s.items()},original=s['original'],
                           direct=s['direct'],recognitions={})
        for name in ('direct','forced','strict','parity','safe','bp_sign'):
            plans=[v['plan']['plans'][name] for v in group]
            idx=[2*p['emission']+p['terminal'] for p in plans]
            shifts[title]['recognitions'][name]=np.bincount(idx,minlength=4).tolist()
    q=np.array([row['interval'] for row in rows])
    mask=q[:,2]>1.e-11
    d=delta(rows,'direct','original')
    changes={}
    for name in METHODS:
        vals=np.array([v['changes'][name] for v in rows])
        changes[name]=dict(mean=vals.mean(0).tolist(),max=vals.max(0).tolist(),
                           nonzero=int(np.count_nonzero(vals[:,:2].sum(1))))
    counters=lambda k:dict(sum((Counter(v[k]) for v in rows),Counter()))
    mismatches={k:sum(v['mismatch'].get(k,0) for v in rows) for k in counters('checked')}
    return dict(sealed=report,scored=len(rows),episodes=len(rows)*TRIALS,metrics=STATS,means=total,
                paired=paired,shifts=shifts,checks=counters('checked'),mismatches=mismatches,
                changes=changes,source_rejections=sum(not v['plan']['source_ok'] for v in rows),
                unsubmitted_logs=sum(20-v['plan']['committed'] for v in rows),
                off_policy=dict(unknown_events=int(q[:,0].sum()),multiple=int(q[:,1].sum()),
                   nonpoint=int(sum(q[:,3]-q[:,2]>1.e-11)),mean_gain_lo_hi_actual=q[:,2:].mean(0).tolist(),
                   positive_low=int(mask.sum()),positive_low_holdout_loss=int(sum(mask & (d< -1.e-11))),
                   max_width=float(np.max(q[:,3]-q[:,2]))),
                cpu_replay_and_heldout=np.sum([v['cpu'] for v in rows],axis=0).tolist())

def main(mode):
    require(mode in ('dev','seal','score'),'mode')
    root,n=(DEV,1) if mode=='dev' else (SEED,N)
    report,runs=seal(root,n)
    if mode=='seal':
        return report
    if mode=='score':
        require(report==json.loads((HERE/'seal.json').read_bytes()),'changed proposal or program')
    tasks=[(root,i,j,p) for i,j,_,p in runs]
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        rows=list(pool.map(evaluate,tasks))
    return summarize(report,rows)

if __name__=='__main__':
    require(__debug__ and len(sys.argv)==2,'arguments')
    print(json.dumps(main(sys.argv[1]),ensure_ascii=False,allow_nan=False,indent=2,sort_keys=True))
