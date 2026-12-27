"""Exact post-hoc edit distances. The labels used here cannot select a live policy."""
from itertools import product
import json

import numpy as np

from season_marginal import HERE,FIXED,NAMES,check,panel

WITNESSES = [["full",6,[3,0,4,2,2],[[3,"u38e-ybnc",5],[4,"m2yw-err8",3]]],
    ["full",9,[3,8,4,2,2],[[3,"65db-xm6k",5]]],
    ["one",6,[3,0,4,2,2],[[2,"t8i6-tipf",3],[3,"u38e-ybnc",1],[4,"u38e-ybnc",1]]],
    ["one",9,[3,8,4,2,1],[[3,"u38e-ybnc",6],[4,"upms-nr8w",8]]],
    ["groups",6,[3,0,4,2,2],[[1,"t8i6-tipf",1],[2,"t8i6-tipf",3],[3,"u38e-ybnc",5],[4,"m2yw-err8",0]]],
    ["groups",9,[3,8,4,1,2],[[0,"65db-xm6k",0],[3,"avwm-i8ym",0],[4,"m2yw-err8",7]]]]


def design():
    values = []
    keys = []
    for i in range(5):
        obj = json.loads((HERE/f"season_score_{i}.json").read_bytes())
        ids = dict(zip(FIXED,range(9),strict=True))
        ids.update(obj["choice"]["choices"])
        for name,t in sorted(obj["table"].items()):
            check(len(t)==9 and len({r[2] for r in t})==1)
            check(all(type(x)==int and abs(x)<10**8 for r in t for x in r))
            keys.append((i,name))
            cmp = [t[ids[k]] for k in NAMES]
            values.append([[x for j,d,_ in cmp for x in (d-c,h-j,int(c<d))] for h,c,_ in t])
    check(len(set(keys))==len(keys)==38)
    a = np.asarray(values,dtype=np.int64)
    p,hashes = panel()
    period = np.array([i for i,_ in keys])
    check(all(a[period==i].sum(0).tolist()==p[i] for i in range(5)))
    return keys,a,period,hashes


def masks(keys,scope):
    choices = [[1]*len(keys)]
    if scope!="full":
        choices.extend([[int(t!=u) for t in keys] for u in keys])
    if scope=="groups":
        for j in (0,1):
            choices.extend([[int(t[j]!=u) for t in keys] for u in sorted({t[j] for t in keys})])
    b = np.array(choices,dtype=np.int64)
    need = np.array([[1,0,(int(n)+1)//2]*len(NAMES) for n in b.sum(1)],dtype=np.int64)
    return b,need


def prove(keys,values,period,scope,width,base,edits):
    a = values[:,:width]
    b,need = masks(keys,scope)
    slots = np.arange(len(keys))
    path = np.asarray(base)[period]
    check(len(base)==5 and all(0<=k<width for k in base))
    used = set()
    for i,key,k in edits:
        t = keys.index((i,key))
        check(t not in used and 0<=k<width and path[t]!=k)
        used.add(t)
        path[t] = k
    slack = b@a[slots,path]-need
    check(np.all(slack>=0))
    minimum = slack.reshape(len(b),-1,3).min(axis=1)
    # For each base, search up to one fewer changes. For singleton removal
    # a passing path must have >=20 full wins per comparator (drop a win).
    budget = len(used)-1
    threshold = 19+(scope!="full")
    wins = np.array([a[period==i,:,2::3].sum(0) for i in range(5)])
    bases = np.array(list(product(range(width),repeat=5)))
    top = sum(wins[i,bases[:,i]] for i in range(5)).min(axis=1)
    candidates = bases[top+budget>=threshold]
    counts = [0]*(budget+1)
    leaves = [0]*(budget+1)

    def possible(current,left,taken):
        counts[left] += 1
        gap = need-b@current
        if np.max(gap)<=0:
            return True
        if not left or gap[:,2::3].max()>left:
            leaves[left] += 1
            return False
        # For a violated constraint the sum of the largest 'left' available
        # per-site improvements bounds all completions. At least one changed
        # site must improve this specific coordinate in any feasible completion.
        worst = int(gap[:,2::3].max())
        if worst>0:
            m,c = np.unravel_index(gap[:,2::3].argmax(),gap[:,2::3].shape)
            c = 3*c+2
        else:
            m,c = np.unravel_index(gap.argmax(),gap.shape)
        active = b[m].astype(bool) & ~taken
        gains = (a[:,:,c]-current[:,c,None])*active[:,None]
        best = np.sort(gains.max(axis=1))
        if best[-left:].sum()<gap[m,c]:
            leaves[left] += 1
            return False
        for t,k in zip(*np.nonzero(gains>0),strict=True):
            replacement = current.copy()
            replacement[t] = a[t,k]
            frozen = taken.copy()
            frozen[t] = True
            if possible(replacement,left-1,frozen):
                return True
        return False

    for assignment in candidates:
        check(not possible(a[slots,assignment[period]],budget,np.zeros(len(keys),dtype=bool)))
    return dict(scope=scope,menu=list(FIXED[:width]),default=base,exceptions=edits,
                minimum=len(edits),masks=len(b),min_slack=minimum.min(axis=0).tolist(),
                full_slack=minimum[0].tolist(),bases=len(bases),best_shared_wins=int(top.max()),
                after_win_bound=len(candidates),nodes_by_remaining=counts,pruned_by_remaining=leaves)


def solve():
    keys,values,period,hashes = design()
    return dict(posthoc=True,inputs=hashes,comparators=NAMES,
                slack=["savings above 1","hits above 0","wins above ceil(n/2)"],
                tests=[prove(keys,values,period,*w) for w in WITNESSES])


if __name__=="__main__":
    print(json.dumps(solve(),sort_keys=True,indent=2))
