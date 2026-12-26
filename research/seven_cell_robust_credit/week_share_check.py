"""Train the slow relative forecaster, then read the arrays in a clean Python process."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from coverage_check import raw_table as second
from price_dual_check import terms
from retention_check import columns,raw_table as first
from weekly_frozen import encode,infer,load
from weekly_verify import read_json,require


def dataset(table,meta,g,learning):
    x,y = [],[]
    for col in range(g+1,371,10):
        seq = table[col]
        p,cut = meta[col]
        for j in range(28,len(seq),28):
            now = seq[j-28:j]
            x.append(columns(now,seq[:j-28],p)["slow"])
            d = [abs(a-b) for a,b in zip(now,seq[j:j+28],strict=True)]
            if learning:
                mass = [v+p for v in d]
                z = sum(mass)
                y.extend([v/z for v in mass])
            else:
                y.append((d,p,[a>cut for a in now]))
    return np.vstack(x),y


def fit(root,label,w,folder):
    from sklearn.ensemble import ExtraTreesRegressor
    read = first if label=="retention" else second
    a = read(root/label/"parts",w,"A",140)
    b = read(root/label/"parts",w,"B",112)
    meta = {i:terms(v) for i,v in a.items()}
    pairs = [dataset(t,meta,g,True) for g in range(10) for t in (a,b)]
    refs = read_json(f"week_share_{label}{w}.json")
    for width in (1,2,10):
        serial = sha256()
        size = 0
        for g in range(0,10,width):
            data = pairs[2*g:2*(g+width)]
            x = np.concatenate([v[0] for v in data])
            y = np.asarray([item for _,targets in data for item in targets])
            fit = ExtraTreesRegressor(random_state=32150+g,n_estimators=48,n_jobs=1,
                                      max_features=0.75,min_samples_leaf=12)
            fit.fit(x,y)
            payload = encode(fit)
            (folder/f"{width}-{g}").write_bytes(payload)
            size += len(payload)
            serial.update(payload)
        rec = refs["artifacts"][f"S1x{width}"]
        require(rec["training"]==serial.hexdigest() and rec["bytes"]==size,"fit")


def cold(root,label,w,folder):
    read = first if label=="retention" else second
    a = read(root/label/"parts",w,"A",140)
    c = read(root/label/"parts",w,"C",168)
    meta = {i:terms(v) for i,v in a.items()}
    groups = [dataset(c,meta,g,False) for g in range(10)]
    results = read_json(f"week_share_{label}{w}.json")
    totals = Counter()
    paths = {}
    for width in (1,2,10):
        key = f"S1x{width}"
        record = results["artifacts"][key]
        serial = sha256()
        tape = sha256()
        paths[width] = []
        nodes = 0
        for g,(x,tasks) in enumerate(groups):
            if g%width==0:
                filename = folder/f"{width}-{g}"
                raw = filename.read_bytes()
                serial.update(raw)
                forest = load(filename,sha256(raw).hexdigest(),35)
                nodes += sum(map(len,forest))
                totals["models"] += 1
                totals["trees"] += len(forest)
            values = infer("extra_direct",forest,x)
            tape.update(values.astype("<i8").tobytes())
            scores = Counter()
            for line,(d,p,old) in zip(values.tolist(),tasks,strict=True):
                rank = sorted(range(28),key=lambda i:(-line[i],-old[i],i))
                chosen = frozenset(rank[:sum(old)])
                loss = sum(p if i in chosen else v for i,v in enumerate(d))
                hits = sum((i in chosen)==(v>p) for i,v in enumerate(d))
                scores.update(loss=loss*10**6//(sum(d)+28*p),hits=hits,reads=len(chosen))
                tape.update(bytes(i in chosen for i in range(28)))
                paths[width].append(chosen)
                totals["orders"] += 1
            require([scores[k] for k in ("loss","hits","reads")]==results["groups"][g][key],"score")
        require(nodes==record["nodes"] and serial.hexdigest()==record["training"] and
                tape.hexdigest()==record["trace"],"restored")
    for a,b in combinations(paths,2):
        pairs = [len(u-v) for u,v in zip(paths[a],paths[b],strict=True)]
        require(results["changed"][f"{a}-{b}"]==[sum(v>0 for v in pairs),sum(pairs)],"changed")
    return totals


def verify(root):
    report = {}
    for label in ("retention","coverage"):
        totals = Counter()
        for w in range(3):
            with TemporaryDirectory() as temp:
                fit(root,label,w,Path(temp))
                command = [sys.executable,"-B",__file__,root,label,str(w),temp]
                totals.update(json.loads(subprocess.check_output(command)))
                totals["restarts"] += 1
        report[label] = totals
    return report


if __name__=="__main__":
    root = Path(sys.argv[1])
    if len(sys.argv)>2:
        print(json.dumps(cold(root,sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]))))
    else:
        print(json.dumps(verify(root),sort_keys=True,indent=2))
