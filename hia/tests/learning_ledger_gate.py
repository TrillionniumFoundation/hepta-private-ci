"""Joint original-Rust/HIA byte gate and a zero-execution envelope reference gate."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback
sys.dont_write_bytecode = True
from learning_ledger_audit import verify_journal
from learning_ledger_oracle import build_original
from learning_ledger_support import execute, read_json, record, recheck, require, save, sync_directory
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULES = ("learning_ledger_event", "learning_ledger_envelope")
EVENT_SCHEMA = "codex.hia.learning-ledger-joint-abi.v1"
ENVELOPE_SCHEMA = "codex.hia.learning-ledger-envelope-reference.v1"

def source_proofs():
    selected = set()
    for directory in (ROOT / "hia", ROOT / "codex-rs/hepta-learning-ledger", ROOT / "codex-rs/hepta-types"):
        for path in directory.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                selected.add(path)
    for name in ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
                 "codex-rs/utils/hia-native/Cargo.toml", "codex-rs/utils/hia-native/build.rs",
                 "codex-rs/utils/hia-native/src/lib.rs", "codex-rs/utils/hia-native/src/borrowed.rs",
                 "codex-rs/utils/hia-native/src/learning_ledger_event.rs",
                 "codex-rs/utils/hia-native/src/learning_ledger_envelope.rs",
                 "codex-rs/hepta-agentd/Cargo.toml"):
        selected.add(ROOT / name)
    return [record(path) for path in sorted(selected)]

def bind_native(directory, profile, report):
    directory = Path(directory).resolve(strict=True)
    require(profile == "current-locked", "Ledger gate requires the complete current locked native build")
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", profile, report)
    build, build_proof = read_json(directory / "build.json")
    libraries = []
    for family, module in enumerate(MODULES):
        row = build["modules"][module]
        source = record(ROOT / "hia" / (module + ".hepta"), row["source_sha256"])
        raw = record(directory / (module + ".so"), row["library_sha256"])
        link = row["codex_link_abi"]
        qualified = record(directory / link["library"], link["library_sha256"])
        require(row["entry_profile"] == "borrowed-buffers-u32-v1"
                and link["symbol"] == "codex_hia_" + module
                and link["defined_symbols"] == [link["symbol"]]
                and not link["undefined_symbols"], "Ledger native module identity")
        for symbol, proof in (("f0", raw), (link["symbol"], qualified)):
            libraries.append({"family": family, "module": module, "symbol": symbol,
                              "file": proof, "source": source})
    report["native_binding"] = {"directory": str(directory), "profile": profile,
                                "build": build_proof, "libraries": libraries}
    return libraries

def work_directory(report_path):
    report_path = Path(report_path).absolute()
    require(report_path.resolve() == report_path and not report_path.exists()
            and not report_path.is_relative_to(ROOT), "new external report path required")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    work = report_path.with_name(report_path.name + ".work")
    require(not work.exists(), "preserve the previous qualification work directory")
    work.mkdir()
    return report_path, work

def final_report(path, report):
    temporary = path.with_name(path.name + ".partial")
    save(temporary, report)
    os.rename(temporary, path)
    sync_directory(path.parent)

def input_binding(report, proofs):
    by_path = {}
    for proof in proofs:
        old = by_path.setdefault(proof["path"], proof)
        require(old == proof, "conflicting actual input identity")
    report["input_proofs_before"] = list(by_path.values())
    report["input_proofs_after"] = []
    errors = report.setdefault("post_errors", [])
    for path, before in by_path.items():
        try:
            after = record(path, before["sha256"])
            report["input_proofs_after"].append(after)
            require(after == before, "actual input changed: " + path)
        except BaseException as error:
            errors.append({"path": path, "error": repr(error)})
    if errors:
        report["passed"] = False
    report["inputs_unchanged"] = not errors and report["input_proofs_before"] == report["input_proofs_after"]

def event_main():
    parser = argparse.ArgumentParser(description="One joint actual original-Rust and four-symbol Ledger ABI gate")
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", default="current-locked", choices=("current-locked",))
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    path, work = work_directory(args.report)
    report = {"schema": EVENT_SCHEMA, "passed": False, "commands": [], "skipped": 0, "retries": 0,
              "original_cases": 0, "native_calls": 0, "execution_count_complete": False,
              "execution_status": "not_started", "failure": None, "post_errors": [],
              "actual_original_rust_executed": False, "production_rust_candidate_caller_executed": False,
              "whole_original_crate_qualification": False, "source_root": str(ROOT),
              "source_scope": "HIA inputs, both Ledger Rust implementations, Types, bridge and declared consumer manifests"}
    proofs = []
    worker_path = work / "worker"
    try:
        proofs.extend(source_proofs())
        report["source_proofs"] = proofs.copy()
        libraries = bind_native(args.library_dir, args.build_profile, report)
        proofs.extend(record(name, digest) for name, digest in report["inputs"].items())
        oracle, original_proofs, env = build_original(work / "original", args.rustc, report)
        proofs.extend(original_proofs)
        configuration = {
            "schema": "codex.hia.learning-ledger.byte-worker-input.v1",
            "output": str(worker_path), "oracle": oracle,
            "native_directory": str(args.library_dir.resolve(strict=True)),
            "native_libraries": {Path(row["file"]["path"]).name: row["file"]["sha256"] for row in libraries}}
        config_path = work / "worker-input.json"
        proofs.append(save(config_path, configuration))
        report["worker_input"] = record(config_path)
        report["execution_status"] = "started"
        report["original_cases"] = None
        report["native_calls"] = None
        executed = execute("joint-byte-worker", [sys.executable, str(HERE / "learning_ledger_worker.py"), str(config_path)],
                           work, report, env, cwd=ROOT, timeout=560)
        report["worker_execution"] = executed
        worker, proof = read_json(worker_path / "report.json")
        report["worker_report"] = proof
        proofs.append(proof)
        accounting = verify_journal(worker, executed, oracle["path"], libraries, worker_path)
        report["accounting"] = accounting
        report["accounting_record"] = save(work / "byte-accounting.json", accounting)
        proofs.append(report["accounting_record"])
        proofs.extend(worker["inputs_before"] + worker["output_records"])
        require(accounting["original_requests"] == accounting["original_responses"] == 5502
                and accounting["native_calls"] == 11046 and accounting["native_only_controls"] == 21,
                "complete actual union differs")
        report.update(original_cases=5502, native_calls=11046, original_processes=89,
                      native_only_control_cases=21, actual_original_rust_executed=True,
                      execution_count_complete=True, execution_status="complete",
                      modules=accounting["modules"], checks=accounting["journal_lines"], passed=True)
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
    finally:
        proofs.extend(report.get("original_input_proofs", []))
        # Preserve the actual worker partial report even if its command timed out or failed.
        if (worker_path / "report.json").is_file():
            try:
                partial, identity = read_json(worker_path / "report.json")
                report["worker_report"] = identity
                started = sum(isinstance(row.get("pid"), int) and row["pid"] > 0 for row in partial.get("commands", []))
                report["original_processes_started"] = started
                report["actual_original_rust_executed"] = started > 0
                report["worker_completed_observations"] = {
                    key: partial.get(key) for key in ("original_rust_request_records", "original_rust_responses_verified",
                                                     "native_call_attempts", "native_calls_completed",
                                                     "original_rust_count_complete", "native_count_complete")}
                if not report["execution_count_complete"]:
                    report["execution_status"] = "incomplete"
                    report["original_cases"] = None
                    report["native_calls"] = None
                proofs.append(identity)
                proofs.extend(partial.get("inputs_before", []) + partial.get("output_records", []))
            except BaseException as error:
                report["post_errors"].append({"worker_preservation": repr(error)})
                report["passed"] = False
        if report["execution_status"] == "started" and not report["execution_count_complete"]:
            report["execution_status"] = "incomplete"
        try:
            report["native_inputs_unchanged"] = recheck_inputs(report)
            require(report["native_inputs_unchanged"], "complete current native build changed")
        except BaseException as error:
            report["post_errors"].append({"native_recheck": repr(error)})
            report["passed"] = False
        try:
            require(source_proofs() == report.get("source_proofs", []), "current source set or identities changed")
            input_binding(report, proofs)
        except BaseException as error:
            report["post_errors"].append({"source_recheck": repr(error)})
            report["passed"] = False
        report["work_directory"] = str(work)
        report["output_records"] = []
        try:
            for item in sorted(work.rglob("*")):
                if item.is_file() and "dependency-target" not in item.parts:
                    report["output_records"].append(record(item))
        except BaseException as error:
            report["post_errors"].append({"output_preservation": repr(error)})
            report["passed"] = False
        if report["post_errors"] or report["failure"] is not None:
            report["passed"] = False
        final_report(path, report)
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls", "execution_status")}))
    return 0 if report["passed"] else 1

def envelope_main():
    parser = argparse.ArgumentParser(description="Verify the same complete joint event gate; execute no codec again")
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", default="current-locked", choices=("current-locked",))
    parser.add_argument("--event-report", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    path, work = work_directory(args.report)
    report = {"schema": ENVELOPE_SCHEMA, "passed": False, "commands": [], "skipped": 0, "retries": 0,
              "original_cases": 0, "native_calls": 0, "checks": 0,
              "referenced_original_cases": 0, "referenced_native_calls": 0,
              "actual_original_rust_executed": False, "production_rust_candidate_caller_executed": False,
              "whole_original_crate_qualification": False, "source_root": str(ROOT),
              "failure": None, "post_errors": []}
    proofs = []
    try:
        event, event_identity = read_json(args.event_report.resolve(strict=True))
        proofs.append(event_identity)
        require(event["schema"] == EVENT_SCHEMA and event["passed"] is True and event["failure"] is None
                and not event["post_errors"] and event["execution_status"] == "complete"
                and event["execution_count_complete"] is True and event["inputs_unchanged"] is True
                and event["native_inputs_unchanged"] is True and event["source_root"] == str(ROOT)
                and event["original_cases"] == 5502 and event["native_calls"] == 11046
                and event["skipped"] == event["retries"] == 0
                and event["input_proofs_before"] == event["input_proofs_after"],
                "event gate is not the complete exact current-source prerequisite")
        proofs.extend(source_proofs())
        require(proofs[1:] == event["source_proofs"], "current source differs from the actual event gate")
        libraries = bind_native(args.library_dir, args.build_profile, report)
        require(report["native_binding"] == event["native_binding"]
                and report["inputs"] == event["inputs"], "current complete build or four library identities differ")
        recheck(event["input_proofs_before"])
        proofs.extend(event["input_proofs_before"])
        recheck(event["output_records"])
        proofs.extend(event["output_records"])
        worker, worker_identity = read_json(event["worker_report"]["path"], event["worker_report"]["sha256"])
        require(worker_identity == event["worker_report"], "actual worker report identity differs")
        original = event["original_compilation"]
        require(original["actual_original_rust_compiled"] is True
                and original["source_revision"] == "63a335b4773019e3f5c6ab191503427ed6dcc0d1"
                and original["types_features"] == []
                and original["candidate_decoder_used_as_expected_oracle"] is False,
                "actual retained original producer differs")
        accounting = verify_journal(worker, event["worker_execution"], original["binary"]["path"],
                                    libraries, Path(event["work_directory"]) / "worker")
        require(accounting == event["accounting"], "complete journal/accounting differs")
        saved, saved_identity = read_json(event["accounting_record"]["path"], event["accounting_record"]["sha256"])
        require(saved_identity == event["accounting_record"] and saved == accounting, "actual accounting record differs")
        report.update(checks=accounting["journal_lines"],
                      checks_unit="original journal records completely reconciled with original and native byte streams",
                      referenced_original_cases=accounting["original_requests"],
                      referenced_native_calls=accounting["native_calls"],
                      referenced_event_report=event_identity, event_report_sha256=event_identity["sha256"],
                      referenced_modules=accounting["modules"],
                      accounting=accounting, zero_new_execution=True, passed=True)
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
    finally:
        try:
            report["native_inputs_unchanged"] = recheck_inputs(report)
            require(report["native_inputs_unchanged"], "current native inputs changed")
            input_binding(report, proofs)
        except BaseException as error:
            report["post_errors"].append({"input_recheck": repr(error)})
            report["passed"] = False
        if report["failure"] is not None or report["post_errors"]:
            report["passed"] = False
        final_report(path, report)
    print(json.dumps({key: report[key] for key in ("passed", "checks", "native_calls", "referenced_native_calls")}))
    return 0 if report["passed"] else 1
