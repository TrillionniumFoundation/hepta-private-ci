"""Recompute all charges and exponential utility from disjoint terminal counts."""
from hashlib import sha256
from pathlib import Path
import json
import math
import sys

from judge import PIN,must
from program import ARMS,FEES,digest


def read(path):
    return json.loads(path.read_bytes())


def verify_counts(s,solo=None):
    calls,hits=s["calls"],s["hits"]
    groups=[]
    n=s["n"]
    cost=0
    for j,(f,k,r) in enumerate(zip(FEES,calls,hits,strict=True)):
        if solo!=None and solo!=j:
            must(k==r==0,"unrequested action")
            continue
        cost+=f
        later=calls[j+1] if j<3 else 0
        must(0<=r<=k and k-r>=later,"continuations")
        groups.extend([(r,16-cost),(k-r-later,-cost)])
    must(n==sum(count for count,v in groups) and sum(hits)==s["done"],"conservation")
    net=sum(count*v for count,v in groups)
    must(s["spent"]==sum(k*f for k,f in zip(calls,FEES,strict=True))
         and net==16*sum(hits)-s["spent"]==s["net_ticks"] and s["net"]==net/(16*n),"price")
    ce=-math.log(math.fsum(k*math.exp(-v/16.) for k,v in groups)/n)
    must(abs(ce-s["ce"])<1e-13,"risk")


def review(source,selftest=False):
    results=read(source/"summary.json")
    inp=results["protocol"]
    must(inp["input"]==("unit-only" if selftest else PIN),"input")
    must(inp["weights"]["tensors"]==208 and inp["weights"]["rollback"]==inp["weights"]["parent"],
         "physical")
    current=digest(inp)
    checked=0
    split=[]
    for phase,lock in zip(("adapt","held"),results["locks"],strict=True):
        group=read(source/(phase+".json"))
        must(group["root"]==current and digest(group)==lock,"phase")
        current=lock
        split.append(group["size"])
        for name in ARMS:
            record=group["active"][name]
            closed=group["sealed_bank_digest"][name]
            must(record["end_sha"]==closed,"seal")
            if phase=="held":
                must(record["start_sha"]==closed and record["probe_spend"]==0 and
                     not record["reached"].get("columns_written"),"holdout mutation")
            elif name=="probe":
                must(record["start_sha"]==closed,"probe learned")
            must(record["worker"]["calls"]==results["stages"][phase]["summary"][name]["calls"],
                 "calls")
            must(record["probe_spend"]<=group["size"],"cap")
        for i,label in enumerate("ABCD"):
            verify_counts(results["solo"][phase][label],i)
            checked+=1
    must(sum(split)==results["source_unique"] and not results["overlap"],"data split")
    stats=results["stages"]
    for phase,report in stats.items():
        main=report["summary"]["main"]
        for arm,s in report["summary"].items():
            verify_counts(s)
            checked+=1
            if phase=="combined":
                for name in ("done","spent","net_ticks","n"):
                    must(s[name]==sum(stats[z]["summary"][arm][name] for z in ("adapt","held")),
                         "combined")
            if arm=="main":
                continue
            v=report["main_minus"][arm]
            must(v["extra"]-v["lost"]==main["done"]-s["done"]
                 and v["extra_spend"]-v["saved"]==main["spent"]-s["spent"]
                 and v["net_tick_difference"]==main["net_ticks"]-s["net_ticks"],"pair")
    expected={}
    for name,row in stats["held"]["summary"].items():
        if name=="main":
            continue
        h,c=stats["held"]["summary"],stats["combined"]["summary"]
        expected[name]=(h["main"]["net"]>row["net"] and h["main"]["ce"]>row["ce"]
                        and c["main"]["net"]>c[name]["net"])
    must(results["decision"]["physical_gain"]==expected.pop("compact") and
         results["decision"]["expand"]==all(expected.values()),"gate")
    return dict(aggregate_checks=checked,phases=split,summary_digest=digest(results),
                publishable_aggregate_only=True,unit_fixture=selftest,net_gate=all(expected.values()),
                physical_gain=results["decision"]["physical_gain"])


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1]),sys.argv[2:]==["--selftest"]),sort_keys=True,indent=2))
