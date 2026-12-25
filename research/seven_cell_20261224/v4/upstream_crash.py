"""Artificial process exits around the original S1 wiring, never a scientific restart."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prefix_oracle import check
from upstream_session import imports, prepare, stamp, REV

CASES = ("admitted","prepared","partial","flushed","synced","verified","installed",
         "committed","receipted","closed","success")
STOP = 83
RECEIPT = "TEST_COMMIT.json"


def barrier(directory):
    fd = os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def produce(src,root,point):
    refs = imports(src)
    import bindings as io
    from incremental_cost import binding_for,VerifiedCostPrefix
    from unit_envelope import EnvelopeBook
    from study_driver import _session
    import runtime_measure as measure
    import phase_finalize as settle

    def stop(name):
        if point==name:
            os._exit(STOP)

    measure.snapshot = stamp
    arm,seed = io.ARMS[0],io.SEEDS[0]
    unit = root/"units"/"a0.s0"
    unit.mkdir(parents=True)
    book = EnvelopeBook(root)
    book.bind_prior(dict(active_ns=1,test_only=True))
    manifest = {"synthetic_only":True}
    binding = binding_for(root,None,None,manifest,book.last)
    records = VerifiedCostPrefix(refs["ledger_schema"],refs["cost_ledger"],binding)
    session = _session(arm=arm,seed=seed,root=root,source_root=src,config_pin=None,go_pin=None,
                       config=dict(transport_root=str(root/"t"),source_manifest=manifest),
                       modules=refs,records=records,envelope=book.begin(arm,seed,unit,"test"))
    persist,install = settle.persist_projection,records._install
    sync = os.fsync

    def cut_sync(fd):
        # The original writer has flushed the current file, but not called fsync yet.
        stop("flushed")
        sync(fd)
        stop("synced")

    def cut_persist(io,path,value):
        stop("prepared")
        if point=="partial":
            with path.open("xb") as fp:
                fp.write(io.json_bytes(value)[:16])
                fp.flush()
                stop("partial")
        with patch("os.fsync",cut_sync):
            result = persist(io,path,value)
        stop("verified")
        return result

    def cut_install(raw,pin):
        install(raw,pin)
        stop("installed")

    with patch.object(settle,"persist_projection",cut_persist),patch.object(records,"_install",cut_install):
        session.pause("fixture",1,lambda phase:stop("admitted"))
    stop("committed")
    directory = unit/"phase.a4.a0.s0.fixture"
    for parent in (directory,unit,unit.parent,root):
        barrier(parent)
    proof = {"kind":"synthetic-local-commit-only","cost":io.pin(directory/"COST_PROJECTION.json"),
             "record":records.snapshot()[0],"scientific_authority":False}
    io.put_json(root/RECEIPT,proof)
    barrier(root)
    stop("receipted")
    book.close(session,"test",lambda:None)
    stop("closed")


def classify(src,root,returned):
    refs = imports(src)
    import bindings as io
    from phase_finalize import check_original_phases
    from incremental_cost import VerifiedCostPrefix
    from incremental_cost_store import observe_existing_projection
    unit = root/"units"/"a0.s0"
    directory = unit/"phase.a4.a0.s0.fixture"
    identity = io.unit(io.ARMS[0],io.SEEDS[0])
    check((directory/"PHASE_BEGIN.json").exists(),"admission")
    path = directory/"COST_PROJECTION.json"
    try:
        check_original_phases(unit,[],identity)
    except (ValueError,OSError):
        pass
    else:
        raise AssertionError("zero history after admission")
    result = dict(cost_visible=False,readback_receipt=False,returned=returned,restart=False,
                  status="unresolved",admission_count=1)
    if not path.is_file():
        return result
    try:
        value = io.decode(io.read(path))
    except ValueError:
        return result
    row = value["cost_record"]
    original = io.decode(io.pinned(value["original_phase_pin"]))
    check(original["phase_id"]==row["phase_id"] and row["receipt_sha256"]==
          value["original_phase_pin"]["sha256"],"physical result")
    replay = VerifiedCostPrefix.from_originals([row],refs["ledger_schema"],refs["cost_ledger"],
                {"fixture":True},replay_only=True)
    check_original_phases(unit,replay,identity)
    budget = {"remaining_bytes":8*1048576,"remaining_files":1}
    witness = observe_existing_projection(io,path,row,budget)
    check(witness.kind=="READ_ONLY_EXISTING_COST" and budget["remaining_files"]==0,"read only")
    result.update(cost_visible=True,status="visible_only")
    if (root/RECEIPT).exists():
        note = io.decode(io.read(root/RECEIPT))
        check(note==dict(kind="synthetic-local-commit-only",cost=witness.pin(),record=row,
                         scientific_authority=False),"receipt")
        result.update(readback_receipt=True,status="receipt_without_clean_return")
        if returned:
            check(len(list(unit.glob("envelope.*/END.json")))==1,"retention tail")
            result["status"]="fixture_returned"
    return result


def run(src,public):
    out = {}
    with TemporaryDirectory() as tmp:
        code = Path(tmp)/"code"
        overlay = prepare(src,public,code)
        for idx,point in enumerate(CASES):
            root = Path(tmp)/point
            root.mkdir()
            cmd = [sys.executable,"-B",__file__]
            rc = subprocess.run(cmd+["write",code,root,point],check=False).returncode
            check(rc==(0 if point=="success" else STOP),"controlled return")
            before = {k:sha256(k.read_bytes()).digest() for k in root.rglob("*") if k.is_file()}
            result = json.loads(subprocess.check_output(cmd+["read",code,root,str(rc)]))
            after = {k:sha256(k.read_bytes()).digest() for k in root.rglob("*") if k.is_file()}
            check(before==after and result["cost_visible"]==(idx>=3)
                  and result["readback_receipt"]==(idx>=8),"cold observation")
            out[point] = result
    return dict(upstream=REV,overlay=overlay,tests=out,scientific_authority=False,
                automatic_retries=0,native_or_reader_calls=0,process_exit_only=True)


if __name__=="__main__":
    if sys.argv[1]=="write":
        produce(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    elif sys.argv[1]=="read":
        print(json.dumps(classify(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4])==0)))
    else:
        print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
