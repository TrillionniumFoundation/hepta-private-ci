"""Cold readback of the historical sandbox. No imports of the proposal or routing code."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from struct import Struct

WORD = Struct("<f")
W = Struct("<1025f")
HIDDEN = Struct("<1024f")
SCHEDULE = (10,60,240)
A = Struct("<56d")
FILES = {
    "issued":"e49e68f682d8e1ee3d5af0a9b03ce19157496510ca78a0c157e26bd70d18f867",
    "prior":"50423a3a5d3cd3953a12155d30d0aab8eed1ca3d68760be727ba35aa664d84a6",
    "current":"2aa2dec93a2534ef70b9b6b3c6d4f81524c2a37628313db6da3ef998c48e7891"}


def check(v):
    if not v:
        raise ValueError("verification failed")


def verify(data,expected):
    check(sha256(data).hexdigest()==expected)
    return data


def get(p,d):
    check(p.is_file() and not p.is_symlink() and p.stat().st_size<6000000)
    return verify(p.read_bytes(),d)


def public(report,prior):
    check(report["post_hoc"] and not report["authority"] and not report["prior_exchange"]
          and report["new_tasks"]==0 and not report["independent_evaluator"])
    count = Counter()
    anchors = report["old"]["losses"]
    for row,h in zip(anchors,SCHEDULE,strict=True):
        check(row["minutes"]==h and row["anchors"]==19 and row["typed"]["regression_ppm"]==0.)
        for mode in ("typed","typed_versus_archive","global_M1"):
            item = row[mode]
            q = item["baseline"]
            p = item["candidate"]
            check(abs(1e6*(p/q-1)-item["regression_ppm"])<1e-9)
            check((p<=1.02*q)==item["descriptive_only"])
    check(set(report["transfer"])==set(prior["tasks"]))
    for name,v in report["transfer"].items():
        original = prior["tasks"][name]
        check(set(v["shared"])==set(original["protected"]))
        for key,cells in v["shared"].items():
            m,a = key.split(".")
            check(v["losses"][m][a]==original["protected"][key]["full"][:3])
            for i,r in enumerate(cells):
                base = anchors[i]["typed"]["baseline"]
                check(r["rows"]==156 and 0<=r["shared_regressions"]<=156)
                check(r["legacy_regressions"]==156*int(anchors[i]["archive"]>1.02*base))
                count["shared_regressions"] += r["shared_regressions"]
                count["legacy_regressions"] += r["legacy_regressions"]
                count["rows"] += 156
    check(dict(count)==report["cost"])
    return dict(count)


def dispatch(kind,minutes,record,predecessor,x=None,j=None):
    check(minutes in SCHEDULE)
    k = SCHEDULE.index(minutes)
    if kind=="recovery":
        check(x is None and type(j) is int and 0<=j<628)
        return WORD.unpack_from(record,4*(3*j+k))[0]
    check(kind=="old" and j is None and x is not None and len(x)==1024)
    w = predecessor[k]
    return min(15/16,max(1/16,WORD.unpack(WORD.pack(math.sumprod(w[:-1],x)+w[-1]))[0]))


def replay(args,report,prior):
    b = report["old"]
    recorded = get(args.out/"recorded",b["archive_hash"])
    previous = get(args.out/"predecessor",b["precursor_hash"])
    w = list(W.iter_unpack(previous))
    receipt = json.loads(get(args.old/"ISSUED.json",FILES["issued"]))
    stream = get(args.old/"stream"/"sealed.bin",receipt["receipt"]["stream"])
    for j in range(628):
        for i,h in enumerate(SCHEDULE):
            q = Struct("<d").unpack_from(stream,j*2912+72+936*i+111*8)[0]
            check(q==dispatch("recovery",h,recorded,w,j=j))
    views = [[] for _ in SCHEDULE]
    for j in range(31,628,32):
        data = get(args.old/"stream"/("anchor_"+str(j)+".bin"),
                   receipt["retention"]["anchors"][str(j)])
        for i,h in enumerate(SCHEDULE):
            x = HIDDEN.unpack_from(data,4*1024*(9+i))
            if j==63:
                check(W.unpack_from(data,4*(12288+1025*(9+i)))==w[i])
            views[i].append((x,dispatch("old",h,None,w,x=x)))
    checks = 0
    calls = 0
    for name,case in report["transfer"].items():
        shadow = get(args.out/(name+".proposals"),case["archive"])
        actual = get(args.private/(name+".rows"),prior["tasks"][name]["rowinfo"]["sha256"])
        check(len(shadow)==case["bytes"]==A.size*8424 and len(actual)==600*8424)
        for n in range(8424):
            check(shadow[n*A.size:(n+1)*A.size]==actual[600*n:600*n+A.size])
            k = n%3
            calls += 1
            for x,v in views[k]:
                check(dispatch("old",SCHEDULE[k],None,w,x=x)==v)
                checks += 1
    bad = [lambda:verify(recorded[:-1],b["archive_hash"]),
           lambda:verify(previous[1:]+previous[:1],b["precursor_hash"]),
           lambda:dispatch("recovery",10,recorded,w,j=628),
           lambda:dispatch("recovery",10,recorded,w,x=views[0][0][0],j=1),
           lambda:dispatch("old",10,recorded,w,j=1),
           lambda:dispatch("old",20,recorded,w,x=views[0][0][0]),
           lambda:dispatch("old",60,recorded,w,x=[0.]*20)]
    for f in bad:
        try:
            f()
        except ValueError:
            continue
        raise ValueError("invalid cross-domain access")
    return dict(archive_reads=628*3,cold_old_reads=checks,proposals=calls,
                prefix_bytes=calls*A.size,negative_cases=len(bad))


def main():
    cli = argparse.ArgumentParser()
    for name in ("result","prior","old","private","out"):
        cli.add_argument("--"+name,type=Path,required=name in ("result","prior"))
    args = cli.parse_args()
    r = json.loads(get(args.result,FILES["current"]))
    q = json.loads(get(args.prior,FILES["prior"]))
    summary = {"retired":public(r,q)}
    if args.out:
        summary["private"] = replay(args,r,q)
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
