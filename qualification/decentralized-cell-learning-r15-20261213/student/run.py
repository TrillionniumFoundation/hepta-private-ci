"""Replay terminal pairs. Does not write the upstream public dataset."""
import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

from panel import PIN,DOMAINS,cases
from solver import (collect,merge,fit,fingerprint,canon,domain,problem,walk,plan,
                    execute,compile_solver)

HERE=Path(__file__).resolve().parent
COLS='domain,file,group,n,arm,fingerprint,expanded,calls,status,plan_sha256'.split(',')

def metrics(row):
    return F(int(row['status']!='success')), F(row['expanded']+8*row['calls'],16384)

def assess(binary,d,p,group,name,m,env):
    task=problem(p)
    exp,actions=plan(binary,m,task)
    result,calls=execute(env,task,actions)
    return dict(zip(COLS,[d,p.name,group,len(task[0]),name,fingerprint(m),exp,calls,result,
                          hashlib.sha256(repr(actions).encode()).hexdigest()],strict=True))

def learn(root,d,binary):
    rows=cases(root,d)
    env=domain(rows[0][1].parent/'domain.pddl')
    sources=[list(walk(d,i,problem(p),env)) for i,(_,p) in enumerate(rows[:4])]
    single=[fit(collect(x)) for x in sources]
    dev=[[assess(binary,d,p,'dev',i,m,env) for _,p in rows[4:8]] for i,m in enumerate(single)]
    loss=[sum(sum(metrics(x)) for x in batch) for batch in dev]
    winner=loss.index(min(loss))
    mix={}
    for n in [1,2,4,8,16,64]:
        packets=[collect(t[:n]) for t in sources]
        total=merge(packets)
        assert total==collect([event for t in sources for event in t[:n]])==merge(packets[::-1])
        mix[n]=fit(total)
    parent=single[winner]
    trial=mix[16]
    broken={}
    # Cycle the add payload within each arity without altering action labels or guard bits.
    for a,r in sorted(trial.items()):
        peers=sorted(k for k,g in trial.items() if g.n==r.n)
        nxt=peers[(peers.index(a)+1)%len(peers)]
        broken[a]=replace(r,add=trial[nxt].add)
    arms={'parent':parent,'candidate':trial,'full':mix[64],'rewired':broken,
          **{'mix'+str(4*n):mix[n] for n in [1,2,4,8]},
          **{'solo'+str(n):fit(collect(sources[winner][:n])) for n in [4,8,16,32]}}
    meta=dict(winner=winner,dev_loss_plus_cost=[str(x) for x in loss],
              signatures=[fingerprint(m) for m in single],candidate=canon(trial),
              parent=canon(parent),same_as_central=True,
              coverage={a:dict(operators=len(m),missing=sorted(set(env)-m.keys()),
                     extra_pre=sum(len(r.pre-env[k].pre) for k,r in m.items()),
                     missed_effects=sum(len((env[k].add-r.add)|(env[k].delete-r.delete)) for k,r in m.items()))
                        for a,m in arms.items() if a!='rewired'})
    return env,arms,meta

def grouped(rows):
    entries=defaultdict(dict)
    for row in rows:
        if row['group']=='stress' or row['arm'] not in ('parent','candidate'):
            continue
        key=row['domain'],int(row['group'].split('-')[1])
        entries[key].setdefault(row['file'],{})[row['arm']]=metrics(row)
    assert len(entries)==44 and sum(map(len,entries.values()))==123
    for (d,n),cases_ in sorted(entries.items()):
        def avg(arm,index):
            return str(sum(x[arm][index] for x in cases_.values())/len(cases_))
        yield [d+'-'+str(n),*[avg(a,i) for i in [0,1] for a in ['parent','candidate']]]

def summary(rows):
    out={}
    for r in rows:
        block=out.setdefault(r['arm'],dict(total=0,status=Counter(),expanded=0,calls=0,successes=Counter()))
        block['total']+=1
        block['status'][r['status']]+=1
        block['expanded']+=r['expanded']
        block['calls']+=r['calls']
        block['successes'][r['domain']]+=r['status']=='success'
    return out

def run(root,target,jobs):
    repo=['git','-C',str(root)]
    assert subprocess.check_output([*repo,'rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run([*repo,'diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    target.mkdir(exist_ok=True,parents=True)
    rows=[]
    info={}
    with tempfile.TemporaryDirectory() as tmp,ThreadPoolExecutor(jobs) as pool:
        binary=compile_solver(tmp)
        for d in DOMAINS:
            env,arms,info[d]=learn(root,d,binary)
            test=[]
            for index,(n,p) in enumerate(cases(root,d)[8:]):
                actual=len(problem(p)[0])
                if actual>32 and n>32:
                    continue
                group=d+'-'+str(n) if n<=32 else 'stress'
                test.append((p,group))
            def trial(item):
                p,group=item
                prior={}
                result=[]
                for a,m in arms.items():
                    tag=fingerprint(m)
                    if a in ('parent','candidate') or tag not in prior:
                        x=assess(binary,d,p,group,a,m,env)
                        if tag in prior:
                            assert x==dict(prior[tag],arm=a)
                        prior[tag]=x
                    result.append(dict(prior[tag],arm=a))
                return result
            for batch in pool.map(trial,test):
                rows.extend(batch)
            print(d,len(test),summary([r for r in rows if r['domain']==d])['candidate'],flush=True)
    with (target/'episodes.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=COLS,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    with (target/'paired.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('cluster_id,parent_loss,candidate_loss,parent_cost,candidate_cost'.split(','))
        w.writerows(grouped(rows))
    record=dict(pin=PIN,fit=info,registered=summary([r for r in rows if r['group']!='stress']),
                actual_object_panel=summary([r for r in rows if r['n']<=32]),
                additional=[r['file'] for r in rows if r['group']=='stress' and r['arm']=='parent'])
    (target/'results.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print(record['registered']['candidate'],flush=True)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--out',type=Path,default=HERE)
    parser.add_argument('--jobs',type=int,default=4)
    a=parser.parse_args()
    run(a.root,a.out,a.jobs)
