"""Integration check of the combined candidate with synthetic receipts and no study data."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prefix_oracle import check
from stage_v5 import HERE, MANIFEST, build
from upstream_session import assemble, imports, reject, stamp


def cold(src, root):
    refs = imports(src)
    import bindings as io
    from phase_finalize import check_original_phases
    rows = io.decode((root/"COST_RECORDS.json").read_bytes())
    result = io.decode((root/"SCIENTIFIC_RESULT.json").read_bytes())
    check(refs["cost_ledger"].audit(rows)==result["cost_report"],"cold full review")
    for i,arm in enumerate(io.ARMS):
        for j,seed in enumerate(io.SEEDS):
            check_original_phases(root/"units"/f"a{i}.s{j}",rows,io.unit(arm,seed))
    path = root/"units/a0.s0"
    def examine(records):
        check_original_phases(path,records,rows[0]["unit"])
    reject(lambda: examine(rows[1:]))
    reject(lambda: examine(rows+[rows[0]]))
    reject(lambda: examine(rows+[dict(rows[0],phase_id="extra")]))
    reject(lambda: examine([dict(rows[0],receipt_sha256="0"*64)]+rows[1:]))
    f = path/("phase."+rows[0]["phase_id"])/"COST_PROJECTION.json"
    original = f.read_bytes()
    # Only this disposable artificial fixture is changed.
    f.unlink()
    reject(lambda: examine(rows))
    f.write_bytes(original[:-11])
    reject(lambda: examine(rows))
    f.write_bytes(original)
    examine(rows)
    return dict(cold_phases=len(rows),cold_units=len(result["cost_report"]["units"]),
                rejected_partial_or_mixed_inputs=6)


def trial(src,root,refs):
    import bindings as io
    from incremental_cost import VerifiedCostPrefix
    from study_driver import _session
    from science_gate import admit_sources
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
    source = io.pin(src/MANIFEST)
    manifest = admit_sources(src,source)
    config = dict(transport_root=str(transport),source_manifest=source)
    rec = VerifiedCostPrefix(refs,root,src,None,None)
    rec.check_owner(refs,root,src,None,None)
    reject(lambda: rec.check_owner(refs,root,src,None,{}))
    reject(lambda: rec.check_owner(refs,root,root,None,None))
    reject(lambda: rec.check_owner(refs,src,src,None,None))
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
                r = receipt["cost_record"]
                check(r["status"]=="COMPLETE" and len(rec)==phases and r in rec,"host receipt")
                check(rec.unit_report(session.identity)==refs["cost_ledger"].audit(list(rec))
                      ["units"][session.identity],"report differential")
                book.close(session,str(g),lambda:None)
    rc = study_terminal.retain(root,book=book,records=rec,chain=None,modules=refs,error="TEST ONLY",
               config_pin=None,go_pin=None,source_manifest=source)
    terminal = io.decode((root/"CONTROLLER_TERMINAL.json").read_bytes())
    check(rc==1 and terminal["status"]=="RETURNED_INCOMPLETE","no scientific credit")
    # Force persistence failure after reservation. The same prefix can no longer admit work.
    first = next(iter(rec))
    row = dict(first,phase_id="inflight",receipt_sha256="b"*64)
    aborted = VerifiedCostPrefix(refs,root,src,None,None)
    with patch("incremental_cost.put",side_effect=OSError("artificial interruption")) as put:
        reject(lambda: aborted.retain(root/"absent.json",dict(cost_record=row)))
        check(put.call_count==1 and not (root/"absent.json").exists(),"write interrupted")
    reject(aborted.full_report)
    reject(lambda: aborted.unit_report(first["unit"]))
    reject(lambda: aborted.check_owner(refs,root,src,None,None))
    reject(lambda: aborted.retain(root/"absent.json",dict(cost_record=row)))
    return dict(source_manifest_sha256=source["sha256"],source_files=len(manifest["files"]),
                artificial_phases=phases,envelopes=len(book.events),units=len(book.used),
                assembled_input_only=phases,terminal=terminal["status"],reader_calls=0,
                model_calls=0,native_calls=0,scientific_closures=0,formal_authorization=False,
                stopped_after_interrupted_write=True,rejected_other_bindings=3)


def run(archive):
    with TemporaryDirectory() as location:
        src,root = Path(location)/"src",Path(location)/"s"
        root.mkdir()
        raw = build(archive,src)
        check(raw==(HERE/"v5_source.json").read_bytes(),"candidate digest")
        refs = imports(src)
        import runtime_measure as measure
        with patch.object(measure,"snapshot",stamp),patch("os.fsync",wraps=os.fsync) as calls:
            report = trial(src,root,refs)
            report["fsync_calls"] = calls.call_count
        size = measure.retained(root)
        out = subprocess.check_output([sys.executable,"-B",__file__,"cold",src,root])
        report.update(json.loads(out))
        check(report["cold_phases"]==report["artificial_phases"]==112 and
              report["cold_units"]==report["units"]==56 and size==measure.retained(root),"cold")
        check(report["source_manifest_sha256"]==sha256(raw).hexdigest(),"same full tree")
        return report


if __name__=="__main__":
    result = cold(*map(Path,sys.argv[2:])) if sys.argv[1]=="cold" else run(Path(sys.argv[1]))
    print(json.dumps(result,indent=2,sort_keys=True))
