"""Compare warm registry reads with decoding-only and byte-check plus copy controls."""
from hashlib import sha256
import json
import os
from pathlib import Path
from resource import RUSAGE_CHILDREN,getrusage
from statistics import median
import subprocess
import sys
import tempfile


def order():
    phases = ("load","copy","decode")
    for i in range(8):
        for mode in phases if i%4<2 else reversed(phases):
            for version in (0,1) if i%2==0 else (1,0):
                yield i,mode,version


def usage():
    q = getrusage(RUSAGE_CHILDREN)
    return round(1_000_000*(q.ru_utime+q.ru_stime))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def measure(paths):
    images = list(map(digest,paths))
    if len(set(images))!=2 or len(os.sched_getaffinity(0))!=1:
        raise ValueError("setup")
    rows = []
    for i,mode,version in order():
        n = 2048 if mode=="load" else 32768
        with tempfile.TemporaryDirectory(prefix="mm-") as tmp:
            begin = usage()
            out = subprocess.check_output([paths[version],tmp,mode,str(n)],timeout=30)
            cpu = usage()-begin
            action,repeats,width,ns = out.decode().split()
            if action!=mode or n!=int(repeats):
                raise ValueError("operation")
            rows.append([i,mode,version,n,int(width),int(ns),cpu])
    if list(map(digest,paths))!=images:
        raise ValueError("changed")
    return dict(source=digest(Path(__file__).with_suffix(".rs")),images=images,records=rows)


def review(report):
    if report["source"]!=digest(Path(__file__).with_suffix(".rs")) or len(set(report["images"]))!=2:
        raise ValueError("inputs")
    widths = set()
    table = {}
    for entry,row in zip(order(),report["records"],strict=True):
        i,mode,version,n,length,ns,cpu = row
        if entry!=(i,mode,version) or n!=(2048 if mode=="load" else 32768) or min(ns,length,cpu)<=0:
            raise ValueError("coverage")
        widths.add(length)
        table[i,mode,version] = ns/n,cpu*1000/n
    if len(widths)!=1:
        raise ValueError("fixture")
    results = {}
    for mode in ("load","decode","copy"):
        rows = []
        for j in range(2):
            a,b = [[table[i,mode,v][j] for i in range(8)] for v in (0,1)]
            d = [y-x for x,y in zip(a,b,strict=True)]
            rows.append(dict(prior=median(a),next=median(b),difference=median(d),reduced=sum(v<0 for v in d)))
        results[mode] = dict(wall=rows[0],process_cpu=rows[1])
    return results


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==3:
        result = measure(list(map(Path,sys.argv[1:])))
        review(result)
    elif len(sys.argv)==1:
        result = review(json.loads(Path(__file__).with_suffix(".json").read_bytes()))
    else:
        raise ValueError("supply both versions")
    print(json.dumps(result,sort_keys=True,indent=2))
