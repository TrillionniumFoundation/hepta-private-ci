"""Causal delayed-cache scores and daily budgets, evaluated using pinned HIA."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import product
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from scale_audit import check

PIN = "740ee07e5c142187daaa224f356cd02392ee7aed95630f9bb71f0994958fa4d8"
BAD = 2**64-1
MAX = 4096000000


def reference(label,*args):
    if label=="cache_risk":
        x,d,n,a = args
        if x<=10**6 and d<=n*10**6 and n<=28 and 1<=a<=256:
            return (d*4096+a*1024*(x+20))//(n+a)
    elif label=="day_quota":
        i,j,n,q = args
        if 0<n<=3000 and q<=n and i<=j<=min(i+24,n):
            return (j*q)//n-(i*q)//n
    elif label=="accumulate":
        now,key,w = args
        if key<=MAX and w<=4096 and now+key*w<=MAX*4096:
            return now+key*w
    else:
        raise ValueError(label)
    return BAD


class Kernel:
    def __init__(self,folder):
        self.fds = []
        self.calls = Counter()
        try:
            self.fn = mapped(folder,PIN,"hour",self.fds)
            check(set(self.fn)=={"day_quota","cache_risk","accumulate"})
        except Exception:
            self.close()
            raise

    def raw(self,label,*args):
        check(all(type(u)==int and 0<=u<=BAD for u in args))
        self.calls[label] += 1
        result = self.fn[label](*args)
        check(result==reference(label,*args))
        return result

    def __call__(self,label,*args):
        result = self.raw(label,*args)
        check(result!=BAD)
        return result

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def budget(counts,cap,kernel):
    total = sum(counts)
    check(all(type(c)==int and 0<=c<=24 for c in counts))
    k = 0
    daily = []
    for n in counts:
        delta = kernel("day_quota",k,k+n,total,cap)
        check(0<=delta<=n)
        k += n
        daily.append(delta)
    check(sum(daily)==cap)
    return daily


def scoring(requests,recipes,kernel):
    """Series of sorted (YYYY-MM-DDTHH,x) pairs. Never takes a current target."""
    groups = defaultdict(list)
    history = defaultdict(list)
    check(all(w in (7,14,28) and s in (0,1) and 1<=a<=256 for w,s,a in recipes))
    last = ""
    for stamp,x in requests:
        check(type(x)==int and 0<=x<=10**6 and stamp>last)
        last = stamp
        d = date.fromisoformat(stamp[:10])
        h = int(stamp[11:])
        check(0<=h<24 and stamp==f"{d}T{h:02}")
        g = h,int(d.weekday()>=5)
        values = history[g] = [(t,v) for t,v in history[g] if (d-t).days<=28]
        sums = {}
        keys = [1024*(x+20)]
        for w,s,a in recipes:
            if (w,s) not in sums:
                dev = [abs(v-x) for t,v in values if 0<(d-t).days<=w and
                       (not s or t.weekday()==d.weekday())]
                sums[w,s] = sum(dev),len(dev)
            keys.append(kernel("cache_risk",x,*sums[w,s],a))
        groups[d.isoformat()].append((stamp,keys))
        history[g].append((d,x))
    return list(groups.values())


def mixture(row,weights,kernel):
    check(len(row)==len(weights) and sum(weights)==4096)
    v = 0
    for key,w in zip(row,weights,strict=True):
        if w:
            v = kernel("accumulate",v,key,w)
    return v


def actions(days,quota,method):
    result = []
    for rows,count in zip(days,quota,strict=True):
        check(0<=count<=len(rows))
        rank = sorted((-method(key),stamp) for stamp,key in rows)
        result.extend(sorted(stamp for _,stamp in rank[:count]))
    check(len(set(result))==len(result)==sum(quota))
    return result


def test(folder):
    lib = Kernel(folder)
    try:
        grids = {
            "day_quota":[[0,1,24,2999,3000,3001,BAD],[0,1,24,25,3000,BAD],
                         [0,1,24,25,3000,3001,BAD],[0,1,24,25,2999,3000,3001,BAD]],
            "cache_risk":[[0,1,1000000,1000001,BAD],[0,1,1000000,28000000,28000001,BAD],
                          [0,1,28,29,BAD],[0,1,256,257,BAD]],
            "accumulate":[[0,1,MAX*4096-1,MAX*4096,MAX*4096+1,BAD],
                          [0,1,MAX,MAX+1,BAD],[0,1,4096,4097,BAD]]}
        out = {}
        for tag,grid in grids.items():
            out[tag] = dict(Counter("invalid" if lib.raw(tag,*args)==BAD else "valid"
                                    for args in product(*grid)))
        n = 0
        for items in product(range(5),repeat=4):
            for q in range(1+sum(items)) if sum(items) else []:
                parts = budget(items,q,lib)
                for j in range(5):
                    check(sum(parts[:j])==sum(items[:j])*q//sum(items))
                n += 1
        # All admissible quotas, including no reads and full refreshes.
        counts = [24]*125
        for q in range(3001):
            budget(counts,q,lib)
        base = date(2020,1,1)
        requests = [(f"{base+timedelta(days=i)}T{h:02}",(i*79+h*31)%199)
                    for i in range(120) for h in range(24) if (i+3*h)%23]
        recipes = list(product([7,14,28],[0,1],[1,8,16,256]))
        data = scoring(requests,recipes,lib)
        for i in (1,7,27,28,29,40,119):
            cutoff = (base+timedelta(days=i)).isoformat()
            sub = [(s,x) for s,x in requests if s<cutoff]
            check(data[:i]==scoring(sub,recipes,lib))
        counts = list(map(len,data))
        prior = budget(counts,1000,lib)
        weights = [2048]+[0]*23+[2048]
        pick = actions(data,prior,lambda row:mixture(row,weights,lib))
        check(pick==actions(data,prior,lambda row:row[0]+row[-1]))
        return dict(pin=PIN,boundaries=out,small_partitions=n,full_partitions=3001,
                    history_prefixes=7,mixture=len(pick),native=lib.calls)
    finally:
        lib.close()


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
