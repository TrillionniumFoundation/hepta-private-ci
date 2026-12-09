"""One prespecified public development schedule with retained incumbents in all generations."""
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
import time
import traceback
from domain import Graph,apply,coins,enc,sha,solve,tape

DEV='hepta-two-opt-relocate-public-development-20261209-v1'
PROGRESS={}
ROLES=('self','ancestor','ordinary_search','ignored_fitness')


def run():
    start=time.monotonic();cpu=time.process_time()
    graphs=[Graph(DEV,i) for i in range(32)];events=[];ledger=[]
    PROGRESS.update(ledger=ledger,generations=events,active=None)
    def run_rank(tag,ids,q,kind,param):
        v=[]
        for i in ids:
            g=graphs[i];meter={};PROGRESS['active']=[tag,i,q,kind,param,meter]
            out=solve(g,q,kind,param,['reloc-v1','development',i],meter=meter)
            ledger.append([tag,i,q,kind,param,out['L'],out['work'],out['wall_ns'],sha(out['tour']),out['events']])
            PROGRESS['active']=None
            if len(ledger)%200==0:print('sealed_development_trajectories',len(ledger),flush=True)
            v.append(F(out['L'],g.l0))
        return sum(v)/len(v)
    primer=list(range(8))
    fixed=[('fixed',q,0) for q in range(25)]
    candidates=fixed+[(kind,10+k,0) for kind in ('pure2','pureR','vnd') for k in range(5)]
    values=[run_rank('ordinary-primer',primer,q,k,p) for k,q,p in candidates]
    best=lambda ids:min(ids,key=lambda i:(values[i],i))
    q=candidates[best(range(25))][1]
    candidates += [('ordinary',q,p) for p in range(2)]
    values += [run_rank('ordinary-primer',primer,q,'ordinary',p) for p in range(2)]
    champions={kind:candidates[best([i for i,c in enumerate(candidates) if c[0]==kind])]
               for kind in ('pure2','pureR','vnd')}
    champions['greedy']=candidates[best(list(range(10,15)))]
    champions['ordinary']=candidates[best(range(len(candidates)))]
    tips=[]
    for li in range(4):
        current={k:12 for k in ROLES}
        for generation in range(3):
            ids=list(range(8+8*generation,16+8*generation))
            raw_tapes=[tape('reloc-v1','gen',li,generation,j) for j in range(2)]
            for role in ROLES:
                parent=current[role];proposer=parent if role in ('self','ignored_fitness') else 12
                if role=='ordinary_search':
                    stream=coins('reloc-v1','uniform',li,generation)
                    pool=[v for v in range(25) if v!=parent]
                    offerings=[pool.pop(next(stream)%len(pool)) for _ in range(2)]
                else:offerings=[apply(proposer,parent,t) for t in raw_tapes]
                opts=[parent,*offerings]
                scores=[run_rank('generation',ids,q,'edit',e) for e in opts]
                # A genuine comparison retains parent on ties, including generation zero.
                select=(next(coins('reloc-v1','ignore-fitness',li,generation))%3
                        if role=='ignored_fitness' else min(range(3),key=lambda j:(scores[j],j)))
                current[role]=opts[select]
                events.append(dict(lineage=li,generation=generation,role=role,parent=parent,
                                   proposer=None if role=='ordinary_search' else proposer,tapes=raw_tapes,
                                   opts=opts,scores=list(map(str,scores)),selection=select,born=current[role]))
        tips.append(current)
    assert len(ledger)==42*8+4*3*4*3*8==1488
    assert len(events)==48
    frozen=dict(q=q,champions=champions,tips=tips,events_sha=sha(events),dev_salt=DEV)
    return dict(ok=True,frozen=frozen,frozen_sha=sha(frozen),primer=[list(s) for s in candidates],
                primer_scores=list(map(str,values)),generations=events,ledger=ledger,
                graphs=[[g.i,g.n,g.family,g.gsha,g.l0,g.setup_ns] for g in graphs],
                attempted_trajectories=len(ledger),distance_queries=sum(r[6][1] for r in ledger),
                all_counters=[sum(r[6][k] for r in ledger) for k in range(12)],
                cpu_s=time.process_time()-cpu,wall_s=time.monotonic()-start)


if __name__=='__main__':
    try:out=run()
    except BaseException:
        out=dict(ok=False,failure=traceback.format_exc(),**PROGRESS)
        if out.get('active') and 'work' in out['active'][-1]:out['active'][-1]['work']=list(out['active'][-1]['work'])
    p=Path(__file__).with_name('development.json.gz');p.write_bytes(gzip.compress(enc(out),mtime=0))
    print(json.dumps({k:v for k,v in out.items() if k in ('ok','failure','frozen','frozen_sha','attempted_trajectories','distance_queries','cpu_s','wall_s')},sort_keys=True),flush=True)
    raise SystemExit(0 if out['ok'] else 1)
