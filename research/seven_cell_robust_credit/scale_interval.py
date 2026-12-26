"""Post-hoc exact capacity of a cache interval and contribution of low counts."""
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime,timedelta
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from scale_audit import check,source

HERE = Path(__file__).resolve().parent


def audit_rows(rows,p):
    diffs = [abs(x-y) for _,x,y in rows]
    return dict(count=len(rows),error=sum(diffs),keep_hits=sum(d<=p for d in diffs),
                keep_excess=sum(d-p for d in diffs))


def interval(rows,p):
    # Relative to always reading, keeping one cache count earns the
    # service price less the error on each occurrence.
    by_x = defaultdict(int)
    for _,x,y in rows:
        by_x[x] += p-abs(x-y)
    order = sorted(by_x)
    prefix = [0]
    low = left = 0
    best = (0,0,0)
    for j,x in enumerate(order,1):
        prefix.append(prefix[-1]+by_x[x])
        best = max(best,(prefix[-1]-low,-left,-j))
        if prefix[-1]<low:
            low,left = prefix[-1],j
    gain,a,b = best
    # Independent check over both endpoints, including ties and the empty action.
    exact = max((prefix[j]-prefix[i],-i,-j)
                for i in range(len(prefix)) for j in range(i,len(prefix)))
    check(exact==best)
    kept = [r for r in rows if -a<bisect_right(order,r[1])<=-b]
    check(audit_rows(kept,p)["keep_excess"]==-gain)
    single = max(prefix)
    any_set = sum(max(v,0) for v in by_x.values())
    check(single<=gain<=any_set)
    return dict(distinct=len(order),intervals_tested=len(prefix)*(len(prefix)+1)//2,
                prefix_gain=single,interval_gain=gain,set_gain=any_set,kept=len(kept),
                inclusive=[order[-a],order[-b-1]] if kept else [])


def status(path,slice_c):
    with ZipFile(path) as z:
        lines = z.read("SeoulBikeData.csv").decode("latin1").splitlines()
    idx = lines[0].split(",").index("Functioning Day")
    known = {}
    for row in lines[1:]:
        f = row.split(",")
        stamp = datetime.strptime(f[0],"%d/%m/%Y").replace(hour=int(f[2]))
        check(f[idx] in ("Yes","No"))
        known[stamp] = f[idx]=="No"
    report = {}
    for label,offset,position in [("cache",7,1),("target",0,2)]:
        table = [[0,0],[0,0]]
        for row in slice_c:
            day = datetime.strptime(row[0],"%Y-%m-%dT%H")-timedelta(days=offset)
            table[int(known[day])][int(row[position]==0)] += 1
        report[label] = table
    return report


def audit(path,city,book):
    phases,_ = source(path,city)
    p = 20 if city=="washington" else 100
    panels = []
    for groups in phases:
        rows = [r for g in groups for r in g]
        panels.append(dict(zero=audit_rows([r for r in rows if r[1]==0],p),
                           small=audit_rows([r for r in rows if 0<r[1]<=p],p)))
    slots = [interval(v,p) for v in phases[-1]]
    oracle = {key:p*len(rows)-sum(d[key+"_gain"] for d in slots)
              for key in ("prefix","interval","set")}
    check(oracle["prefix"]==book[city]["threshold_oracle"])
    check(oracle["set"]>=book[city]["item_oracle"])
    return dict(periods=panels,slots=slots,oracle=oracle,
                service_flag=status(path,rows) if city=="seoul" else None)


if __name__=="__main__":
    book = json.loads((HERE/"scale_audit.json").read_bytes())
    result = {k:audit(Path(path),k,book)
              for k,path in zip(("washington","seoul"),sys.argv[1:],strict=True)}
    print(json.dumps(result,sort_keys=True,indent=2))
