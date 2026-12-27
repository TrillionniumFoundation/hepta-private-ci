"""Chronological diagnostics only. Select a fixed pair with the best worst prior two-year saving."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from mix_margin_cpu import panels,HERE,digest
from margin_review import OPTIONS,ZERO
from scale_audit import check


def scan(exe,x):
    n = x.shape[1]
    raw = n.to_bytes(4,"little")+x.astype("<i4").tobytes()
    data = subprocess.run([exe],input=raw,stdout=subprocess.PIPE,check=True,timeout=640).stdout
    rows = [list(map(int,r.split())) for r in data.splitlines()]
    check(len(rows)>=10 and all(len(r)==6 for r in rows[:10]))
    check(len(rows)==10+rows[8][0])
    return rows[:10],rows[10:]


def check_small(exe):
    rng = np.random.default_rng(261227)
    pairs = 0
    for n in (1,2,7,43,113):
        x = rng.integers(-3,8,(20,n),dtype=np.int32)
        rows,passed = scan(exe,x)
        groups = [[] for _ in range(10)]
        all_pairs = []
        for i in range(n):
            for j in range(i,n):
                z = (x[:,i]+x[:,j]).reshape(2,5,2)
                pairs += 1
                for t in range(5):
                    a,b = z[:,:t+1,0],z[:,:t+1,1]
                    if a.min()<=0 or b.min()<0:
                        break
                    key = [int(a.min()),int(a.sum()),int(b.sum()),-i,-j]
                    groups[2*t].append(key)
                    if i==j:
                        groups[2*t+1].append(key)
                    if t==4:
                        all_pairs.append([i,j])
        check(passed==all_pairs)
        for r,g in zip(rows,groups,strict=True):
            check([r[0],*r[1:4],-r[4],-r[5]]==[len(g),*max(g,default=[0]*5)])
    return pairs


def run(path):
    x = panels(path)
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/"raw"
        subprocess.run(["c++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                        "-o",exe,HERE/"mix_margin_direct.cpp"],check=True)
        tests = check_small(exe)
        rows,wins = scan(exe,x)
    check(len(wins)==97 and rows[9][0]==0)
    n = len(OPTIONS)
    tab = np.zeros((n,2),dtype="<i4")
    tab[:,1] = n
    for i,j in wins:
        tab[i,0] += 1
        tab[i,1] = min(j,tab[i,1])
    ref = json.loads((HERE/"mix_margin_cpu.json").read_bytes())
    check(digest(tab.tobytes())==ref["rows"] and digest(x.tobytes())==ref["panel"])
    results = {}
    for off,key in enumerate(("pair","single")):
        y = []
        for t,r in enumerate(rows[off::2],1):
            m,lo,s,h,i,j = r
            if not m:
                i = j = ZERO
            nxt = (x[:,i]+x[:,j]).reshape(2,5,2)[:,t:t+1,:].reshape(-1,2)
            y.append(dict(prefix=t,options=m,worst=lo,loss=s,hits=h,pair=[i,j],next=nxt.tolist()))
        ledger = np.asarray([r["next"] for r in y[:-1]])
        results[key] = dict(prefixes=y,total=ledger.sum(axis=0).tolist(),
                            passed=int(((ledger[:,:,0]>0)&(ledger[:,:,1]>=0)).sum()))
    return dict(rows=ref["rows"],tests=tests,unit=2,win_pairs=wins,history=results)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
