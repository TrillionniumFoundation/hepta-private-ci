"""Recheck the registered criteria, including every tie, from public integer sums."""
import json
from pathlib import Path
from prefix_session import ARMS,PLAN,N,B
from cohort_fit import TARGETS
from room_data import check,digest,encode
from site_data import HERE,read


def site(r):
    n=r["known"]
    check(0<=r["positive"]<=n<=N and len(r["balances"])==64,"denominators")
    for j in range(10):
        v=r["reads"][j]
        g=r["better_than_main"][j]
        h=r["worse_than_main"][j]
        check(0<=r["squared"][j]<=n*B and 2*N-n<=v<=2*N and
              g-h==r["reads"][8]-v and min(g,h)>=0 and g+h<=n and
              g<=2*N-v and h<=2*N-r["reads"][8],"read differences")
    check(r["better_than_main"][8]==r["worse_than_main"][8]==0,"main")
    for k in range(2):
        s,b=r["minimum"][k]
        changes,reverted,empty,limited,switched,zero_score=r["restrictions"][k]
        first=r["first_no_read_credit"][k]
        check(0<=s<=min(B,B+r["squared"][0]-r["squared"][k+8]) and
              0<=b<=min(2,2+r["reads"][0]-r["reads"][k+8]),"two guards")
        check(0<=limited<=reverted<=changes<=N and limited<=empty and
              0<=switched<=N-empty and 0<=zero_score<=N,"clipped actions")
        check((b==0)==(first is not None) and
              (empty==0 if first is None else 1<=first<=N and empty==N-first),"absorbed")


def adversary(rows,j,which=8):
    a=sum(x["squared"][j] for x in rows)
    b=sum(x["reads"][j] for x in rows)
    saved=b-sum(x["reads"][which] for x in rows)
    gain=a-sum(x["squared"][which] for x in rows)
    hits=sum(x["reads"][j]>x["reads"][which] and
             x["squared"][j]>x["squared"][which] for x in rows)
    n=sum(x["known"] for x in rows)
    return dict(brier=a/(B*n),reads=b,saved=saved,gain=gain/(B*n),joint=hits,
                accepted=bool(gain>0 and saved>0 and hits>=9))


def profile(rows,k):
    return dict(min_score_balance=min(x["minimum"][k][0] for x in rows),
                min_read_balance=min(x["minimum"][k][1] for x in rows),
                exhausted=sum(x["first_no_read_credit"][k] is not None for x in rows),
                **dict(zip(("clipped","reverted","time_without_reads","read_blocked","switched","time_without_score"),
                           map(sum,zip(*(x["restrictions"][k] for x in rows),strict=True)),strict=True)))


def run():
    ref=read(HERE/"cohort_review.json")
    doc=read(HERE/"prefix_result.json")
    meta=read(HERE/"prefix_ledger.json")
    check(doc["plan"]==PLAN==meta["protocol"] and doc["arms"]==meta["arms"]==list(ARMS)
          and doc["original"]==digest(encode(meta)) and doc["source"]==read(HERE/"cohort_freeze.json")["source"]
          and set(doc["tasks"])==set(TARGETS),"registration")
    tasks={}
    all_rows=[]
    for task,sites in doc["tasks"].items():
        summary=ref["tasks"][task]
        check(set(sites)==set(meta["records"][task]["stations"]) and len(sites)==12,"all sites")
        for name,row in sites.items():
            site(row)
            held=meta["records"][task]["stations"][name]
            check(sum(row["reads"])==held["reads"] and held["final"]==
                  [[B+row["squared"][0]-row["squared"][k],2+row["reads"][0]-row["reads"][k]]
                   for k in (8,9)],"trace ledger")
        rows=list(sites.values())
        all_rows.extend(rows)
        comparison={name:adversary(rows,j) for j,name in enumerate(ARMS)}
        for key in ARMS[:4]:
            expected=summary["comparison"]["local_parent" if key=="parent" else key]
            check(all(expected[k]==comparison[key][k] for k in ("brier","reads")),"unchanged base actions")
        passed=all(comparison[k]["accepted"] for k in ARMS[:3])
        tasks[task]=dict(passed=passed,comparison=comparison,guards=[profile(rows,j) for j in (0,1)],
                         raw_vs_local=adversary(rows,0,5),raw_vs_frozen=adversary(rows,4,5))
    n=N*48
    known=sum(r["known"] for r in all_rows)
    calls=doc["arithmetic"]["calls"]
    check(calls==dict(lag_shrink=5*n,niche_word=2*known) and not doc["arithmetic"]["rejected"]
          and doc["arithmetic"]==meta["arithmetic"] and doc["guard"]==meta["guard"]
          and doc["guard"]["rejected"]==0 and doc["guard"]["calls"]==
          n+sum(sum(r["restrictions"][0][i] for i in (1,4)) for r in all_rows),"guard count")
    success=sum(t["passed"] for t in tasks.values())
    total=sum(sum(r["reads"]) for r in all_rows)
    saved=sum(t["comparison"]["local"]["saved"] for t in tasks.values())
    return dict(tasks=tasks,success=success,passed=success>=3,n=n,known=known,forecasts=n*10,
                actual_preads=total,actual_bytes=total*16,native=sum(calls.values())+doc["guard"]["calls"],
                savings_vs_local=saved,logical_packet_bytes=48*896*4*2,logical_bytes_saved=saved*16,
                guards=[profile(all_rows,j) for j in (0,1)])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
