"""Localize the one observed FP rounding boundary without exporting any source IDs."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json
import sys
from bridge import SOURCE_PINS
from local_owner import need,Q
from withdraw_q30 import EXTRA


def find(teacher):
    for k,v in {**SOURCE_PINS,**EXTRA}.items():need(sha256((teacher/k).read_bytes()).hexdigest()==v,k)
    sys.path.insert(0,str(teacher.resolve()))
    import smallio as le
    np=le.np
    dname='retail'
    rows,_=le.records(['train'])
    pcs=json.loads((teacher/'manifest.json').read_text())['ids'][dname]['train']
    d=le.Sets(dname,rows,pcs)
    ids=d.train('gs')
    x,y,w=d.batch(ids)
    G,H=le.mass(x,y,w)
    reg=json.loads((teacher/'dev.json').read_text())['selection'][dname]['gs']
    keys=[d.keys[i] for i in ids]
    counts=Counter(keys)
    times=Counter(k[:2] for k in counts)
    episodes=sorted(counts)
    # Checkpoint counters bracketed the only observed mismatch in this interval.
    result=[]
    for ordinal in range(201,297):
        ep=episodes[ordinal-1]
        group=np.array([i for i,k in enumerate(keys) if k[:2]==ep[:2]])
        keep=np.array([k!=ep for k in keys])
        t=times[ep[:2]]
        new=w[group]*(t/(t-1))
        new[~keep[group]]=0
        U,V=le.mass(x[group],y[group],new-w[group])
        local=le.direct(G+U,H+V,reg)
        full=le.direct(*le.mass(*d.batch(ids[keep])),reg)
        for j,a in zip(*np.nonzero(np.rint(local*Q)!=np.rint(full*Q))):
            v=float(local[j,a]*Q)
            u=float(full[j,a]*Q)
            b=min(round(u),round(v))+0.5
            need(abs(round(v)-round(u))==1 and (v-b)*(u-b)<=0,'boundary')
            result.append(dict(episode_order_1_based=ordinal,coordinate=[int(j),int(a)],
                               incremental_hex=float(local[j,a]).hex(),cold_hex=float(full[j,a]).hex(),
                               incremental_q24=round(v),cold_q24=round(u),
                               incremental_distance_to_boundary_q24=v-b,cold_distance_to_boundary_q24=u-b))
    need(len(result)==1,'one boundary expected')
    return dict(domain=dname,scope='post-hoc localization of FP counterexample',cases=[201,296],deltas=result)


if __name__=='__main__':print(json.dumps(find(Path(sys.argv[1])),indent=2,sort_keys=True))
