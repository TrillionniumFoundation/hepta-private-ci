"""Audit the recorded schedule and comparisons using standard Python only."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
WIDTHS=(4,8,16,32)
SEEDS=(2963,2965,2967)
FILES=("version_bound.py","split_route.py","split_trial.py","split_review.py","SPLIT_PLAN.md",
       "edit_solve.py","edit_trial.py","shared_tokens.py","carry_host.py","transfer_input.py",
       "transfer_sources.json","transfer_collect.py")


def check(v):
    if not v:
        raise ValueError("inconsistent split trial")


def origin(path):
    return next(p/path for p in (HERE,HERE.parent,HERE.parent/"hcsn_edit",HERE.parent/"telecom_transfer")
                if (p/path).is_file())


def verify_graph(stage,key,before,old):
    # Track each sender separately. Search for the last completed version before a given read.
    m=stage["width"]
    n=m//4
    t=stage["graph"][key]
    edges=t["adj"]
    check(len(edges)==m)
    retained=0
    for i,pair in enumerate(edges):
        g=i//n
        if key=="fixed":
            wanted=[(i+n)%m,(i+2*n)%m]
        else:
            row=stage["ranking"][g]
            wanted=[]
            occupied={g}
            for j in sorted(range(m),key=row.__getitem__):
                if j//n not in occupied:
                    wanted.append(j)
                    occupied.add(j//n)
                if len(wanted)==2:
                    break
        check(wanted==pair)
        if old:
            retained+=sum(j//2 in old[i//2] for j in pair)
    check(retained==t["parents_retained"])
    counts=Counter(j for pair in edges for j in pair)
    check(len(counts)==t["senders"] and max(counts.values())==t["peak"] and t["edges"]==2*m)
    check(t["events"]==12*m and t["bytes_full"]==12*m*2*33*256*8)
    start=[Fraction(1)]*4 if not before else [before[i//2] for i in range(m)]
    check(max(start)==Fraction(t["initial_mass"]))
    hist=[[(0,x)] for x in start]
    delay=0
    for tick in range(12*m):
        i=(tick+tick//m)%m
        current=Fraction()
        for j in edges[i]:
            read=max(0,tick-((tick+3*i+5*j)%4))
            delay=max(delay,tick-read)
            current+=next(x for step,x in reversed(hist[j]) if step<=read)/4
        hist[i].append((tick+1,current))
    final=[series[-1][1] for series in hist]
    check(t["max_stale"]==delay and Fraction(t["end_mass"])==max(final))
    check(0<t["initial_separation"] and 0<=t["final_separation"]<=
          float(max(final))*t["initial_separation"]+1.e-10 and t["worst_excess"]<=1.e-10)
    check(0<=t["fixed_point_error"]<=2*t["residual"]+1.e-10 and t["residual"]>=0)
    return final,edges


def compare(scores,base):
    result=[]
    for a,b in zip(scores,base,strict=True):
        result.append([b[0]-a[0],a[1]-b[1]])
    return result


def quality(data):
    ok=[x>0 and y>=0 for x,y in data]
    check(len(data)==6)
    return dict(win=sum(ok),loss_only=sum(x>0 for x,y in data),hits_preserved=sum(y>=0 for x,y in data),
                minimum_delta=min(x for x,y in data),maximum_delta=max(x for x,y in data),
                hits_total=sum(y for x,y in data),panels=data)


def pair(t):
    check(len(t)==2)
    for (loss,hits),blocks in zip(t,(11,13),strict=True):
        check(isfinite(loss) and loss>0 and type(hits) is int and 0<=hits<=64*blocks)


def review(folder):
    meta=json.loads((folder/"circuit_meta.json").read_bytes())
    check(meta["plan"]=="4c8cf9909876c9c326760b6a920e92a1c4764d17" and
          meta["network"] is False and meta["independent_owners"]==0)
    check(meta["pins"]=={p:sha256(origin(p).read_bytes()).hexdigest() for p in FILES})
    check(meta["split"]["target_distinct"]==[11,13] and len(meta["files"])==3)
    records=[]
    for s in SEEDS:
        path=folder/f"circuit_{s}.json"
        check(sha256(path.read_bytes()).hexdigest()==meta["files"][path.name])
        one=json.loads(path.read_bytes())
        check(one["seed"]==s and len(one["stages"])==4)
        check(set(one["prior"])=={"original","pooled","adam8"})
        for p in one["prior"].values():
            pair(p)
        for key in ("fixed","learned"):
            before=old=None
            for m,u in zip(WIDTHS,one["stages"],strict=True):
                check(u["width"]==m and len(u["ranking"])==4)
                for row,valid in zip(u["ranking"],meta["split"]["validation"],strict=True):
                    check(len(row)==m and all(isfinite(e) and (e>0 if valid["usable"] else e==0)
                                               for e in row))
                before,old=verify_graph(u,key,before,old)
                for method in ("fixed","learned","local"):
                    pair(u["scores"][method])
                    check(len(u["members"][method])==m)
                    for p in u["members"][method]:
                        pair(p)
            r=one["revoke"][key]
            check(r["total"]==12+8+16+32+12*sum(WIDTHS) and 1<=r["invalidated"]<=r["total"]
                  and r["outputs"]==32)
        records.append(one)
    summary=[]
    for k,m in enumerate(WIDTHS):
        tests={}
        trace=[]
        members=[]
        for r in records:
            u=r["stages"][k]
            score=u["scores"]["learned"]
            bases={**r["prior"],"fixed":u["scores"]["fixed"],"local":u["scores"]["local"]}
            if k:
                bases["previous"]=r["stages"][k-1]["scores"]["learned"]
            for name,b in bases.items():
                tests.setdefault(name,[]).extend(compare(score,b))
            g=u["graph"]["learned"]
            trace.append({name:g[name] for name in ("senders","peak","parents_retained","end_mass",
                                                      "fixed_point_error","bytes_full","events")})
            members.extend([delta for item in u["members"]["learned"] for delta in compare(item,score)])
        mask=[all(tests[t][j][0]>0 and tests[t][j][1]>=0 for t in ("pooled","fixed","local"))
              for j in range(6)]
        summary.append(dict(width=m,simultaneous=sum(mask),panels=mask,trace=trace,
                            comparisons={n:quality(v) for n,v in tests.items()},
                            members_better=sum(x>0 and y>=0 for x,y in members),member_tests=len(members)))
    return dict(rows=summary,stages_qualified=sum(t["simultaneous"]==6 for t in summary),
                doubling_qualified=sum(t["comparisons"]["previous"]["win"]==6 for t in summary[1:]),
                split=meta["split"],revoke=[r["revoke"] for r in records])


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),sort_keys=True,allow_nan=False,separators=(",",":")))
