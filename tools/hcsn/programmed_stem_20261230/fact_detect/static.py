"""Post hoc fixed-schedule frontier. No changes to the main controller or panels."""
from pathlib import Path
from itertools import combinations_with_replacement,combinations
from collections import Counter
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *


def six():
    qs=probes('position')
    letters=alphabet(qs[0])
    table=[[World(w).act(q) for q in qs] for w in worlds()]
    hist=Counter()
    best=[]
    highest=-1
    for plan in combinations_with_replacement(range(6),6):
        counts=Counter()
        for row in table:
            clean=tuple(row[k] for k in plan)
            counts[clean]+=1
            for j in range(6):
                for z in letters:
                    if z!=clean[j]:counts[clean[:j]+(z,)+clean[j+1:]]+=1
        ensure(sum(counts.values())==600)
        identified=sum(v==1 for v in counts.values())
        hist[identified]+=1
        if identified>highest:
            highest=identified
            best=[]
        if identified==highest:
            best.append(plan)
    return dict(schedules=sum(hist.values()),scores=hist,maximum=highest,best=best)


def fixed(mode):
    qs=[]
    for j in (1,2,3):
        if mode=='position':
            qs.extend([('position',0,j,None)]*3)
        else:
            for x in (-1,1):
                for y in (-1,1):
                    qs.extend([('hit',0,j,(x,y))]*(1 if x<0 else 2))
            if j<=2:qs.append(('hit',0,j,(0,0)))
    codes=[[World(w).act(q) for q in qs] for w in worlds()]
    distance=min(sum(a!=b for a,b in zip(s,t)) for s,t in combinations(codes,2))
    ensure(distance>=3)
    report=Report()
    for w in worlds():
        for scenario in [{}]+[{j:r} for j,q in enumerate(qs) for r in range(len(alphabet(q))-1)]:
            m=Inducer(1)
            env=World(w)
            records=[]
            for t,q in enumerate(qs):
                z=example(q,env.act(q),scenario.get(t))
                records.append((q,z))
                m.observe(m.version,t,q,z)
            report.record(m,records,env)
    return dict(length=len(qs),distance=distance,score=report.export())


if __name__=='__main__':
    frozen=(HERE/'STATIC_LOCK.json').read_bytes()
    for name,h in json.loads(frozen)['hashes'].items():ensure(sha((HERE/name).read_bytes())==h)
    stats=dict(main=PIN,lock=sha(frozen),six=six(),position=fixed('position'),hit=fixed('hit'))
    for typ in ('position','hit'):print(typ,stats[typ]['score']['summary'])
    print(stats['six']['scores'])
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(stats,sort_keys=True,indent=1)+'\n')
