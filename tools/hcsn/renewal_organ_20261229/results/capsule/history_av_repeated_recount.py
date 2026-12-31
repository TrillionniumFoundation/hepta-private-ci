"""Independent exact recount and joint consistency of anonymous five-person summaries."""
from itertools import combinations_with_replacement
from fractions import Fraction as Q
from pathlib import Path
import sys,hashlib,json

def demand(x):
    if not x: raise ValueError("recount mismatch")

def whole(x):
    v = int(round(x))
    demand(abs(v-x)<1.e-9)
    return v

def realizable(fine,controls,target,signs):
    up,down,eq = signs
    states = {(0,0,0)}
    for value in fine:
        states = {(s+k,a+(value>k),b+(value<k)) for s,a,b in states for k in controls
                  if s+k<=target and a+(value>k)<=up and b+(value<k)<=down}
    return (target,up,down) in states and up+down+eq==5

def check_group(summary):
    # Pair decisions have scores 0, 1/2 or 1. A participant's mean is a multiple of 1/4.
    counts = {k:whole(v*20) for k,v in summary["sums"].items()}
    ties = counts["tie"]//10
    demand(10*ties==counts["tie"])
    consistent = 0
    for fq in combinations_with_replacement(range(5),5):
        if sum(fq)*5!=counts["fine"]:continue
        mandatory = sum(v%2 for v in fq)
        if not mandatory<=ties<=mandatory+2*fq.count(2) or (ties-mandatory)%2:continue
        f = [5*v for v in fq]
        if all(realizable(f, [10] if k=="chance" else range(21) if k=="phase" else range(0,21,5),
                          50 if k=="chance" else counts[k], signs) for k,signs in summary["tests"].items()):
            consistent+=1
    demand(consistent>0)
    return counts

def recount(root,official):
    data=json.loads(official.read_bytes())
    copies=[]
    counts=[]
    for j in range(4):
        f=root/("history_av_repeated_%d.json"%j)
        b=f.read_bytes()
        demand(data["blocks"][f.name]==hashlib.sha256(b).hexdigest())
        g=json.loads(b)["summary"]
        counts.append(check_group(g))
        copies.append(g["tests"])
    for k,rates in data["rates"].items():
        values=[z[k] for z in counts]
        for label,t in zip(("first","second","all"),(values[:2],values[2:],values)):
            demand(rates[label]==float(Q(sum(t),100*len(t))))
    stats={}
    for k in ("chance","phase","static","unprojected"):
        p,n,t=map(sum,zip(*(r[k] for r in copies)))
        worlds=1<<(p+n)
        tail=sum(1 for mask in range(worlds) if mask.bit_count()>=p)
        prob=Q(tail,worlds)
        results=data["comparisons"][k]
        demand(Q(results["exact_p"])==prob and results["p"]==float(prob))
        demand((p,n,t)==tuple(results[q] for q in ("positive","negative","ties")))
        diff=[z["fine"]-(z[k] if k!="chance" else 50) for z in counts]
        for label,part in zip(("first","second","delta"),(diff[:2],diff[2:],diff)):
            demand(results[label]==float(Q(sum(part),100*len(part))))
        good=80*tail<=worlds and sum(diff[:2])>0 and sum(diff[2:])>0
        demand(good==results["passed"])
        stats[k]=dict(worlds=worlds,tail=tail,passed=good)
    demand(data["passed"]==all(r["passed"] for r in stats.values()))
    demand(data["ordered_match"]==(stats["chance"]["passed"] and stats["phase"]["passed"]))
    demand(data["incremental"]==(stats["static"]["passed"] and stats["unprojected"]["passed"]))
    return dict(groups_checked=4,joint_marginal_feasibility=True,matched=True,enumeration=stats,
                statement="Recounts published anonymous summaries. No media or per-pair data accessed.")

if __name__=="__main__":
    result=recount(Path(sys.argv[1]),Path(sys.argv[2]))
    raw=(json.dumps(result,sort_keys=True,indent=1)+"\n").encode()
    Path(sys.argv[3]).open("xb").write(raw)
    print(hashlib.sha256(raw).hexdigest())
