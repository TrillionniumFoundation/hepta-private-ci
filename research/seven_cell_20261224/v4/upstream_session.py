"""Synthetic cost wiring only. Never run a scientific driver, Reader, native or model."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from prefix_oracle import check, extract, digest

MAP = "a2100a71543a6eaae8f0e0b89b5c072f3507aaeaf553b4f5ee11d4a8ebe582fa"
REV = "70575e6573defc4f82fc9edc6253e3d6a53ff142"


def prepare(src,public,dest):
    extract(src,dest)
    raw = (public/"PUBLIC_SOURCE_MAP.json").read_bytes()
    check(sha256(raw).hexdigest()==MAP,"fixed S1 source set")
    names = []
    for item in json.loads(raw)["files"]:
        data = (public/item["path"]).read_bytes()
        check(len(data)==item["bytes"] and sha256(data).hexdigest()==item["sha256"],"source")
        name = item["path"].removeprefix("wiring/")
        if name.startswith("references/"):
            name = "source/bindings.py" if name.endswith("bindings.py") else "references/cost/"+Path(name).name
            check(data==(dest/name).read_bytes(),"original reference")
        elif name.startswith("source/"):
            (dest/name).write_bytes(data)
            names.append(name)
    check(len(names)==8,"overlay")
    return digest({s:sha256((dest/s).read_bytes()).hexdigest() for s in sorted(names)})


def stamp(root,*,exclusive):
    """Substitute synthetic controller identity and clock domain in an isolated temp tree."""
    import runtime_measure as measure
    return dict(cgroup="synthetic",clock_id="unit-test",clock=dict(monotonic_ns=time.monotonic_ns(),
                unix_ns=time.time_ns(),boot_id="synthetic",time_namespace="synthetic"),
                controller_pid=1,pids=[1],quiescent=True,
                owner_binding=dict(job_id="synthetic-no-authority",request_digest="test-only"),
                cpu_usage_ns=time.process_time_ns(),cgroup_memory_peak_bytes=1000,
                retained_unit_output_bytes=measure.retained(root))


def reject(f):
    try:
        f()
    except (ValueError,OSError):
        return True
    raise AssertionError("expected stop")


def imports(src):
    sys.path.insert(0,str(src/"source"))
    import reference_loader
    return reference_loader.load_references(src/"references")


def read_cold(src,root):
    refs = imports(src)
    import bindings as io
    from incremental_cost import VerifiedCostPrefix
    from phase_finalize import check_original_phases
    rows = io.decode((root/"COST_RECORDS.json").read_bytes())
    rec = VerifiedCostPrefix.from_originals(rows,refs["ledger_schema"],refs["cost_ledger"],
                                           dict(no_restart=True),replay_only=True)
    reject(lambda:rec.require_binding({"no_restart":True}))
    for i,arm in enumerate(io.ARMS):
        for j,seed in enumerate(io.SEEDS):
            directory = root/"units"/f"a{i}.s{j}"
            check_original_phases(directory,rec,io.unit(arm,seed))
    check(rec.final_compare_with_reference()==
          io.decode((root/"SCIENTIFIC_RESULT.json").read_bytes())["cost_report"],"full cold report")
    return len(rows)


def assemble(session,g,profile,head):
    import invocations
    from curator_inputs import Window
    from bindings import decode,pinned
    # A synthetic validation input with no executable, launch or reader call.
    row = Window({"id":"synthetic"},digest("example"),(1,2,3),None)
    sample = stamp(session.root,exclusive=True)["clock"]
    item = invocations.assemble(arm=session.arm,seed=session.seed,generation=g,
                stage="validation_parent",ordinal=0,checkpoint_slot="parent",windows=[row],
                head={"kind":"file","artifact":head},expected_head_sha=head["sha256"],
                profile_pin=profile,binary_sha=digest("no binary"),a2_source_manifest_sha=digest("none"),
                original_cost_records=session.records,references=session.references,
                outer_begin_sample=sample,span_ns=session.deadline_ns-sample["monotonic_ns"],
                unit_root=session.root,transport_root=session.transport)
    actual = decode(pinned(item["input"]))
    check(not item["actual_execution"] and actual["clock"]["deadline_monotonic_ns"]==session.deadline_ns
          and actual["windows"]==[row.a2()],"prepared input only")


def test(src,root,refs):
    import bindings as io
    from incremental_cost import binding_for,VerifiedCostPrefix
    from study_driver import _session
    import study_terminal
    from unit_envelope import EnvelopeBook
    directory = root/"units"
    directory.mkdir()
    transport = root/"t"
    transport.mkdir()
    profile = io.put_json(root/"profile.json",dict(source_kind="har_science",seeds=io.SEEDS,
                                                  artificial_test_only=True))
    head = io.put_json(root/"head.json",dict(test_only=True))
    book = EnvelopeBook(root)
    book.bind_prior(dict(active_ns=1,test_only=True))
    config = dict(transport_root=str(transport),source_manifest={"test":True})
    bind = binding_for(root,None,None,config["source_manifest"],book.last)
    cls = VerifiedCostPrefix
    rec = cls(refs["ledger_schema"],refs["cost_ledger"],bind)
    reject(lambda:rec.require_binding(dict(bind,clock_id="different")))
    phases = 0
    for g in (1,2):
        for i,arm in enumerate(io.ARMS):
            for j,seed in enumerate(io.SEEDS):
                path = directory/f"a{i}.s{j}"
                if g==1:
                    path.mkdir()
                envelope = book.begin(arm,seed,path,str(g))
                session = _session(arm=arm,seed=seed,root=root,source_root=src,config_pin=None,
                                   go_pin=None,config=config,modules=refs,records=rec,envelope=envelope)
                assemble(session,g,profile,head)
                _,receipt = session.pause("artificial"+str(g),g,lambda phase:None)
                phases += 1
                check(receipt["cost_record"]["status"]=="COMPLETE" and len(rec)==phases,"host receipt")
                check(rec.unit_report(session.identity)==refs["cost_ledger"].audit(rec.snapshot())
                      ["units"][session.identity],"report differential")
                book.close(session,str(g),lambda:None)
    rc = study_terminal.retain(root,book=book,records=rec,chain=None,modules=refs,error="TEST ONLY",
               config_pin=None,go_pin=None,source_manifest=config["source_manifest"])
    terminal = io.decode((root/"CONTROLLER_TERMINAL.json").read_bytes())
    check(rc==1 and terminal["status"]=="RETURNED_INCOMPLETE","not scientific work")
    return dict(artificial_phases=phases,envelopes=len(book.events),units=len(book.used),
                assembled_input_only=phases,terminal=terminal["status"],reader_calls=0,
                model_calls=0,native_calls=0,scientific_closures=0,formal_authorization=False)

def run(src,public):
    with TemporaryDirectory() as folder:
        home = Path(folder)
        built = home/"code"
        root = home/"s"
        root.mkdir()
        overlay = prepare(src,public,built)
        refs = imports(built)
        import runtime_measure as measure
        with patch.object(measure,"snapshot",stamp), patch("os.fsync",wraps=os.fsync) as clocks:
            report = test(built,root,refs)
            report["fsync_calls"] = clocks.call_count
        size = measure.retained(root)
        output = subprocess.check_output([sys.executable,"-B",__file__,"cold",built,root],text=True)
        check(int(output)==report["artificial_phases"] and measure.retained(root)==size,"cold")
        report.update(upstream=REV,overlay=overlay,cold_phase_count=int(output))
        return report


if __name__=="__main__":
    if sys.argv[1]=="cold":
        print(read_cold(*map(Path,sys.argv[2:])))
    else:
        print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
