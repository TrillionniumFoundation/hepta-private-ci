"""Finite checks on the changed retained-byte scanner and new incremental path."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory

from prefix_oracle import check
from stage_v5 import HERE, MANIFEST, build
from upstream_session import imports, reject


def record(uid, i, n):
    import phase
    return dict(phase_id=f"new{i}",unit=uid,category="unit_science",learning_generation=1,
                stage="train",clock_id="artificial",started_ns=10*i,finished_ns=10*i+5,
                observed_through_ns=10*i+5,status="COMPLETE",cpu_ns=3,
                cpu_coverage="COMPLETE_PROCESS_TREE",rss_bytes=4096,rss_basis="TREE_PEAK_UPPER_BOUND",
                cgroup_memory_peak_bytes=4096,bytes_written=None,retained_unit_output_bytes=n,
                counts=phase.counts(0,0),receipt_sha256=sha256(str(i).encode()).hexdigest())


def inspect(src,home,refs,owner=None):
    from bindings import pin
    import runtime_measure as measure
    from science_gate import admit_sources
    from incremental_cost import VerifiedCostPrefix
    from storage_contract import LIMIT_BYTES
    from unit_envelope import allocated_budget
    if owner:
        import runtime_owner
        identity=runtime_owner.configure(owner)
        check(identity==runtime_owner.observed(),"owner")
    binding=pin(src/MANIFEST)
    check((src/MANIFEST).read_bytes()==(HERE/"v5_source.json").read_bytes(),"full candidate")
    sources=admit_sources(src,binding)
    check(len(sources["files"])==90,"source count")
    schema=refs["ledger_schema"]
    cap=measure.LIMIT_OUTPUT
    check(cap==LIMIT_BYTES==schema.OUTPUT_LIMIT_BYTES==2**29,"aggregate cap")
    folder=home/"payload"
    folder.mkdir()
    nested=folder/"d"/"one"/"more"
    nested.mkdir(parents=True)
    (nested/"empty").touch()
    for i,n in enumerate((0,1,512,8191,65535)):
        (folder/f"n{i}").write_bytes(b"x"*n)
    fixed=1+512+8191+65535
    sparse=nested/"sparse"
    uid=schema.UNITS[0]
    def make():
        return VerifiedCostPrefix(refs,home,src,None,None)
    rec=make()
    observations=[]
    for i,n in enumerate([2**27+1,cap-1,cap,cap+1]):
        with sparse.open("ab") as h:
            h.truncate(n-fixed)
        found=measure.retained(folder)
        check(found==n,"summed logical bytes")
        if owner:
            sample=measure.snapshot(folder,exclusive=True)
            check(sample["retained_unit_output_bytes"]==n and sample["quiescent"],"real snapshot")
        row=record(uid,i,found)
        rec.retain(home/f"projection{i}.json",dict(cost_record=row))
        summary=rec.unit_report(uid)
        check(summary==refs["cost_ledger"].audit(list(rec))["units"][uid],"oracle equality")
        observed=summary["budget_status"]["retained_output"]
        check(observed==("VIOLATION" if n>cap else "WITHIN_RECORDED_RETAINED_BYTES"),"classification")
        check(not summary["recorded_costs_complete"],"physical writes unknown")
        observations.append([found,observed])
    rec.full_report()
    reject(lambda:rec.retain(home/"decrease.json",dict(cost_record=record(uid,4,cap))))
    check(not (home/"decrease.json").exists(),"decreasing retained total")
    reject(lambda:rec.full_report())
    missing=make()
    missing.retain(home/"missing.json",dict(cost_record=record(uid,0,None)))
    check(missing.full_report()["units"][uid]["budget_status"]["retained_output"]=="INCOMPLETE",
          "unknown not zero")
    test=nested/"case"
    for target in (sparse,folder,folder/"nonexistent"):
        test.symlink_to(target)
        reject(lambda:measure.retained(folder))
        test.unlink()
    os.link(sparse,test)
    reject(lambda:measure.retained(folder))
    test.unlink()
    os.mkfifo(test)
    reject(lambda:measure.retained(folder))
    test.unlink()
    try:
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    except PermissionError:
        if owner:
            raise
        sockets=0
    else:
        with s:
            s.bind(str(test))
            reject(lambda:measure.retained(folder))
        test.unlink()
        sockets=1
    reject(lambda:measure.retained(folder/"absent"))
    check(measure.retained(folder)==cap+1,"no destruction")
    # Charge the shared remainder exactly, including positive sub-56ns residue.
    cases=0
    for gross_remaining in (0,1,2,55,56,57,1_100_000_000):
        for extra in (-57,-56,-55,-1,0,1,55,56,57):
            shared=gross_remaining*56+extra
            if shared<0:
                continue
            budget=allocated_budget(1_200_000_000_000-gross_remaining,shared)
            check(budget["within"]==(extra<=0) and
                  budget["remaining_ns_after_known_shared"]==max(0,(-extra)//56),"exact ceiling")
            cases+=1
    return dict(manifest=binding["sha256"],artificial_logical_sizes=observations,
                physical_writes_unknown=True,missing_output_preserved=True,
                decreasing_output_rejected=True,nonregular_alias_or_missing_rejections=6+sockets,
                socket_case_executed=bool(sockets),
                allocation_checks=cases,real_cgroup_samples=4 if owner else 0,
                native_calls=0,reader_calls=0,model_calls=0,formal_authorization=False)


if __name__=="__main__":
    with TemporaryDirectory() as d:
        home=Path(d)
        src=home/"src"
        build(Path(sys.argv[1]),src)
        own=json.loads(sys.argv[2]) if len(sys.argv)>2 else None
        print(json.dumps(inspect(src,home,imports(src),own),sort_keys=True,indent=2))
