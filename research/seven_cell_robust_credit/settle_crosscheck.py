"""Read the public records from both hosts. Optionally reproduce every message from UCI."""
import json
from pathlib import Path
import sys

from cache_tasks import HERE,require
from deferred_compare import PINS,receipt
from settle_payer_review import read
from settle_split_check import IMAGE,digest,messages,wire


def strict_ns(values,n):
    require(len(values)==n and all(type(v)==int and v>0 for v in values),"durations")


def review(archive=None):
    suite = read("prepaid_suite")
    build = read("prepaid_build")
    require(build["sha"]==IMAGE==suite["sha"] and len(suite["passed"])==24,"program")
    require(read("prepaid_test")==[dict(mode=m,refused=17) for m in ("clock","value")],"negative cases")
    require(all(build[k]==read("release_build")[k] for k in ("profile","dependencies")),"configuration")
    totals = {}
    for mode in ("clock","value"):
        receipt(mode)
        raw = (HERE/f"deferred_{mode}.json").read_bytes()
        require(digest(raw)==PINS[mode],"source")
        ref = json.loads(raw)
        ac,b = read("ac_"+mode),read("b_"+mode)
        require(ac["mode"]==mode==b["mode"] and ac["binary"]==IMAGE and
                ac["role"]=="AC" and b["role"]=="B","roles")
        require(ac["channel"]==b["channel"] and ac["manifest"]==b["manifest"],"wire agreement")
        require(ac["transcript"]==ref["transcript"] and ac["receipts"]==
                [v["receipts"] for v in ref["slots"]],"Rust recovery")
        require(set(ac["counts"])==set("AC") and list(b["counts"])==["B"],"separation")
        counts = {**ac["counts"],**b["counts"]}
        require([counts[k] for k in "ABC"]==[list(v) for v in zip(
                *(ref[key] for key in ("calls","hits","reads","loss")),strict=True)],"both ledgers")
        remote = ac["exchange_ns"]
        service = b["service_ns"]
        elapsed = ac["elapsed_ns"]
        callbacks = ac["roundtrip_ns"]
        for v,n in [(remote,16),(service,16),(elapsed,8),(callbacks,80)]:
            strict_ns(v,n)
        require(all(s<=r for s,r in zip(service,remote,strict=True)),"owner time")
        require(all(sum(remote[2*j:2*j+2])+sum(callbacks[10*j:10*j+10])<=t
                    for j,t in enumerate(elapsed)),"coverage")
        if archive:
            _,ids,_,_,channel,fences = messages(archive,mode)
            require(channel==ac["channel"] and fences==ac["fences"] and
                    digest(wire([mode,[r[3:8] for r in ids]]))==b["manifest"],"offline reconstruction")
        totals[mode] = dict(counts=counts,adopt=ac["receipts"].count(7),retain=ac["receipts"].count(6),
                            remote_calls=len(remote),longest_exchange_ns=max(remote),
                            max_callback_ns=max(callbacks),max_slot_ns=max(elapsed),total_slot_ns=sum(elapsed),
                            service_ns=sum(service),exchange_ns=sum(remote))
    return totals


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
