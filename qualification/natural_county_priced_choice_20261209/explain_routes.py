"""Reconstruct margins from the frozen five-weight head without refitting."""
import csv
from decimal import Decimal
import io
import json
import math
from pathlib import Path
import sys
import tarfile
from collections import Counter

archive=Path(sys.argv[1])
with tarfile.open(archive) as ar:
    def raw(key):return ar.extractfile(key).read().decode()
    cases=json.loads(raw("qualification/cases.json"))
    arms=json.loads(raw("measurements/ordinary.json"));head=json.loads(raw("measurements/router.json"))
    amounts={r["id"].zfill(5):int(Decimal(r["rate"])*10000) for r in csv.DictReader(io.StringIO(raw("qualification/county-source.tsv")),delimiter="\t")}
train=[amounts[c[k]] for c in cases if c["fold"]=="train" for k in ("first","second")]
rows=[];groups={}
for c in cases:
    if c["fold"]!="test":continue
    k=c["id"];a,b=c["first"],c["second"];x,y=amounts[a],amounts[b];lo=y//400*400;hi=lo+399
    direction=c["direction"]
    def win(v):
        if x==v:return min(a,b)
        return a if (x>v)==(direction=="higher") else b
    stop=arms["never"][k]["choice"];correct=arms["always"][k]["choice"];unknown=arms["unresolved"][k]["read"]
    pos=min(2,max(-1,(x-lo)/(hi-lo)));v=[float(unknown),pos,abs(pos-.5),1 if direction=="higher" else -1,math.log1p(hi)/10]
    score=head["bias"][0]+sum(w[0]*(z-m)/s for w,z,m,s in zip(head["weights"],v,head["mean"],head["scale"]))
    assert (unknown and score>.2)==arms["learned"][k]["read"]
    support=[u for u in train if lo<=u<=hi]
    if not support:continue
    probability=sum(win(u)!=stop for u in support)/len(support)
    read=probability>.2
    rows.append(dict(unknown=unknown,gain=int(stop!=correct),model=score,prior=probability,empirical_read=read,learned_read=arms["learned"][k]["read"],bin=lo))
    g=groups.setdefault(str(lo),Counter())
    g.update(n=1,unknown=int(unknown),true_gain=int(stop!=correct),learned_read=int(arms["learned"][k]["read"]),empirical_read=int(read),learned_unneeded=int(arms["learned"][k]["read"] and stop==correct),prior_unneeded=int(read and stop==correct))
def stats(rs):
    if not rs:return {"n":0}
    mean=lambda xs:sum(xs)/len(xs)
    return {"n":len(rs),"gain":sum(r["gain"] for r in rs),
            "model_score_range":[min(r["model"] for r in rs),max(r["model"] for r in rs)],
            "mean_model_score":mean([r["model"] for r in rs]),"mean_prior":mean([r["prior"] for r in rs]),
            "model_brier_raw":mean([(r["model"]-r["gain"])**2 for r in rs]),"prior_brier":mean([(r["prior"]-r["gain"])**2 for r in rs])}
out={"all_with_training_support":stats(rows),"unresolved_with_training_support":stats([r for r in rows if r["unknown"]]),
     "learned_only_disagreements":stats([r for r in rows if r["learned_read"] and not r["empirical_read"]]),
     "prior_only_disagreements":stats([r for r in rows if not r["learned_read"] and r["empirical_read"]]),
     "by_lower_bound_bps":groups}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
