"""Compare live replay against the original selection, accounting and cold-use protocol."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from deferred_check import wire
from fremont_reference import YEARS,recorded
from fremont_series import account,completed,reconstruct
from scale_audit import check
from settle_observed_check import canonical
from settle_split_check import digest
from settle_timing_report import LIMITS,MAX,MEASURE,stages


def export(dest,years):
    from fremont_timing import audit
    for y in years:
        item = json.loads((dest/f"{y}.json").read_bytes())
        for k,v in audit(dest,y).items():
            check(wire(v)==wire(item[k]))
        yield item


def report(batch,folder,*,build=None):
    old = {x["year"]:x for x in recorded("fremont_relay.json") if x["status"]=="complete"}
    cases = recorded("fremont_offline.json")["cases"]
    counts,clock,measured = [],[],[]
    unique = set()
    missed,marked,yearly = [],Counter(),{}
    check([r["year"] for r in batch]==list(YEARS))
    for row in batch:
        y = row["year"]
        a,b = row["actor"],row["judge"]
        check(row["variant"]=="grouped" and row["limits"]==LIMITS and row["cpu"]==batch[0]["cpu"])
        check(len(row["cpu"])==1 and type(row["cpu"][0])==int and row["cpu"][0]>=0)
        state = row["after"]
        check(state["memory.peak"]<=2147483648 and state.get("memory.swap.peak",0)==0)
        check(state.get("pids.peak",256)<=256 and state["usage_usec"]>row["prior"]["usage_usec"])
        stamps = a["stamps"]
        check(len(set(stamps))==8 and unique.isdisjoint(stamps) and all(map(canonical,stamps)))
        unique.update(stamps)
        check(canonical(a["channel"]))
        item = dict(year=y,status="complete",frames=32,channel=a["channel"],stamps=stamps)
        check(row.get("build")==build)
        cost,times = completed(item,a,b,build=build)
        for k,now in (("ac",a),("b",b)):
            before = recorded("fremont_"+k+"_"+old[y]["file"]+".json")[str(y)]
            keys = ["mode","role","cases","counts"]+(["protocol"] if k=="ac" else [])
            if k=="ac":
                check(before["binary"]==recorded("settle_observed_build.json")["sha"])
                if build is None:
                    check(before["binary"]==now["binary"])
            check(all(wire(before[key])==wire(now[key]) for key in keys))
        if folder is not None:
            reconstruct(folder,item,a,b)
        counts.append(cost)
        check(sum(a["elapsed_ns"])<row["wall_ns"])
        for i,((t,exchange,service),values) in enumerate(zip(times,row["wire_ns"],strict=True)):
            parts = stages(values,t)
            check(parts[2]>=a["exchange_ns"][2*i] and parts[4]>=a["exchange_ns"][2*i+1])
            reference = cases[8*(y-YEARS.start)+i]
            check([reference[k] for k in ("year","slot","proposed","margin","adopted")]==[y,i,*a["cases"][i]])
            marked[reference["kind"]] += 1
            if t>MAX:
                missed.append([y,i,t,exchange,service])
            measured.append(parts)
            clock.append(t)
        yearly[y] = dict(timely=sum(t<=MAX for t,d,s in times),max_ns=max(t for t,d,s in times),
                         total_ns=sum(a["elapsed_ns"]),cost=cost,channel=item["channel"])
    n = len(clock)
    total = account(counts)
    check(total==recorded("fremont_series.json")["completed"])
    ok = bool(marked["adopt_good_good"] and marked["hold_good_good"] and len(unique)==n==96)
    return dict(hash=digest(wire(batch)),years=yearly,counts=total,slots=n,categories=marked,
                outputs=27*n,restores=2*n,records=54*n,receipts=6*n+total["C"][2],missed=missed,
                on_time=n-len(missed),min_ns=min(clock),max_ns=max(clock),median_ns=median(clock),
                full_ns=sum(clock),operational_same_host=ok,timely=ok and not missed,
                without_exchange_late=sum(t-d>MAX for _,_,t,d,s in missed),
                phase_ns=dict(zip(MEASURE,map(sum,zip(*measured)),strict=True)))


if __name__=="__main__":
    args = sys.argv[1:]
    if args[:1]==["export"]:
        start,end = map(int,args[2:])
        sys.stdout.buffer.write(wire(list(export(Path(args[1]),range(start,end)))))
    else:
        rows = recorded("fremont_time_early.json")+recorded("fremont_time_late.json")
        print(json.dumps(report(rows,Path(args[0]) if args else None),indent=2,sort_keys=True))
