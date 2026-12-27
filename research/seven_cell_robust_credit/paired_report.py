"""Recompute matched service, commit, payment and full-path totals with original audits."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

from deferred_check import wire
from meter_report import payments,negative,OPS
from paired_setup import ARMS,BUILD,HERE,check,install,sha
from panel_compare import records,load,YEARS
from settle_timing_report import MAX,MEASURE,stages


def interrupted():
    a,b = (load("paired_abort_"+k) for k in ("ac","b"))
    prior = load("paired_abort_relay")
    check([(r["year"],r["arm"]) for r in prior]==[
        (2013,"double"),(2013,"single"),(2014,"single"),(2014,"double"),(2015,"double"),(2015,"single")])
    check([r["complete"] for r in prior]==[True]*5+[False])
    check(a["finished"]==b["finished"] and len(a["finished"])==5)
    check({(k,y):v for k,y,v in a["finished"]}=={(r["arm"],r["year"]):r["channel"] for r in prior[:5]})
    last = prior[-1]
    check(last["phase"]=="running" and len(last["wait_ns"])==13)
    check(a["failure"]["slot"]==6 and a["failure"]["b_calls"]==60)
    check(a["A"]["visible"]==42 and a["C"]["visible"]==6)
    check(b["B"]["visible"]==b["B"]["rows"]==70 and b["B"]["charged"]==20)
    check(b["B"]["paid_records"]==[20,20] and b["B"]["physical_bytes"]==160)
    check(b["copied_replays"]=={"Group":7,"AtomicAbstain":7})
    raw = b["commits"]["rows"]
    check(len(raw)==7 and sum(t[1] for t in raw)==20)
    for i,row in enumerate(raw):
        check(row[0]==i and row[1] in (0,5))
        check(len(row[-1])==1+int(bool(row[1])))
        check(0<sum(row[-1])<=row[2]<=last["wait_ns"][2*i])
    return dict(groups=5,late_commits=[x[0] for x in raw if sum(x[-1])>MAX],
                final_wait=last["wait_ns"][-1],confirmed_by_ac=60,visible_by_b=70,
                visibility_gap=10,final_slot=6)


def check_arm(base,arm,relay):
    tag = "paired_"+arm
    output = base/arm
    check(install(HERE,output)["build"]==BUILD)
    # Re-map only the input names in a throwaway copy of the existing suite.
    for k in ("ac_early","ac_late","b_early","b_late"):
        (output/("meter_"+k+".json")).write_bytes((HERE/(tag+"_"+k+".json")).read_bytes())
    (output/"meter_relay.json").write_bytes(wire(relay))
    prior = json.loads(subprocess.check_output([sys.executable,"-B","-S","peer_report.py"],cwd=output))
    check(prior["negative"]==12 and prior["report"]["slots"]==96)
    ac,b,log = records(tag,"ac"),records(tag,"b"),load(tag+"_journal")
    faults = negative(b[0],base)
    check(faults==11)
    names = ("full","exchange","wait","service","settlement","commit","payment","other_b",
             "abstain_settle","abstain_commit","paid_settle","paid_commit","cpu_settle",
             "cgroup_use_us","cgroup_throttle_us","on_time","max","commits","no_read","reads")
    years,late = [],[]
    physical = {key:0 for key in OPS}
    binary = load("paired_build")["change"]["sha"]
    stream = zip(YEARS,relay,ac,b,log,records("routed2_default","ac"),
                 records("routed2_default","b"),strict=True)
    for y,r,a,z,t,old,ref in stream:
        src = a["result"]
        peer = z["result"]
        check(t["year"]==r["year"]==y and r["arm"]==arm)
        check(r["phase"]=="complete" and src["binary"]==binary)
        for now,other,which in ((src,old["result"],"ac"),(peer,ref["result"],"b")):
            for k in ["mode","role","cases","counts"]+(["protocol"] if which=="ac" else []):
                check(wire(now[k])==wire(other[k]))
        check(sha(wire(t["entry"]))==t["source"] and t["entry"]["arm"]==arm)
        clock = t["entry"]["rows"]
        paid = payments(z,base)
        check(len(clock)==8 and list(paid)==[e["panel"] for e in ref["payments"]])
        agg = dict.fromkeys(names,0)
        for i,item in enumerate(clock):
            slot,n,elapsed,cpu,use,throttled,commits = item
            check(slot==i and n==(5 if i in paid else 0))
            check(len(commits)==(1 if arm=="single" and n==0 else 2))
            check(all(type(q)==int and q>=0 for q in (cpu,use,throttled,elapsed,*commits)))
            interval = slice(2*i,2*i+2)
            total = src["elapsed_ns"][i]
            exchange = sum(src["exchange_ns"][interval])
            wait = sum(r["wait_ns"][interval])
            times = peer["service_ns"][interval]
            service = sum(times)
            ipc = z["ipc"][i][0]
            event = paid.get(i)
            ops = {k:sum(v[0] for v in event["measures"][k]) if event else 0 for k in OPS}
            for k in OPS:
                physical[k] += ops[k]
            transaction = sum(commits)
            check(total>=exchange>=wait>=service>=times[0]>=elapsed>=transaction+ipc)
            check(ipc>=(event["wall"] if event else 0)>=sum(ops.values()))
            check(transaction>0 and total==sum(stages(a["wire_ns"][i],total)))
            if total>MAX:
                late.append(dict(year=y,slot=i,total=total,exchange=exchange,service=service,
                                 settle=elapsed,commit=transaction,payment=ipc,wait=wait,
                                 cpu=cpu,throttle_us=throttled,
                                 stages=dict(zip(MEASURE,stages(a["wire_ns"][i],total),strict=True))))
            vals = (total,exchange,wait,service,elapsed,transaction,ipc,service-transaction-ipc,
                    elapsed if not n else 0,transaction if not n else 0,elapsed if n else 0,
                    transaction if n else 0,cpu,use,throttled,int(total<=MAX),0,len(commits),int(not n),n)
            for k,count in zip(names,vals,strict=True):
                agg[k] += count
            agg["max"] = max(agg["max"],total)
        years.append(dict(year=y,**agg))
    sums = {k:sum(v[k] for v in years) for k in names}
    sums["max"] = max(v["max"] for v in years)
    check(sums["no_read"]==57 and sums["reads"]==195)
    check(sums["commits"]==(192 if arm=="double" else 135))
    check(sums["full"]==prior["report"]["full_ns"])
    check(sums["on_time"]==96-len(late)==prior["report"]["on_time"])
    keys = ("counts","outputs","restores","records","receipts","categories")
    return dict(years=years,sums=sums,late=late,network=prior["network"],payment_ops=physical,
                functional={k:prior["report"][k] for k in keys},negative=[prior["negative"],faults])


def report():
    relay = load("paired_live_relay")
    check([(r["year"],r["arm"]) for r in relay]==[
        (y,arm) for y in YEARS for arm in (ARMS if y%2 else ARMS[::-1])])
    check(len({x["channel"] for x in relay})==24 and all(x["complete"] for x in relay))
    check(not set(x["channel"] for x in relay).intersection(
        x["channel"] for x in load("paired_abort_relay") if x["complete"]))
    with TemporaryDirectory() as temp:
        runs = {arm:check_arm(Path(temp),arm,[x for x in relay if x["arm"]==arm]) for arm in ARMS}
    a,b = (runs[k] for k in ARMS)
    check(a["functional"]==b["functional"])
    diffs = {}
    for key in ("full","abstain_settle","abstain_commit","paid_settle","paid_commit",
                "service","payment","commit","settlement","exchange","other_b"):
        values = [i[key]-j[key] for i,j in zip(a["years"],b["years"],strict=True)]
        wins = sum(q>0 for q in values)
        check(sum(values)==a["sums"][key]-b["sums"][key])
        diffs[key] = dict(delta=values,total=sum(values),wins=wins,double_first=sum(values[::2]),
                          single_first=sum(values[1::2]),stable=wins>=10 and sum(values)>0)
    return dict(arms=runs,double_minus_single=diffs,interrupted=interrupted(),
                stable_abstain=diffs["abstain_settle"]["stable"],
                stable_total=diffs["full"]["stable"] and len(b["late"])<=len(a["late"]),
                deadline={k:len(v["late"])==0 for k,v in runs.items()},relay=sha(wire(relay)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(report()))
