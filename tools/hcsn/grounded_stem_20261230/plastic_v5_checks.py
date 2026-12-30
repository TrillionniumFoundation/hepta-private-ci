"""V5 offline checks. No fork, fsync, or journal data needed."""
from copy import deepcopy
from pathlib import Path
import json

if __package__:
    from . import plastic_v5_bench as bench
else:
    import plastic_v5_bench as bench

trial,s,e,h,c=bench.trial,bench.s,bench.e,bench.h,bench.c
v=e.v
need=s.need
HERE=Path(__file__).resolve().parent


def audit(cuts,series):
    need(cuts["schema"]=="hepta.local.v5.process-cuts" and
         series["schema"]=="hepta.local.v5.accounting" and
         cuts["code"]==series["shared"]==trial.source_pins() and
         series["code"]==v.checksum(Path(bench.__file__)) and cuts["v4"]==e.pins()
         and cuts["hybrid"]==v.checksum(Path(h.__file__)),"source")
    need(not any((cuts["power_failure_tested"],cuts["independent_external_anchor"],
                  cuts["live_service_changes"],cuts["admission"],series["admission"],
                  cuts["device_actions"],series["device_actions"])),"scope")
    hybrid=json.loads((h.HERE/"plastic_v4_hybrid_results.json").read_bytes())
    bounded=json.loads((h.HERE/"plastic_v4_results.json").read_bytes())
    need(cuts["reader"]==hybrid["binary"]==bounded["binary"],"reader")
    refs={}
    for mode,x,a,b in zip(e.local.MODES,cuts["rows"],hybrid["rows"],bounded["rows"],strict=True):
        d,storage=e.local.load(mode)
        e.local.verify(d,storage)
        need(x["mode"]==a["mode"]==b["mode"]==mode and
             x["report"]==a["report"]==b["report"]==v.digest(d) and
             x["journals"]==d["journals"] and x["recovered"]==[d["journals"][n] for n in e.local.NAMES]
             and x["cold"]==a["cold"]==b["cold"], "cold records")
        need(x["counts"]==dict.fromkeys(s.STOPS,96) and x["sigkill"]==960
             and x["strict_rejections"]==x["exact_recoveries"]==x["restored_prefixes"]==864
             and x["repair_file_fsync"]==1728 and x["local_ahead"]==192
             and x["acknowledged_then_killed"]==96 and x["control"]==dict(
                stale_whole_set_locally_valid=True,invalid_with_current_tip=8),"cut coverage")
        files=x["files"]
        need(files["content.dat"]["sha256"]==a["encoded"]
             and files["witness.dat"]["sha256"]==d["journals"]["learning.witness"]
             and v.ishash(files["tips.dat"]["sha256"]) and v.ishash(x["tip_set"]),
             "unchanged data")
        lens=[files[n]["length"] for n in s.NAMES]
        costs=[k+120+48*int(i==0) for i,k in enumerate(a["counts"])]
        need(costs==x["increments"] and x["logical"]==e.size_summary(costs)
             and sum(costs)==sum(lens) and lens[1:]==[10864,3888]
             and x["original_sizes"]==[182826,10864]
             and x["header_calls"]["bytes"]==208 and x["header_calls"]["file_syncs"]==3
             and x["header_calls"]["dir_syncs"]==2,"file lengths")
        for i,actual in enumerate(costs):
            need(actual<=b["counts"][i]+120+48*int(i==0)<=2395,"bound")
        z=lens[0]-48
        first=x["stage_bytes"][0]
        need(z-96<=first*2<=z and x["stage_bytes"]==[
              first,z,z,z+56*96,z+112*96,z+112*96,z+132*96,
              z+152*96,z+152*96,z+152*96],"interruption lengths")
        refs[mode]=(x,a,b)
    pending={(r,m,k,p) for r in (0,1) for m in e.local.MODES for k,p in bench.ARMS}
    seen={}
    for row in series["rows"]:
        run,mode,k,p=[row[j] for j in ("run","mode","kind","policy")]
        key=(run,mode,k,p)
        need(key in pending,"arm")
        pending.remove(key)
        x,a,b=refs[mode]
        ordered=p=="ordered"
        need(row["input"]==x["report"] and row["original"]==x["journals"] and
             row["durable_per_frame"]==ordered and row["direct_device_bytes"] is None,"policy")
        baseline=dict(raw=[5710+3*(i>=10)+336+152*(i==0) for i in range(32)],
                      fields=b["counts"],hybrid=a["counts"])[k]
        costs=[n+120+48*(i==0) for i,n in enumerate(baseline)]
        f=row["final"]
        sizes=f["lengths"]
        need(row["logical"]==e.size_summary(costs)
             and sum(sizes)==sum(costs)==row["metrics"]["bytes"] and sizes[1:]==[10864,3888]
             and row["visible"]["lengths"]==sizes and row["headers"]==[40+8*(k!="raw"),112,48],
             "accounting")
        header_id=dict(raw=x["journals"]["learning.journal"],hybrid=a["encoded"],
                       fields=b["coded_sha256"])[k]
        need(row["hashes"][:2]==[header_id,x["journals"]["learning.witness"]]
             and all(v.ishash(t) for t in row["hashes"]),"identities")
        if k=="hybrid":
            need([x["files"][n]["sha256"] for n in s.NAMES]==row["hashes"],"same stream")
        need(seen.setdefault((mode,k),row["hashes"])==row["hashes"],"changed by policy")
        calls=row["metrics"]
        drain=row["deferred_fsync"]
        need(calls["writes"]==291 and calls["file_syncs"]==291*ordered and
             calls["dir_syncs"]==2*ordered and drain["file_syncs"]==3*(not ordered)
             and drain["dir_syncs"]==2*(not ordered) and drain["writes"]==0
             and (row["deferred_drain_ns"] is None)==ordered,"sync")
        io=row["process_io"]
        need(io["syscw"]==calls["writes"] and io["wchar"]==sum(sizes) and io["write_bytes"]>0
             and row["drain_io"]["write_bytes"]==0,"kernel")
        unit=row["allocation_unit"]
        need(unit==4096 and row["padded_model_per_file"]==
             sum((n+unit-1)//unit*unit for n in sizes)
             and row["padded_model_per_segment"]==unit*(291+32*(k=="raw"))
             and all(n%512==0 for n in f["allocated_bytes"]),"padding")
        times=row["frame_ns"]
        need(0<times["p50"]<=times["p95"]<=times["p99"]<=times["total"]<=row["appender_ns"],
             "timing")
    need(not pending,"missing arms")
    return dict(process_interruptions=1920,strict_surplus_rejections=1728,
                post_ack_deaths=192,benchmark_processes=len(series["rows"]),
                power_cut=False,physical_device_bytes=None)


def reject_mutations(cuts,series):
    fields=[(0,("rows",1,"strict_rejections"),863),
            (0,("rows",0,"local_ahead"),0),
            (0,("rows",0,"recovered",0),"0"*64),
            (0,("rows",0,"counts","tip_written"),0),
            (0,("power_failure_tested",),True),
            (1,("rows",0,"metrics","file_syncs"),0),
            (1,("rows",2,"direct_device_bytes"),0),
            (1,("rows",1,"durable_per_frame"),True),
            (1,("rows",5,"process_io","wchar"),0),
            (1,("rows",12,"padded_model_per_file"),0)]
    for which,keys,change in fields:
        obj=deepcopy((cuts,series))
        target=obj[which]
        for k in keys[:-1]:
            target=target[k]
        target[keys[-1]]=change
        trial.reject(lambda:audit(*obj))
    return len(fields)


if __name__=="__main__":
    a,b=[json.loads((HERE/f"plastic_v5_{k}_results.json").read_bytes()) for k in ("crash","bench")]
    print(audit(a,b))
    print("mutations rejected",reject_mutations(a,b))
