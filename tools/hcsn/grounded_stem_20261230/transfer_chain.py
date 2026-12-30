"""Independent-device follow-up. Carry the last certified command, not just the root."""
from hashlib import sha256
from math import isqrt
import json
import numpy as np
from transfer_guard import (HERE, TEST, PLAN, BUDGET, PANEL, GRID, FULL, ANCHOR, DOMAINS,
                            interval, approve, bounds, environment, derive, proposals, grid_checks, compare)

CHAIN_PLAN = '793482b0aac5e05e197b10601f18cfd88f19551d7186dd8aa42318ad7fa63fb4'
PATHS = {
    'successive': ('g0','g1','g2','g3'),
    'pooled': ('g0','pooled'),
    'analytic': ('g0','tensor16','pure_cubic','total_cubic'),
}


def search(samples, half, old, current):
    """Exact best strictly admissible upper bound over all 28,561 integer commands.

    For a strict improvement U < L_old, every axis must be at most
    floor(sqrt(L_old-1)) from the goal at *both* interval endpoints.
    """
    left,right = bounds(samples,FULL,half)
    if (left>right).any():
        raise ValueError("inconsistent enclosure")
    changed=np.zeros(len(old),dtype=bool)
    next_command=old.copy()
    scored=0
    for i in np.flatnonzero(current[0]>0):
        r=isqrt(int(current[0][i])-1)
        x,y=GRID[i]
        valid=((left[:,0]>=x-r)&(right[:,0]<=x+r)&
               (left[:,1]>=y-r)&(right[:,1]<=y+r))
        ids=np.flatnonzero(valid)
        scored+=int(ids.size)
        if ids.size:
            gap=np.maximum(abs(left[ids]-GRID[i]),abs(right[ids]-GRID[i]))
            U=(gap*gap).sum(1)
            j=int(U.argmin())
            if U[j]<current[0][i]:
                changed[i]=True
                next_command[i]=FULL[ids[j]]
    return next_command,changed,scored


def trajectory(plant, half, writers):
    measured=plant(PANEL)
    choices=proposals(measured,writers)
    limits={name:interval(measured,commands,half) for name,commands in choices.items()}
    old=choices[ANCHOR]
    root=limits[ANCHOR]
    exhaustive,possible,scored=search(measured,half,old,root)
    best=interval(measured,exhaustive,half)
    records={'root':(old, root, np.zeros(len(old),bool), None),
             'exhaustive':(exhaustive, best, possible, 'root'),
             'raw_tensor':(choices['tensor16'], limits['tensor16'], None, None)}
    for family,chain in PATHS.items():
        parent='root'
        for name in chain:
            cmd, bound, _,_ = records[parent]
            patch,ok=approve(cmd, choices[name], bound, limits[name])
            updated=cmd+patch
            carried=tuple(np.where(ok,c,b) for c,b in zip(limits[name],bound))
            ever=(updated!=old).any(1)
            if (ever & ~possible).any() or (best[1][ever]>carried[1][ever]).any():
                raise ArithmeticError("candidate outside exhaustive frontier")
            label=family+'_'+name
            records[label]=(updated,carried,ok,parent)
            parent=label
    # No target observations reach any candidate selection stage.
    truth={}
    out={}
    for name,(cmd,(lower,upper,allowed),approved,parent) in records.items():
        err=plant(cmd)-GRID
        loss=(err*err).sum(1)
        if ((loss<lower)|(loss>upper)).any() or (allowed & (abs(err)>3).any(1)).any():
            raise ArithmeticError("landing outside host class")
        if parent is not None:
            delta=loss-truth[parent]
            if (delta[approved]>=0).any() or (delta[~approved]!=0).any():
                raise ArithmeticError("regression or failed rollback")
        truth[name]=loss
        out[name]=[int(loss.sum()), int(loss.max()),int(allowed.sum()),
                   None if approved is None else int(approved.sum()),
                   int((cmd!=old).any(1).sum()),int((abs(err)>3).any(1).sum())]
    return out,scored


def stats(rows):
    n=len(rows)*len(GRID)
    methods=list(rows[0][0])
    v={m:np.array([row[m][0] for row,_ in rows]) for m in methods}
    out={}
    for m in methods:
        metrics=[row[m] for row,_ in rows]
        out[m]=dict(mse=float(v[m].sum()/n),sse=int(v[m].sum()),max_point_sse=max(r[1] for r in metrics),
                    authorized=sum(r[2] for r in metrics),
                    step_edits=None if m=='raw_tensor' else sum(r[3] for r in metrics),
                    changed_from_root=sum(r[4] for r in metrics),outside_three=sum(r[5] for r in metrics))
    names=('root','successive_g0','successive_g3','pooled_pooled','analytic_total_cubic',
           'exhaustive','raw_tensor')
    return dict(points=n, box_survivors=sum(a for _,a in rows), results=out,
                final_vs={k:compare(v['successive_g3'],v[k]) for k in names},
                device_sse={k:v[k].tolist() for k in names})


def run():
    for filename,digest in [('transfer_plan_zh.md',PLAN),('transfer_chain_plan_zh.md',CHAIN_PLAN)]:
        if sha256((HERE/filename).read_bytes()).hexdigest()!=digest:
            raise ValueError("plan changed")
    grid_checks()
    writers,_ = derive()
    rows,novel,out=[],[],{}
    for j,name in enumerate(TEST):
        group=[trajectory(environment(name,910000+1000*j+i),BUDGET[name],writers) for i in range(32)]
        rows.extend(group)
        out[name]=stats(group)
        if name not in DOMAINS:
            novel.extend(group)
    out['new_three']=stats(novel)
    out['all']=stats(rows)
    return dict(plan=CHAIN_PLAN,source_feedback=1152,device_feedback=16,commands=len(FULL),outcomes=out)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
