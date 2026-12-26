"""Measure success and switch losses solely on held calls, using a common lag."""
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import bit,check,serialize
from ..direct_queue.replay import usec
from .sweep import HOUR


def value(tasks,dates,path,leader):
    last,count = {},{}
    success = switches = fourth = final = wait = service = 0
    for (r,k,t,starts,ends),i in zip(dates,path,strict=True):
        if k not in tasks:
            continue
        z = bit(tasks[k][i][t])
        switches += last.get(k,leader)!=i
        last[k] = i
        count[k] = count.get(k,0)+1
        success += z
        fourth += z if t==3 else 0
        final += z if count[k]==4 else 0
        wait += usec(starts[i]-r)
        service += usec(ends[i]-starts[i])
    check(set(last)==set(tasks) and set(count.values())=={4},"coverage")
    return dict(solved=success,switches=switches,net=success-F(switches,10),nominal_fourth=fourth,
                last=final,wait_us=wait,service_us=service)


def table(tasks,dates,pieces,leader):
    cache = {}
    path_id,results = {},[]
    for high,path,receipts in pieces:
        if path not in cache:
            cache[path] = value(tasks,dates,path,leader)
            path_id[path] = len(cache)
        results.append((high,(path_id[path],),dict(consumed=len(receipts),**cache[path])))
    return results


def merge(groups):
    pos = [0]*len(groups)
    rows = []
    while True:
        active = [g[i] for i,g in zip(pos,groups,strict=True)]
        endpoint = min(r[0] for r in active)
        computed = {k:sum(r[2][k] for r in active) for k in active[0][2]}
        rows.append((endpoint,tuple(i for _,p,_ in active for i in p),computed))
        if endpoint==HOUR:
            break
        for j,row in enumerate(active):
            if row[0]==endpoint:
                pos[j] += 1
    check(all(i==len(g)-1 for i,g in zip(pos,groups,strict=True)),"common coverage")
    return rows


def describe(rows,reference):
    highs,paths,metrics = zip(*rows,strict=True)
    check(highs[-1]==HOUR and all(a<b for a,b in zip(highs,highs[1:])),"endpoints")
    widths = [highs[0]]+[b-a for a,b in zip(highs,highs[1:])]
    cuts = [(None if i==0 else highs[i-1],x) for i,x in enumerate(highs)]
    changes = [highs[i] for i,(x,y) in enumerate(zip(paths,paths[1:])) if x!=y]
    summary = dict(intervals=len(rows),segments=1+len(changes),distinct=len(set(paths)),
                   first_change_after=min(changes,default=None),root=root(serialize(rows)),fields={})
    for field in metrics[0]:
        values = [r[field] for r in metrics]
        best = max(values)
        winners = [k for k,v in enumerate(values) if v==best]
        item = dict(min=min(values),max=best,increases=sum(a<b for a,b in zip(values,values[1:])),
                    decreases=sum(a>b for a,b in zip(values,values[1:])),first_max=cuts[winners[0]],
                    max_width=sum(widths[k] for k in winners))
        if field in ("solved","net"):
            item["benchmarks"] = {}
            for name,limit in reference.items():
                b = F(limit[field])
                win = sum(w for w,v in zip(widths,values,strict=True) if v>b)
                tied = sum(w for w,v in zip(widths,values,strict=True) if v==b)
                item["benchmarks"][name] = dict(win_us=win,tie_us=tied,loss_us=HOUR-win-tied,
                                               any_win=best>b,any_tie=b in values)
        summary["fields"][field] = item
    return summary
