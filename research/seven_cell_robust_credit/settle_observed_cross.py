"""Compare physical records, the independent reconstruction, and local repeat."""
import json
from pathlib import Path
import sys

from cache_tasks import HERE,require
from deferred_compare import receipt
from settle_crosscheck import strict_ns
from settle_observed_check import canonical,digest,reconstruct,wire
from settle_payer_review import read


def check(archive=None):
    build = read("observed_build")
    require(build["before"]==read("manifest_build")["sha"] and
            build["profile"]==read("manifest_build")["profile"],"build chain")
    for file,sha in build["source"].items():
        require(digest((HERE.parents[1]/file).read_bytes())==sha,"test source")
    old,suite = read("prepaid_suite"),read("observed_suite")
    require(dict(old,sha=build["sha"])==suite and len(suite["passed"])==24,"suite")
    negatives = read("observed_test")
    local = read("observed_local")
    require(len(negatives)==len(local)==2,"partitions")
    summary = {}
    for i,mode in enumerate(("clock","value")):
        receipt(mode)
        test = negatives[i]
        ref = json.loads((HERE/f"deferred_{mode}.json").read_bytes())
        require(test["mode"]==mode and len(test["checks"])==test["refused"]==29,"negative checks")
        ac,b = [read("observed_"+k+"_"+mode) for k in ("ac","b")]
        require(ac["role"]=="AC" and b["role"]=="B" and
                ac["mode"]==b["mode"]==mode and ac["binary"]==build["sha"],"roles")
        require(all(ac[k]==b[k] for k in ("channel","stamps","manifest")),"exchange")
        require(len(set(ac["stamps"]))==len(ac["stamps"])==8 and all(map(canonical,ac["stamps"])),
                "observation stamps")
        require(set(ac["counts"])==set("AC") and set(b["counts"])=={"B"},"partitions")
        counts = dict(ac["counts"],**b["counts"])
        require([counts[p] for p in "ABC"]==[list(t) for t in zip(
                *(ref[k] for k in ("calls","hits","reads","loss")),strict=True)],"original totals")
        require(ac["observed"]==80 and ac["receipts"]==[s["receipts"] for s in ref["slots"]],"uses")
        outcome = dict(adopt_good=0,adopt_bad=0,hold_good=0,hold_bad=0,unchanged=0)
        for slot,s in enumerate(ref["slots"]):
            paired = s["events"][6:16]
            margin = sum(v[1] if i%2==0 else -v[1] for i,v in enumerate(paired))
            require(s["events"][16][0]==int(margin>2)==ac["receipts"][slot]-6,"decision")
            proposed = paired[0][0]
            require([z[0] for z in paired]==[proposed,0]*5,"fixed candidate and parent")
            if not proposed:
                outcome["unchanged"] += 1
            else:
                action,hit = s["events"][16]
                outcome[("adopt_" if action else "hold_")+("good" if hit else "bad")] += 1
        require(sum(outcome.values())==8,"C classification")
        sample = local[i]
        require(sample["same_host"] is True and sample["counts"]==counts and
                all(sample[k]==ac[k] for k in ("mode","transcript","binary")),"local")
        require(not set(sample["stamps"]).intersection(ac["stamps"]),"different receipts")
        remote,service,elapsed,callbacks = ac["exchange_ns"],b["service_ns"],ac["elapsed_ns"],ac["roundtrip_ns"]
        for v,n in [(remote,16),(service,16),(elapsed,8),(callbacks,80)]:
            strict_ns(v,n)
        require(all(y<=x for x,y in zip(remote,service,strict=True)) and
                all(sum(remote[2*j:2*j+2])+sum(callbacks[10*j:10*j+10])<=t for j,t in enumerate(elapsed)),
                "accounting")
        if archive:
            for measurement in (ac,sample):
                x = reconstruct(archive,mode,measurement["stamps"])
                require(all(x[k]==measurement[k] for k in ("channel","transcript")),"replication")
            require(digest(wire([mode,[r[3:8] for r in x["ids"]]]))==ac["manifest"],"manifest")
        scored = sum(v[0] for v in counts.values())
        summary[mode] = dict(counts=counts,next_item=outcome,adopt=ac["receipts"].count(7),retain=ac["receipts"].count(6),
                             actual=scored+ac["observed"],terminal_records=2*(scored+ac["observed"]),
                             unlabelled=ac["observed"],scored=scored,remote_calls=len(remote),
                             exchange_ns=sum(remote),max_exchange_ns=max(remote),service_ns=sum(service),
                             slot_ns=sum(elapsed),max_slot_ns=max(elapsed),under_4s=sum(x<=4*10**9 for x in elapsed))
    return summary


if __name__=="__main__":
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
