"""Exact stopped success and error risks under specified verification noise."""
from policies import *
from itertools import permutations
from fractions import Fraction as F
from functools import lru_cache
@lru_cache(None)
def paths(counts,p):
    # For each possible binary outcome path count the ordered draws without replacement.
    totals=[]
    for outcome in product((0,1),repeat=len(p)):
        pos=list(counts)
        left=[4]*4
        weight=F(1)
        for src,ok in zip(p,outcome,strict=True):
            weight*=F(pos[src] if ok else left[src]-pos[src],left[src])
            pos[src]-=ok
            left[src]-=1
            if not weight:break
        if weight:totals.append((outcome,int(weight*SCALE)))
    assert sum(x for _,x in totals)==SCALE
    return totals

def observed(counts,p,false_accept,false_reject):
    clean=wrong=miss=calls=0
    for y,weight in paths(tuple(map(int,counts)),p):
        active=weight
        for i,ok in enumerate(y):
            unit=20**(3-i)
            calls+=active*20*unit
            if ok:
                clean+=active*(20-false_reject)*unit
                active*=false_reject
            else:
                wrong+=active*false_accept*unit
                active*=20-false_accept
        miss+=active*20**(4-len(y))
    assert clean+wrong+miss==20**4*SCALE
    return np.array([clean,wrong,miss,calls],dtype='int64')

def run():
    counts,groups,domain=load()
    base=cost_panel(counts)
    a=(groups@base.reshape(len(counts),-1)).reshape(201,len(ORDERS),2)
    total=60*SCALE*20**4
    out=dict(per_group=total,panels={})
    for b in (1,2,3,4):
        eligible=np.array([len(p)==b and len(set(p))==b for p in ORDERS])
        picks=choose(a,eligible,domain,'domain',0)
        same=[ORDERS.index((ORDERS[i][0],)*b) for i in picks]
        for accept,reject in ((0,0),(1,1),(4,4),(10,10),(20,0)):
            for label,ids in [('mixed',picks),('same_first',same)]:
                task_ids=np.array(ids)[groups.argmax(0)]
                scores=np.stack([observed(counts[j],ORDERS[k],accept,reject) for j,k in enumerate(task_ids)])
                if accept==reject==0:
                    assert np.array_equal(scores[:,[0,3]],base[np.arange(len(task_ids)),task_ids]*20**4)
                if accept==20:
                    assert np.all(scores[:,2]==0) and np.all(scores[:,3]==SCALE*20**4)
                result=groups@scores
                for tag,d in [('main',domain<2),('transfer',domain==2)]:
                    fields=out['panels'].setdefault(f'{tag}/{b}/{accept}/{reject}',{})
                    fields[label]=result[d].sum(0).tolist()
                    if accept==20 and label=='same_first':assert fields[label]==fields['mixed']
    return out
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
