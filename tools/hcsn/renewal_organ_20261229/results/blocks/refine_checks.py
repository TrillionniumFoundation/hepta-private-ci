"""Paired TRAIN checks. No gold data reach the candidate generator."""
from pathlib import Path
from collections import Counter
import json,math,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_metric import TYPES,group_rows,visit,pair,check
from world_bind import infer,direct,read
from world_refine import possible,propose
from safegrid import safegrid,safeplane
import safegrid_hia
ARMS=('raw','safe','snap','loose','anchor','unit')
METRICS=('joint','half','clear')
def run(root,deps):
    seq=[w for k in TYPES for w in group_rows(root,k,'train')]
    g=read(HERE/'role_direct.json')
    totals=Counter()
    metrics={k:{w:Counter()for w in METRICS}for k in ARMS}
    effects={k:{w:[]for w in METRICS}for k in ARMS}
    checks={a:Counter()for a in ARMS}
    with safegrid_hia.native(deps)as(info,gate):
        for w in seq:
            effect={a:Counter()for a in ARMS}
            for step in w['steps']:
                r=step['rows'][0];y=step['gold']
                pt=y['point']
                ok=max(abs(pt[1]-.1),abs(pt[0]-round(6*pt[0])/6),abs(pt[2]-round(6*pt[2])/6))<=1e-6
                totals.update(actions=1,grid_goal=int(ok),active=int(possible(r)),
                    unsupported=int(possible(r)and not ok),skipped_grid=int(not possible(r)and ok))
                if not possible(r):continue
                for row in step['rows']:
                    totals['n']+=1
                    cmd=infer(row,g)
                    before=direct(cmd);ref=visit(row,y,before)
                    totals.update({'before_'+s:ref[s]for s in METRICS})
                    for a in ARMS:
                        new,_=propose(row,cmd,a)
                        cur=visit(row,y,new)
                        compat=(safegrid(before,new),safeplane(before,new))
                        check(gate(before,new)==compat,'native')
                        checks[a].update(changes=int(before!=new),unsafe=int(not compat[0]),unsafe_plane=int(not compat[1]),
                          collision=cur['collision'],closer=int(cur['target_l2']<ref['target_l2']),further=int(cur['target_l2']>ref['target_l2']))
                        for m in METRICS:
                            v=cur[m];u=ref[m]
                            effect[a][m]+=v-u
                            metrics[a][m].update(won=int(v>u),lost=int(v<u),both=v*u)
            if w['group']=='MNIST':
                for a in ARMS:
                    for m in METRICS:effects[a][m].append(effect[a][m])
        result={}
        for a in ARMS:
            result[a]=dict(details=dict(checks[a]),pairs={m:pair(effects[a][m],metrics[a][m])for m in METRICS})
        check(not totals['unsupported'],'grid assumption')
        for a in ('safe','anchor','unit'):
            check(not checks[a]['unsafe']and not any(metrics[a][m]['lost']for m in METRICS),'conditional retention')
        return dict(domain=totals,compiler=info,results=result)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
