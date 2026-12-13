"""Test a factored reimplementation against the full 4,096-cell host."""
import argparse
import csv
import gzip
import json
import os
import random
import statistics
import sys
import tempfile

from bench import HERE, SEEDS, Path, build, fixtures, sha
from report import bootstrap, csv_bytes, quantile


def summarize(rows):
    groups={}
    times=[[],[]]
    ratios=[]
    for v in rows:
        a,b=int(v["full_ns"]),int(v["factor_ns"])
        assert int(v["state_bytes"])==2128
        groups.setdefault(v["series"],[]).append((a-b)/54000)
        ratios.append(a/b)
        for k in [0,1]:
            times[k].extend(map(int,v["lat"+str(k)].split()))
    assert len(rows)==144 and len(groups)==24
    gaps=sorted(statistics.fmean(x) for x in groups.values())
    low,high=bootstrap(gaps)
    return dict(pairs=len(rows),faster=sum(v>1 for v in ratios),median_ratio=statistics.median(ratios),
                avoided_us=statistics.fmean(gaps),bootstrap_us=[low,high],
                private_bytes=2128,index_bytes=16384,full_private_bytes=32768,
                full_p99_us=quantile(times[0],.99)/1000,factor_p99_us=quantile(times[1],.99)/1000)


def generated():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        os.environ["TMPDIR"]=tmp
        tempfile.tempdir=tmp
        execute,_=build(Path(tmp),False,paired=True)
        with gzip.open(HERE/"measure.csv.gz","rt") as f:
            snapshots={(r["series"],int(r["window"])):r["digest"] for r in csv.DictReader(f)
                       if r["arm"]=="shared_encoder" and r["size"]=="4096"}
        rng=random.Random(972)
        for i in range(32):
            raw=bytes(rng.randrange(128) if i>3 else (0,127,19,88)[i] for _ in range(65))
            labels=bytes(rng.randrange(2) if i>3 else t%2 for t in range(65))
            args=(4,4096,raw,labels,i+1)
            assert execute(*args)[0]==execute(*args,compressed=True)[0]
        rows=[]
        for seed in SEEDS:
            cases=list(fixtures())
            rng=random.Random(seed)
            rng.shuffle(cases)
            for j,(name,window,raw,labels,n) in enumerate(cases):
                outputs={}
                for compact in [j%2,1-j%2]:
                    outputs[compact]=execute(4,4096,raw,labels,n,compressed=bool(compact))
                a,b=outputs[0],outputs[1]
                assert a[0]==b[0] and sha(a[0])==snapshots[name,window]
                assert a[2][5]==4096*len(raw) and b[2][5]==8*len(raw)
                rows.append(dict(seed=seed,series=name,window=window,first_compact=j%2,
                                 full_ns=a[2][1],factor_ns=b[2][1],cal_full_ns=a[2][0],
                                 cal_factor_ns=b[2][0],state_bytes=b[2][6],digest=sha(a[0]),
                                 lat0=" ".join(map(str,a[1])),lat1=" ".join(map(str,b[1]))))
    return rows


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    ap=argparse.ArgumentParser()
    ap.add_argument("--generate",action="store_true")
    ap.add_argument("--read",action="store_true")
    flags=ap.parse_args()
    data=HERE/"factor.csv.gz"
    result=HERE/"factor.json"
    assert not (flags.generate and flags.read)
    if flags.read:
        with gzip.open(data,"rt") as h:
            rows=list(csv.DictReader(h))
    else:
        rows=generated()
    metrics=summarize(rows)
    metrics["host_sha256"]=sha((HERE/"factor.c").read_bytes())
    out=json.dumps(metrics,sort_keys=True,indent=2)+"\n"
    if flags.generate:
        data.write_bytes(gzip.compress(csv_bytes(rows),mtime=0))
        result.write_text(out)
    elif flags.read:
        assert result.read_text()==out
    print(out)


if __name__=="__main__":
    main()
