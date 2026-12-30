"""Runtime-only, stdlib-only entry. Read original evidence once; never run candidate science."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys

def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bindings", required=True)
    parser.add_argument("--bindings-sha256", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args()

def qualified_sources(args):
    root = Path(__file__).resolve().parent
    path = Path(args.source_freeze)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 65536:
        raise ValueError("bounded audit source freeze")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.source_freeze_sha256:
        raise ValueError("external audit source freeze identity")
    freeze = json.loads(raw)
    if freeze["schema"] != "hepta.global-ndu-training-readonly-audit-source.v1":
        raise ValueError("fixed audit source schema")
    if len(freeze["files"]) != 7:
        raise ValueError("five reader modules plus protocol and reuse provenance")
    names = set()
    for row in freeze["files"]:
        name = row["name"]
        if Path(name).name != name or name in names:
            raise ValueError("unique flat audit source")
        names.add(name)
        source = root / name
        if source.is_symlink() or not source.is_file():
            raise ValueError("regular audit source")
        raw = source.read_bytes()
        if dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) != {
                key:row[key] for key in ("bytes", "sha256")}:
            raise ValueError("audit source changed before import")
    if not {"audit_support.py", "audit_records.py", "audit_events.py",
            "audit_files.py", "audit_training.py"}.issubset(names):
        raise ValueError("all actual audit modules bound")
    return root

def main():
    args = arguments()
    root = qualified_sources(args)
    sys.path.insert(0, str(root))
    from audit_support import Audit, ACTUAL, WORK, exception_record, is_sha, pin
    from audit_events import read_events, audit_events
    from audit_records import records
    from audit_files import provenance, scientific_files, archive_delivery
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("read-only audit requires an available CPU")
    os.sched_setaffinity(0, allowed[:1])
    limit = 512 * 1024 * 1024
    old = resource.getrlimit(resource.RLIMIT_AS)
    if any(v != resource.RLIM_INFINITY and v < limit for v in old):
        raise RuntimeError("audit AS below frozen reader budget")
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    if Path(args.output).resolve().is_relative_to(ACTUAL.resolve()):
        raise ValueError("audit must not write into original scientific execution")
    audit = Audit()
    errors, q, run, events, kept, planned = [], None, None, [], {}, None
    def stage(name, action):
        audit.stage = name
        try:
            return action()
        except BaseException as error:
            errors.append(dict(stage=name, **exception_record(error)))
            audit.notes.append(dict(stage=name, audit_stage_failed=True,
                original_evidence_not_modified=True))
            return None
    try:
        if not is_sha(args.bindings_sha256):
            raise ValueError("exact after-run binding SHA required")
        bindings_path = Path(args.bindings)
        if bindings_path.is_symlink() or not bindings_path.is_file():
            raise ValueError("regular after-run bindings")
        braw = bindings_path.read_bytes()
        if len(braw) > 65536 or hashlib.sha256(braw).hexdigest() != args.bindings_sha256:
            raise ValueError("after-run binding identity")
        bindings = audit.load(bindings_path)
        if (set(bindings) != {"schema", "actual_directory", "run_receipt", "result", "artifact_manifest"}
                or bindings["schema"] != "hepta.global-ndu-training-readonly-audit-bindings.v1"
                or bindings["actual_directory"] != str(ACTUAL)):
            raise ValueError("exact fixed actual audit binding")
        for key in ("run_receipt", "result", "artifact_manifest"):
            if (set(bindings[key]) != {"bytes", "sha256"} or
                    type(bindings[key]["bytes"]) is not int or not 0 < bindings[key]["bytes"] <= 4194304
                    or not is_sha(bindings[key]["sha256"])):
                raise ValueError("three exact original evidence pins")
        audit.track(args.source_freeze, maximum=65536)
        run = audit.load(WORK / "RUN_RECEIPT.json", bindings["run_receipt"])
        if (run.get("whole_tree_quiescent_before_artifact_io") is not True
                or run.get("supervision", {}).get("complete_tree_quiescent") is not True):
            raise ValueError("refuse artifact reading without original ECHILD receipt")
        results = WORK / "results"
        q = audit.load(results / "RESULT.json", bindings["result"])
        manifest = audit.load(WORK / "artifacts/training_artifact_manifest.json", bindings["artifact_manifest"])
        established = stage("source-input-environment-provenance", lambda:provenance(audit, run, q, results))
        if established is not None:
            planned, expected_inputs = established
        loaded_events = stage("bounded-original-event-segments", lambda:read_events(audit, results, q))
        if loaded_events is not None:
            events = loaded_events
            stage("all-model-root-replay-accounting", lambda:audit_events(audit, q, results, events))
            observed_refs = stage("all-arm-and-quality-records", lambda:records(audit, q, results, events))
            if observed_refs is not None:
                kept = observed_refs
        stage("private-opaque-version-accounting", lambda:scientific_files(audit, q, results, kept))
        if planned is not None:
            stage("original-archives-and-all-fixed-volumes", lambda:archive_delivery(audit, manifest, planned, q, run))
        audit.summary.update(original_result_identity=pin(bindings["result"]),
            original_functional_pass=q.get("passed"), original_scientific_status=q.get("status"),
            no_quality_selection_or_omission=True,
            exact_original_frozen_method_not_generic_NDU_optimizer=True,
            audit_resource=dict(affinity=sorted(os.sched_getaffinity(0)),
                address_space=list(resource.getrlimit(resource.RLIMIT_AS)),
                external_wall_limit_seconds=120))
    except BaseException as error:
        errors.append(dict(stage=audit.stage, **exception_record(error)))
    return 0 if audit.save(args.output, errors or None) else 1

if __name__ == "__main__":
    raise SystemExit(main())
