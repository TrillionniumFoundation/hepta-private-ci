"""Reconcile public per-case measurements with the two ledgers' aggregate verification."""
from hashlib import sha256
import json

from cache_tasks import HERE,require
from settle_report import review


def read(name):
    return json.loads((HERE/("settle_"+name+".json")).read_bytes())


def compare():
    old = read("check")
    live = read("payer_check")
    failures = live["provider_crashes"]
    for key,hits,reads in [("read",7,2),("reply",8,1)]:
        item = failures[key]
        require(item["physical"]==reads and item["parallel"]==8 and item["reused"]==hits,"provider")
        require(item["provider_charge"]==item["scorer_charge"]==1,"fee")
    before = review()["per_machine"]
    physical = 0
    recalls = 0
    for row,ref in zip(live["scores"],old,strict=True):
        require(all(row[k]==ref[k] for k in ("case","mode","receipt")),"action output")
        require(row["billing"]==row["physical"]==ref["charged"],"payment")
        require(row["provider_retries"]==[v-x for v,x in zip(ref["physical"],row["billing"],strict=True)],
                "separate recoveries")
        physical += sum(row["physical"])
        recalls += sum(row["provider_retries"])
    require(physical==before["charges"] and physical+recalls==before["physical"],"counts")
    timing = {}
    for host,name in [("rog","replay_rog"),("pocket","fixture")]:
        times = {}
        for method,path in [("direct",name),("separate","payer_"+host)]:
            data = read(path)
            require(data["source"]=="fixture" and data["binary"] is None,"replay")
            elapsed = []
            for log,ref in zip(data["runs"],old,strict=True):
                require(all(log[k]==ref[k] for k in ("receipt","case","mode")),"observation")
                target = HERE/f'deferred_{ref["mode"]}.json'
                require(log["target"]==sha256(target.read_bytes()).hexdigest(),"source")
                require(len(log["times_ns"])==8 and all(type(t)==int and t>0 for t in log["times_ns"]),"time")
                elapsed.append(sum(log["times_ns"]))
            times[method] = elapsed
        timing[host] = times
    return dict(slot_sums_ns=timing,direct_reads=before["physical"],separate_reads=physical,
                billing=before["charges"],from_provider_record=recalls,upstream_crashes=failures)


if __name__=="__main__":
    print(json.dumps(compare(),sort_keys=True,indent=2))
