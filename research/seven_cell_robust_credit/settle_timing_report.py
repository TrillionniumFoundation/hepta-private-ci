"""Audit aggregate execution windows, payment identity, durable outcomes and restart records."""
import json
from pathlib import Path
from statistics import median
import sys

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_observed_check import canonical,reconstruct,run
from settle_split_check import digest


MAX = 4*10**9
LIMITS = {"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
ORDER = ("serial","resident","grouped")
MEASURE = ("assignment","A","observe","rescore","confirm","C","recovery","other")


def sequence(mode):
    if mode=="default":
        return [("clock","grouped")]
    check(mode in ("first","reverse"))
    return [(part,variant) for part in ("clock","value")
            for variant in (ORDER if (part=="clock")== (mode=="first") else ORDER[::-1])]


def stages(row,total):
    check(len(row)==60 and all(type(t)==int and t>=0 for t in row))
    ranges = [(0,1),(1,7),(7,17),(17,27),(27,28),(28,29),(29,30)]
    other = total-sum(row)
    check(other>=0)
    return [sum(row[2*a:2*b]) for a,b in ranges]+[other]


def audit(rows,mode,originals,seen,archive=None):
    check(len(rows)==len(sequence(mode)))
    out = {}
    for j,(r,(part,arm)) in enumerate(zip(rows,sequence(mode),strict=True)):
        original = originals[part]
        ac,b = r["actor"],r["judge"]
        check(r["limits"]==LIMITS and r["variant"]==arm and r["mode"]==part)
        check(ac["role"]=="AC" and b["role"]=="B" and ac["mode"]==b["mode"]==part)
        check(ac["channel"]==b["channel"] and ac["manifest"]==b["manifest"] and ac["stamps"]==b["stamps"])
        check(all(canonical(x) for x in ac["stamps"]+[ac["channel"],ac["fences"],ac["transcript"]]))
        check(len(set(ac["stamps"]))==8 and ac["observed"]==80 and len(b["service_ns"])==16)
        check(len(ac["exchange_ns"])==16 and len(ac["roundtrip_ns"])==80)
        check(ac["binary"]==original["binary"] and ac["transcript"]==original["transcript"])
        check(r["counts"]=={**ac["counts"],**b["counts"]}==original["counts"])
        check(ac["receipts"]==recorded(f"settle_observed_ac_{part}.json")["receipts"])
        check(all(t>0 for t in [r["run_ns"],r["setup_ns"],r["review_ns"]]))
        check(r["after"]["memory.peak"]<=2147483648 and r["after"].get("memory.swap.peak",0)==0)
        check(r["after"].get("pids.peak",256)<=256)
        if archive:
            proof = reconstruct(archive,part,b["stamps"])
            check(proof["channel"]==ac["channel"] and proof["transcript"]==ac["transcript"])
            check(ac["receipts"]==[x["receipts"] for x in proof["logs"]])
        keep = ac["elapsed_ns"]
        check(len(keep)==len(r["wire_ns"])==8 and all(type(t)==int and t>0 for t in keep))
        check(sum(keep)<r["run_ns"])
        seen.update(ac["stamps"])
        values = [stages(v,t) for v,t in zip(r["wire_ns"],keep,strict=True)]
        for i,v in enumerate(values):
            check(v[2]>=ac["exchange_ns"][2*i]>=b["service_ns"][2*i] and
                  v[4]>=ac["exchange_ns"][2*i+1]>=b["service_ns"][2*i+1])
        out[part+"_"+arm] = dict(phase_ns=dict(zip(MEASURE,map(sum,zip(*values)),strict=True)),
                                cpu_us=r["after"]["usage_usec"]-r["prior"]["usage_usec"],
                                service_ns=sum(b["service_ns"]),roundtrip_ns=sum(ac["exchange_ns"]),
                                work_ns=sum(keep),run_ns=r["run_ns"],elapsed=keep,peak=r["after"]["memory.peak"],
                                timely=sum(t<=MAX for t in keep),peak_ns=max(keep),total_receipts=sum(ac["receipts"]))
    return out


def export(folder,mode,z):
    rows = []
    for i,identity in enumerate(sequence(mode)):
        record = json.loads((folder/(str(i)+".json")).read_bytes())
        runpath = folder/str(i)
        check(record["actor"]==run(z,runpath/"actor") and record["judge"]==run(z,runpath/"judge"))
        check((record["mode"],record["variant"])==identity)
        rows.append(record)
    sys.stdout.buffer.write(wire(rows))


def summary(archive):
    original = {v["mode"]:v for v in recorded("settle_observed_local.json")}
    runs = {}
    unique = set()
    archive_hash = {}
    for k in ("default","first","reverse"):
        rows = recorded(f"settle_time_{k}.json")
        runs[k] = audit(rows,k,original,unique,archive)
        archive_hash[k] = digest(wire(rows))
    result = {}
    for arm in ORDER:
        entries = [runs[i][p+"_"+arm] for i in ("first","reverse") for p in ("clock","value")]
        measures = [t for record in entries for t in record["elapsed"]]
        check(len(measures)==32)
        charge = {k:sum(x[k] for x in entries) for k in
                  ("cpu_us","service_ns","roundtrip_ns","work_ns","run_ns","total_receipts")}
        phase = {p:sum(x["phase_ns"][p] for x in entries) for p in MEASURE}
        check(sum(phase.values())==charge["work_ns"])
        result[arm] = dict(min_ns=min(measures),median_ns=median(measures),max_ns=max(measures),
                           complete=len(measures),on_time=sum(t<=MAX for t in measures),
                           passed=max(measures)<=MAX,phase_ns=phase,**charge)
    return dict(archives=archive_hash,unique_panel_digests=len(unique),fixed=result,windows=runs)


if __name__=="__main__":
    if sys.argv[1:2]==["export"]:
        export(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
    else:
        print(json.dumps(summary(Path(sys.argv[1]) if sys.argv[1:] else None),indent=2,sort_keys=True))
