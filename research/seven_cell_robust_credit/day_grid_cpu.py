"""Independent integer sweep with direct sums and stable NumPy sorting."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from fremont_daily import check
from fremont_daily_review import calendar,model


def grid(root):
    panel = np.zeros((9,2,4097,2),dtype=np.int64)
    weights = np.arange(4097,dtype=np.int64)[:,None]
    counts = []
    days = 0
    for i,year in enumerate(range(2016,2025)):
        a,b,c = (calendar(root,year,s) for s in "ABC")
        prior = model(a+b)
        parameters = []
        for j in range(48):
            sample = prior[j]
            m = len(sample)
            loss = sum(abs(x-y) for x,y in sample)
            total = sum(abs(x-y) for x,_ in sample for _,y in sample)
            parameters.append((m,loss,total))
        periods = [0,0]
        for _,rows in c:
            days += 1
            flags = {j//24 for _,j,x,y in rows}
            check(len(flags) == 1)
            side = flags.pop()
            periods[side] += len(rows)
            values = []
            for h,j,x,y in rows:
                m,d,t = parameters[j]
                s = sum(abs(x-u) for _,u in prior[j])
                values.append([m,d,s,t,abs(x-y)])
            n,d,s,t,r = np.array(values,dtype=np.int64).T
            score = (4096*d*n + weights*(s*n-t))//(n*n)
            np.clip(score,0,4096000000,out=score)
            refresh = np.argsort(-score,axis=1,kind="stable")[:,:len(rows)//4]
            taken = r[refresh]
            panel[i,side,:,0] += r.sum() + (20-taken).sum(1)
            panel[i,side,:,1] += (r<=20).sum() + 2*(taken>20).sum(1)-taken.shape[1]
        counts.append(periods)
    check(0<=panel.min() and panel.max()<2**32 and sum(map(sum,counts))==24840)
    return panel.astype("<u4"),counts,days


def generate(root, output):
    panel,counts,days = grid(root)
    raw = panel.tobytes()
    with output.open("xb") as f:
        f.write(raw)
    return dict(sha256=sha256(raw).hexdigest(), bytes=len(raw), counts=counts, days=days)


if __name__=="__main__":
    import json
    print(json.dumps(generate(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
