"""Necessary and sufficient geometric feasibility under the stated single-slot L2 rule.
This module never reads any source by itself unless invoked as TRAIN CLI.
"""
import sys,math,json
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_recompute import world,delta,validate
from world_sanity import originals
def feasibility(worlds):
    data=defaultdict(Counter)
    for w in worlds:
        if not w['complete']:continue
        a=w['actions'];b=w['initial'];z=w['terminal'];s=w['side']
        last={x['slot']:i for i,x in enumerate(a)}
        assert all(max(map(abs,q))<=16 for x in a for q in x['destination']+x['previous'])
        for tol in (1,.5):
            # Final_all keeps unit threshold, irrespective of the action criterion.
            moves=[]
            for j,p in enumerate(b):
                if j not in last:
                    moves.append(('fixed',delta(p,z[j])>s))
                else:
                    y=a[last[j]]['destination'][j]
                    moves.append(('last',delta(y,z[j])>(1+tol)*s))
            fixed=sum(bad for reason,bad in moves if reason=='fixed')
            late=sum(bad for reason,bad in moves if reason=='last')
            invalid=any(not x['valid']for x in a)
            feasible=not (fixed or late or invalid)
            if feasible:
                final=b.copy()
                for i,x in enumerate(a):
                    j=x['slot'];target=x['destination'][j]
                    if last[j]==i:
                        target=tuple((u+tol*v)/(1+tol)for u,v in zip(target,z[j]))
                    assert delta(target,x['destination'][j])<=s*tol+1e-12
                    final[j]=target
                assert all(delta(c,d)<=s+1e-12 for c,d in zip(final,z))
            t=data[w['group']+'_'+str(tol)]
            t.update(worlds=1,invalid=int(invalid),no_update_impossible=int(fixed>0),last_update_impossible=int(late>0),
                     omitted_objects=fixed,last_incompatible_objects=late,feasible=int(feasible))
    return data
if __name__=='__main__':
    print(json.dumps(feasibility(world(g,p)for g,p in originals(Path(sys.argv[1]))),sort_keys=True))
