"""Check both SQLite pilots and compute within-row cost ratios."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

from empty_schema import FAMILIES,ORDER,check


def summarize(profile):
    check(tuple(profile["order"])==ORDER)
    check(len(profile["runs"])==len(ORDER))
    for trial in profile["runs"]:
        check(set(trial)==set("ABC"))
        for mode,record in trial.items():
            check(len(record["phase"])==len(FAMILIES))
            for ix in (0,1):
                setup=sum(t[ix] for t in record["phase"])
                check(0<setup<=record["build"][ix]<=record["full"][ix])
    summary={}
    for mode in "ABC":
        stages={}
        for step in ("build","full"):
            for i,key in enumerate(("cpu","wall")):
                x=[row[mode][step][i] for row in profile["runs"]]
                z=[Fraction(t,row["A"][step][i]) for t,row in zip(x,profile["runs"],strict=True)]
                stages[step+"_"+key]=dict(ns=median(x),low=float(min(z)),ratio=float(median(z)),
                                          high=float(max(z)),wins=sum(v<1 for v in z))
        summary[mode]=stages
    return dict(version=profile["version"],approaches=summary)


def run(a,b):
    raw=[a.read_bytes(),b.read_bytes()]
    r,p=map(json.loads,raw)
    check(r["catalog"]==p["catalog"] and r["sources"]==p["sources"])
    return dict(hashes=[sha256(chunk).hexdigest() for chunk in raw],hosts=list(map(summarize,(r,p))),
                catalog=r["catalog"],sources=r["sources"],databases=len(FAMILIES)*len(ORDER)*3*2)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
