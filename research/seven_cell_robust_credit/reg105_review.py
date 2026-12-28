"""Reconcile the four assigned orders, route clocks and prespecified paired comparisons."""
import json,sys
from pathlib import Path
from lineage_source import digest,wire,check


def read(key):
    return json.loads(Path(key+".json").read_bytes())


def totals(data):
    return [list(map(sum,zip(*(v[k] for v in data),strict=True))) for k in range(4)]


def main():
    run=read("reg105_run")
    record=read("reg104_run")
    check(run["source"]==digest(record["outputs"])==record["reopened"])
    check(run["arms"]==["exact","parameter","hia","block"] and run["orders"]==4)
    check(run["direct"]==4*48*48 and run["full"]==4*48*144)
    check(run["boundary"]==dict(checks=9984,rejected=1696,invalid_weights=3))
    rounds=[read(f"reg105_round{j}") for j in range(4)]
    check(digest(rounds)==run["costs"] and all(len(v)==48 for v in rounds))
    data=sum(rounds,[])
    for row in data:
        check(len(row)==4)
        for i,(bind,direct,total) in enumerate(row):
            check(bind>0 and total>0 and direct>=0 and (direct==0)==(i==0))
    sums=totals(data)
    parts=list(map(totals,rounds))
    passed=all(group[3][j]<group[2][j] for group in parts+[sums] for j in [1,2])
    differences={}
    for j in (1,2):
        for a in (1,2) if j==1 else (0,1,2):
            diffs=[sum(r[i][a][j]-r[i][3][j] for r in rounds) for i in range(48)]
            d=sum(diffs)
            check(d==sums[a][j]-sums[3][j])
            differences[f"{j}_{a}"]=dict(ns=d,lower=d-max(diffs),upper=d-min(diffs),
                                          wins=sum(x>0 for x in diffs))
    return dict(parts=parts,ns=sums,paired=differences,passed=passed)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main()))
