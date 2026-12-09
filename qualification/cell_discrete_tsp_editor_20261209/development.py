"""Use only the public development salt. Training results never take a confirmation input."""
from fractions import Fraction as F
import gzip
import platform
import time
from task import Graph, apply, draw, plain, sha, solve

DEV='hepta-tsp-public-development-1'
def run():
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    graphs=[Graph(DEV,'dev',i) for i in range(24)]
    results=[];ledger=[]
    def trial(i,q,mode,param,gate):
        k=['dev',i,'dispatch'];v=solve(graphs[i],q,mode,param,gate,k)
        # All scheduled stages are executed and charged, even when configurations coincide.
        ledger.append([i,q,mode,param,gate,v['L'],v['cost'],v['elapsed_ns'],sha(v['tour']),v['events']])
        return F(v['L'],graphs[i].l0)
    def rank(ids,q,mode,param,gate):
        return sum(trial(i,q,mode,param,gate) for i in ids)/len(ids)
    first=range(12)
    q_scores=[rank(first,q,'fixed',0,0) for q in range(25)]
    q=min(range(25),key=lambda k:(q_scores[k],k))
    gate_scores=[rank(first,q,'editor',12,t) for t in range(4)]
    gate=min(range(4),key=lambda k:(gate_scores[k],k))
    # Includes an ordinary static ILS and all 4 ordinary reactive operators under 3 gates.
    configs=[('fixed',0,0)]+[('reactive',p,g) for p in range(4) for g in (1,2,3)]
    ordinary_scores=[rank(first,q,*c) for c in configs]
    ordinary=configs[min(range(len(configs)),key=lambda k:(ordinary_scores[k],k))]
    snapshots=[]
    for li in range(4):
        current={'recursive':12,'ancestor':12,'ordinary_search':12}
        for gen in range(3):
            ids=range(12+4*gen,16+4*gen)
            for mode in ('recursive','ancestor','ordinary_search'):
                parent=current[mode];proposer=parent if mode=='recursive' else 12
                tapes=[draw('generation',li,gen,j) for j in range(2)]
                opts=[apply(proposer,parent,t) for t in tapes]
                if mode=='ordinary_search':
                    # Uniform two distinct non-parent choices in the same finite grid; dev scoring identical.
                    pool=[x for x in range(25) if x!=parent]
                    from task import coins
                    z=coins('ordinary',li,gen)
                    opts=[pool.pop(next(z)%len(pool)) for _ in range(2)]
                if gen:opts=[parent,*opts]
                vals=[rank(ids,q,'editor',o,1) for o in opts]
                j=min(range(len(opts)),key=lambda k:(vals[k],k))
                current[mode]=opts[j]
                results.append([li,gen,mode,parent,None if mode=='ordinary_search' else proposer,tapes,opts,[str(a) for a in vals],j,opts[j]])
        snapshots.append(current)
    frozen=dict(q=q,gate=gate,ordinary=ordinary,final=snapshots,development_salt=DEV,
                lineage_records_sha=sha(results))
    records=[dict(i=i,family=g.family,graph=g.digest,L0=g.l0,setup_ns=g.setup_ns) for i,g in enumerate(graphs)]
    assert len(ledger)==25*12+4*12+13*12+4*3*(2+3+3)*4
    return dict(ok=True,py=platform.python_version(),frozen=frozen,frozen_sha=sha(frozen),graphs=records,
                q_scores=list(map(str,q_scores)),gate_scores=list(map(str,gate_scores)),ordinary_configs=configs,
                ordinary_scores=list(map(str,ordinary_scores)),lineage=results,ledger=ledger,
                trial_count=len(ledger),logical_candidates=sum(r[6][0] for r in ledger),
                cpu_ns=time.process_time_ns()-cpu,wall_ns=time.perf_counter_ns()-start)
if __name__=='__main__':
    from pathlib import Path
    out=run();Path('tsp-development.json.gz').write_bytes(gzip.compress(plain(out),mtime=0))
    print('success',out['frozen_sha'],out['trial_count'],flush=True)
