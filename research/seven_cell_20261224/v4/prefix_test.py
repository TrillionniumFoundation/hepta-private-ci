"""Synthetic phase, cold accounting, resource boundaries and differential checks."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from prepare import prepare, modules
from prefix_oracle import check, digest


def rejects(f, kind=(ValueError, OSError)):
    try:
        f()
    except kind:
        return
    raise AssertionError("unexpected success")


def check_rows(refs, cls, root):
    import phase
    s, oracle = refs["ledger_schema"], refs["cost_ledger"]

    def book():
        return cls(refs,root,root,{"config":"synthetic"},{"go":"test"})

    def row(i, **changes):
        r = dict(phase_id=f"row{i}",unit=s.UNITS[0],category="unit_science",learning_generation=1,
                 stage="train",clock_id="a",started_ns=10*i,finished_ns=10*i+10,
                 observed_through_ns=10*i+10,status="COMPLETE",cpu_ns=4,
                 cpu_coverage="COMPLETE_PROCESS_TREE",rss_bytes=8,rss_basis="SIMULTANEOUS_TREE_PEAK",
                 cgroup_memory_peak_bytes=None,bytes_written=10,retained_unit_output_bytes=10*i+2,
                 counts=phase.counts(1,1),receipt_sha256=sha256(str(i).encode()).hexdigest())
        r.update(changes)
        return r

    def compare(rows):
        b = book()
        for r in rows:
            b._append(r,None)
        check(b.full_report()==oracle.audit(rows) and list(b)==rows,"all fields")

    prior = [row(0),row(1,retained_unit_output_bytes=None)]
    invalid = [
        row(2,phase_id="row0",unit=s.UNITS[1]),
        row(2,receipt_sha256=row(0)["receipt_sha256"],unit=s.UNITS[1]),
        row(2,started_ns=19), row(2,retained_unit_output_bytes=1),
        row(2,learning_generation=0), row(2,started_ns=True), row(2,status="UNKNOWN"),
        row(2,cpu_ns=None),row(2,rss_bytes=None),row(2,category="engineering"),
        row(2,counts=phase.counts(0,-1)),row(2,receipt_sha256="unknown")]
    for r in invalid:
        rejects(lambda:oracle.audit(prior+[r]))
        b = book()
        for q in prior:
            b._append(q,None)
        rejects(lambda:b._append(r,None))
        rejects(lambda:b.unit_report(s.UNITS[0]))
    for state in s.UNRESOLVED:
        q = row(2,status=state,finished_ns=None)
        q["counts"]["reader_calls"]["exact"]=None
        compare(prior+[q,row(3,unit=s.UNITS[1])])
        rejects(lambda:compare(prior+[q,row(3)]))
        rejects(lambda:oracle.audit(prior+[q,row(3)]))
    for kind,stage in (("engineering","qualification"),("shared_science","prepare_data")):
        compare(prior+[row(2,category=kind,stage=stage,unit=None,
                            retained_unit_output_bytes=None,learning_generation=None)])
    for delta in (-1,0,1):
        duration = s.ACTIVE_LIMIT_NS+delta
        compare([row(0,finished_ns=duration,observed_through_ns=duration,
                     retained_unit_output_bytes=s.OUTPUT_LIMIT_BYTES+delta,
                     rss_bytes=s.RSS_LIMIT_BYTES+delta,
                     counts=phase.counts(0,s.READER_TRAIN_LIMIT+delta))])
    compare([row(0,rss_bytes=s.RSS_LIMIT_BYTES+1,rss_basis="TREE_PEAK_UPPER_BOUND"),
             row(1,clock_id="b",started_ns=0,status="FAILED",bytes_written=None)])
    b = book()
    with patch.object(s,"MAX_RECORDS",1):
        b._append(row(0),None)
        rejects(lambda:b._append(row(1),None))
    r = row(0)
    b = book()
    b._append(r,None)
    r["counts"]["native_calls"]["reserved"]=0
    copy = b.unit_report(s.UNITS[0])
    copy["counts"]["native_calls"]["reserved"]=0
    list(b)[0]["phase_id"] = "mutated"
    check(row(0) in b and r not in b and b.full_report()==oracle.audit([row(0)]),"no aliases")
    rejects(lambda:b.check_owner(refs,root,root,{},{}))
    rejects(lambda:b.check_owner(refs,root/"other",root,{"config":"synthetic"},{"go":"test"}))
    b = book()
    r = row(0)

    def intervene(_raw):
        rejects(lambda:b.unit_report(r["unit"]))
        rejects(lambda:b._append(row(1),None))
        r["started_ns"] = 1
    rejects(lambda:b._append(r,intervene))
    rejects(lambda:b.full_report())

    rng = Random(82761224)
    rows = []
    for i in range(400):
        basis = rng.choice(s.RSS_BASES)
        cpu = rng.choice(s.CPU_BASES)
        r = row(i,unit=rng.choice(s.UNITS),status=rng.choice(s.TERMINAL),
                clock_id=rng.choice("abc"),learning_generation=rng.randint(1,2),
                counts=phase.counts(0,rng.randrange(240)),rss_basis=basis,cpu_coverage=cpu,
                cpu_ns=None if cpu=="UNKNOWN" else rng.randrange(20),
                bytes_written=rng.choice([None,0,i]),cgroup_memory_peak_bytes=rng.choice([None,0,i]),
                rss_bytes=None if basis=="UNKNOWN" else rng.choice([0,1,s.RSS_LIMIT_BYTES+1]),
                retained_unit_output_bytes=rng.choice([None,i]))
        if r["status"]!="COMPLETE":
            r["counts"]["reader_calls"]["exact"] = None
        rows.append(r)
    b = book()
    for i,r in enumerate(rows):
        b._append(r,None)
        check(b.unit_report(r["unit"])==oracle.audit(rows[:i+1])["units"][r["unit"]],"mixed unit")
    check(b.full_report()==oracle.audit(rows),"terminal")
    return dict(invalid=len(invalid),mixed=len(rows),unknown_states=len(s.UNRESOLVED),
                output_and_rss_boundaries=3,non_unit_categories=2,alias_protection=True)


def check_phase(refs, cls, root):
    import phase
    import phase_finalize as finish
    import incremental_cost as cost
    from bindings import decode
    k = refs["ledger_schema"].UNITS[0]

    def fake(directory):
        b = cls(refs,directory,directory,{}, {})
        before = dict(cgroup="artificial",clock_id="simulated",clock={"monotonic_ns":10},
                      controller_pid=2,pids=[2],owner_binding={},cpu_usage_ns=0,
                      cgroup_memory_peak_bytes=200,retained_unit_output_bytes=0)
        directory.mkdir()
        return SimpleNamespace(identity=k,records=b,root=directory,references=refs,stopped=False,
                               deadline_ns=100,before=lambda:before)

    modes = ("ordinary","time","size","unknown","write","install","missing","mismatch")
    for mode in modes:
        session = fake(root/mode)
        b = session.records
        p = phase.Phase(session,"one",1,"train")
        session.inflight = p
        after = dict(p.before,clock={"monotonic_ns":100 if mode=="time" else 85},
                     retained_unit_output_bytes=2**29+1 if mode=="size" else 50,
                     pids=[2,5] if mode=="unknown" else [2],cpu_usage_ns=2)
        path = p.root/"COST_PROJECTION.json"

        def settle():
            return finish._finish_observed(session,p,"COMPLETE",after)

        def cold(rows):
            finish.check_original_phases(session.root,rows,k)

        rejects(lambda:cold([]))
        if mode in ("write","install"):
            target, field = (cost,"put") if mode=="write" else (b,"_install")
            with patch.object(target,field,side_effect=OSError("synthetic")):
                rejects(settle,OSError)
            check(path.exists()==(mode=="install") and session.inflight is p
                  and len(b)==0 and session.stopped,"write interruption")
            rejects(lambda:b.unit_report(k))
            rejects(lambda:cold([]))
            if path.exists():
                recovered=[decode(path.read_bytes())["cost_record"]]
                cold(recovered)
                refs["cost_ledger"].audit(recovered)
            continue
        if mode in ("time","size","unknown"):
            rejects(settle,phase.WorkFailure)
            check(session.stopped and list(b)[0]["status"]==("UNKNOWN" if mode=="unknown"
                                                             else "FAILED"),"stop or fail")
        else:
            result = settle()
            result["cost_record"]["status"]="CANCELLED"
            check(list(b)[0]["status"]=="COMPLETE" and not session.stopped,"caller copy")
        check(len(b)==1 and path.exists() and session.inflight is None,"durable first")
        b.full_report()
        cold(b)
        rejects(lambda:cold([]))
        if mode=="missing":
            path.unlink()
            rejects(lambda:cold(b))
        if mode=="mismatch":
            bad = list(b)
            bad[0]["cpu_ns"]+=1
            rejects(lambda:cold(bad))
    return modes


def check_scan(a,b,root):
    path = root/"test_scan"
    path.mkdir()
    (path/"d").mkdir()
    (path/"d"/"regular").write_bytes(b"123")
    (path/"odd name").write_bytes(b"a"*1032)
    check(a.retained(path)==b.retained(path)==1035,"logical bytes")
    entry = path/"new"
    for build in (lambda:entry.symlink_to(path/"d"),lambda:entry.symlink_to(path/"absent"),
                  lambda:entry.symlink_to(path/"odd name"),lambda:os.link(path/"odd name",entry),
                  lambda:os.mkfifo(entry)):
        build()
        for m in (a,b):
            rejects(lambda:m.retained(path))
        entry.unlink()
    with entry.open("xb") as f:
        f.truncate(b.LIMIT_OUTPUT+1)
    check(a.retained(path)==b.retained(path)>b.LIMIT_OUTPUT,"sparse logical cap")
    rejects(lambda:b.retained(path/"missing"))
    return {"bytes":1035,"refusals_both":5,"sparse_over_limit":True,"missing_rejected":True}


def run(archive):
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        old,new,hashes = prepare(archive,root)
        refs,cls,a,b = modules(old,new)
        return dict(python_sha256=digest(hashes),rows=check_rows(refs,cls,root),
                    settlement=check_phase(refs,cls,root),scan=check_scan(a,b,root),
                    simulated=True,model_calls=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
