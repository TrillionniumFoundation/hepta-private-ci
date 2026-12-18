"""Qualify the current retrieval module against the pinned typed Rust decisions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True

from learning_ledger_retrieval_cases import cases
from learning_ledger_append_differential import answers
from learning_ledger_retrieval_oracle import build_original
from learning_ledger_gate import final_report, input_binding, source_proofs as codec_source_proofs, work_directory
from learning_ledger_support import execute, read_json, record, recheck, require, save
from test_network_host_abi import native_inputs, recheck_inputs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODULE = "learning_ledger_retrieval"
SYMBOL = "codex_hia_learning_ledger_retrieval"
CORE_SHA256 = "049933d6b3aa147b8b04a0287998de04e181fbd6be9e58c545cfcbe1acc121b6"
CORPUS_SHA256 = "2300b45fee8b6f7173a0e4e1d98b19822e678b8c30bb39cf1439ae859ad5e7c7"
CATEGORIES = {"original_decision": 2876, "capacity_refusal": 64, "abi_refusal": 186}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_proofs():
    proofs = codec_source_proofs()
    names = ('codex-rs/utils/hia-native/src/learning_ledger_retrieval.rs', 'codex-rs/hepta-learning-ledger/src/retrieval_validation_native.rs', 'codex-rs/hepta-learning-ledger/src/retrieval_validation_oracle.rs', 'codex-rs/hepta-learning-ledger/src/retrieval_validation_tests.rs', 'hia/learning_ledger_retrieval.hepta', 'hia/learning_ledger_retrieval.buffer_contract.json', 'hia/tests/learning_ledger_retrieval_cases.py', 'hia/tests/learning_ledger_retrieval_differential.py', 'hia/tests/learning_ledger_retrieval_oracle.py', 'hia/tests/test_learning_ledger_retrieval_abi.py', 'hia/tests/learning_ledger_append_cases.py', 'hia/tests/learning_ledger_append_differential.py')
    proofs.extend(record(ROOT / name) for name in names)
    proofs.extend(record(path) for path in sorted((HERE / "fixtures/learning_ledger_retrieval").glob("*")) if path.is_file())
    return proofs


def bind_native(directory, profile, report):
    directory = Path(directory).resolve(strict=True)
    require(profile == "current-locked", "retrieval gate requires the current complete locked build")
    native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", profile, report)
    build, proof = read_json(directory / "build.json")
    row = build["modules"][MODULE]
    link = row["codex_link_abi"]
    source = record(ROOT / "hia" / (MODULE + ".hepta"), row["source_sha256"])
    require(row["core_sha256"] == CORE_SHA256
            and row["entry_profile"] == "borrowed-buffers-u32-v1"
            and link["symbol"] == SYMBOL and link["defined_symbols"] == [SYMBOL]
            and not link["undefined_symbols"] and report["native_build"]["current_manifest_verified"],
            "actual retrieval Core, native entry or complete build differs")
    raw = record(directory / (MODULE + ".so"), row["library_sha256"])
    named = record(directory / link["library"], link["library_sha256"])
    libraries = [{"symbol": name, "file": file, "source": source}
                 for name, file in (("f0", raw), (SYMBOL, named))]
    report["native_binding"] = {"directory": str(directory), "profile": profile,
                                "build": proof, "module": row, "libraries": libraries,
                                "current_manifest_verified": True}
    return libraries


def make_manifest(work):
    values = list(cases())
    require(len(values) == len({case.label for case in values}) == 3126,
            "fixed retrieval corpus identities differ")
    generator, raw = record(HERE / "learning_ledger_retrieval_cases.py", raw=True)
    manifest = {
        "schema": "hepta.learning-ledger.retrieval.inputs-only.v1",
        "actual_Rust_or_native_calls": 0, "expected_algorithm_in_Python": False,
        "case_count": len(values), "categories": dict(Counter(case.category for case in values)),
        "generator": {"bytes": len(raw), "sha256": sha(raw),
                      "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()},
        "cases": [], "total_request_bytes": 0}
    for index, case in enumerate(values):
        raw = case.request()
        manifest["cases"].append({
            "index": index, "label": case.label, "category": case.category, "bytes": len(raw),
            "sha256": sha(raw), "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
            "source_bytes": len(case.source), "control_bytes": len(case.control),
            "output_capacity": case.capacity})
        manifest["total_request_bytes"] += len(raw)
    require(manifest["categories"] == CATEGORIES and manifest["total_request_bytes"] == 2715307,
            "fixed retrieval corpus categories or framed bytes differ")
    proof = save(work / "case-input-manifest.json", manifest)
    require(proof["sha256"] == CORPUS_SHA256 and proof["bytes"] == 1115837,
            "complete fixed input corpus differs")
    return values, manifest, proof, generator


def audit_worker(worker, command, configuration, values, work):
    require(worker["schema"] == "hepta.learning-ledger.retrieval.original-differential.v1"
            and worker["passed"] is True and worker["failure"] is None and not worker["post_errors"]
            and worker["original_answers_count_complete"] is True
            and worker["native_count_complete"] is True
            and worker["original_answers_completed"] == worker["case_count"] == 3126
            and worker["actual_original_decision_expressions"] == 2876
            and worker["wire_admission_cases"] == 186 and worker["output_capacity_cases"] == 64
            and worker["native_attempts"] == worker["native_completed"] == 6252
            and worker["product_tests"] == 0 and worker["whole_crate_qualified"] is False
            and worker["source_or_registry_writes"] == 0,
            "actual retrieval worker did not complete its full separate scope")
    require(command["passed"] is True and command["returncode"] == 0
            and isinstance(command["pid"], int) and command["pid"] > 0
            and command["timeout_seconds"] == 180 and not command["timed_out"]
            and not command["cleanup_errors"] and not command["process_group_signals"],
            "actual worker command or cleanup differs")
    require(worker["inputs_before"] == worker["inputs_after"], "actual worker inputs changed")
    recheck(worker["inputs_before"])
    originals = worker["commands"]
    require(len(originals) == worker["original_processes_started"] == 1, "one real Rust batch required")
    original = originals[0]
    require(original["label"] == "original-batch"
            and original["command"] == [configuration["oracle"], "--batch"]
            and original["passed"] is True and original["returncode"] == 0
            and isinstance(original["pid"], int) and original["pid"] > 0
            and original["timeout_seconds"] == 60 and not original["timed_out"]
            and original["inherited_worker_pgid"] == command["pid"]
            and not original["process_signals"] and not original["cleanup_errors"]
            and not original["stream_errors"] and original["stderr"]["bytes"] == 0,
            "real original Rust batch identity or cleanup differs")
    command_record, command_proof = read_json(work / "original-batch.command.json")
    require(command_record == original, "durable original command differs from worker record")
    records = [worker["original_input"], worker["original_output"], worker["native_journal"],
               original["stdout"], original["stderr"], command_proof]
    recheck(records)
    require(original["stdout"] == worker["original_output"], "original stdout identity differs")
    payload = Path(worker["original_input"]["path"]).read_bytes()
    output = Path(worker["original_output"]["path"]).read_bytes()
    expected_answers = answers(output, values)
    journal_raw = Path(worker["native_journal"]["path"]).read_bytes()
    require(journal_raw.endswith(b"\n"), "native journal lacks final record delimiter")
    journal = [json.loads(line) for line in journal_raw.splitlines()]
    require(len(journal) == 12504, "complete attempt/result journal required")
    request_offset, ordinal = 0, 0
    symbols = Counter()
    for index, (case, expected) in enumerate(zip(values, expected_answers, strict=True)):
        request = case.request()
        require(payload[request_offset:request_offset + len(request)] == request,
                "actual original request bytes differ")
        require(expected["returned"] == {"original_decision": 8, "capacity_refusal": 0xfffffffe,
                                         "abi_refusal": 0xffffffff}[case.category],
                "actual Rust category admission differs")
        for library in configuration["libraries"]:
            attempt, result = journal[ordinal * 2:ordinal * 2 + 2]
            expected_attempt = {
                "kind": "attempt", "ordinal": ordinal, "index": index, "label": case.label,
                "category": case.category, "symbol": library["symbol"], "library_sha256": library["sha256"],
                "request_offset": request_offset, "request_bytes": len(request), "request_sha256": sha(request),
                "source_hex": case.source.hex(), "control_hex": case.control.hex(), "capacity": case.capacity,
                "original_offset": expected["offset"], "original_end": expected["end"]}
            require(attempt == expected_attempt, "actual native attempt/byte offsets differ")
            actual = result["actual"]
            require(set(actual) == {"returned", "output_hex", "full_output_hex", "source_unchanged",
                                  "workspace_unchanged", "output_guards_unchanged", "source_guard_bytes",
                                  "output_guard_bytes", "workspace_guard_bytes"}
                    and actual["returned"] == expected["returned"]
                    and bytes.fromhex(actual["output_hex"]) == expected["output"]
                    and bytes.fromhex(actual["full_output_hex"]) == b"\xa5" * 64 + expected["output"] + b"\xa5" * 64
                    and actual["source_unchanged"] is True and actual["workspace_unchanged"] is True
                    and actual["output_guards_unchanged"] is True
                    and actual["source_guard_bytes"] == actual["output_guard_bytes"] == actual["workspace_guard_bytes"] == 64,
                    "native full output/source/workspace/guard observation differs")
            require(result == {"kind": "result", "ordinal": ordinal, "index": index, "label": case.label,
                               "symbol": library["symbol"], "expected_returned": expected["returned"],
                               "expected_output_hex": expected["output"].hex(), "actual": actual, "passed": True},
                    "actual native result identity differs")
            symbols[library["symbol"]] += 1
            ordinal += 1
        request_offset += len(request)
    require(request_offset == len(payload) == 2715307 and ordinal == 6252
            and dict(symbols) == {"f0": 3126, SYMBOL: 3126},
            "complete actual request/native stream accounting differs")
    return {"original_cases": len(expected_answers), "original_decision_expressions": 2876,
            "capacity_controls": 64, "abi_controls": 186, "native_calls": ordinal,
            "journal_lines": len(journal), "original_processes": 1, "symbols": dict(symbols),
            "original_stdin": worker["original_input"], "original_stdout": worker["original_output"],
            "native_journal": worker["native_journal"], "proofs": records}


def main():
    parser = argparse.ArgumentParser(description="Current retrieval ABI versus retained original Rust decisions")
    parser.add_argument("--library-dir", required=True, type=Path)
    parser.add_argument("--build-profile", default="current-locked", choices=("current-locked",))
    parser.add_argument("--rustc", type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    path, work = work_directory(args.report)
    report = {"schema": "codex.hia.learning-ledger-retrieval-current-abi.v1", "passed": False,
              "commands": [], "skipped": 0, "retries": 0, "original_cases": 0, "native_calls": 0,
              "original_decision_expressions": 0, "execution_count_complete": False,
              "execution_status": "not_started", "failure": None, "post_errors": [],
              "actual_original_rust_executed": False, "production_rust_candidate_caller_executed": False,
              "whole_original_crate_qualification": False, "source_root": str(ROOT),
              "codec_event_or_envelope_executed": False,
              "source_scope": "Current HIA/bridge/Ledger/Types source; exact unchanged dc209/C2 retrieval validator only"}
    proofs = []
    worker_path = work / "worker"
    try:
        report["source_proofs"] = source_proofs()
        proofs.extend(report["source_proofs"])
        libraries = bind_native(args.library_dir, args.build_profile, report)
        proofs.extend(record(name, digest) for name, digest in report["inputs"].items())
        values, manifest, corpus_proof, generator = make_manifest(work)
        proofs.extend((corpus_proof, generator))
        report["case_manifest"] = corpus_proof
        oracle, original_proofs, env = build_original(work / "original", args.rustc, report)
        proofs.extend(original_proofs)
        direct = report["original_compilation"]["direct_rustc_command"]
        require(direct["passed"] is True and direct["returncode"] == 0 and direct["pid"] > 0,
                "actual original direct compilation differs")
        selected = [oracle, corpus_proof, generator, report["native_binding"]["build"],
                    *report["source_proofs"], *original_proofs, *(library["file"] for library in libraries)]
        unique = {}
        for proof in selected:
            require(unique.setdefault(proof["path"], proof) == proof, "conflicting worker input identity")
        configuration = {
            "schema": "hepta.learning-ledger.retrieval.current-differential-input.v1",
            "inputs": list(unique.values()), "oracle": oracle["path"], "environment": env,
            "cases": str(HERE / "learning_ledger_retrieval_cases.py"), "case_manifest": corpus_proof["path"],
            "libraries": [{"path": library["file"]["path"], "sha256": library["file"]["sha256"],
                           "symbol": library["symbol"]} for library in libraries],
            "original_compilation": {"returncode": direct["returncode"], "pid": direct["pid"],
                                     "direct_rustc_Cargo_commands": 0, "dependency_producer_Cargo_commands": 2},
            "native_build": report["native_binding"]}
        config = save(work / "worker-input.json", configuration)
        proofs.append(config)
        report["worker_input"] = config
        report["execution_status"] = "started"
        report["actual_original_rust_executed"] = None
        report["original_cases"] = report["native_calls"] = report["original_decision_expressions"] = None
        executed = execute("retrieval-byte-worker", [sys.executable, str(HERE / "learning_ledger_retrieval_differential.py"),
                           "--binding", config["path"], "--sha256", config["sha256"], "--output", str(worker_path)],
                           work, report, env, cwd=ROOT, timeout=180)
        report["worker_execution"] = executed
        worker, identity = read_json(worker_path / "report.json")
        proofs.append(identity)
        report["worker_report"] = identity
        accounting = audit_worker(worker, executed, configuration, values, worker_path)
        proofs.extend(accounting["proofs"])
        proofs.extend(worker["inputs_before"])
        report["accounting"] = accounting
        report["accounting_record"] = save(work / "accounting.json", accounting)
        proofs.append(report["accounting_record"])
        report.update(original_cases=3126, original_decision_expressions=2876, native_calls=6252,
                      output_capacity_cases=64, wire_admission_cases=186, original_processes=1,
                      checks=12504, execution_count_complete=True, execution_status="complete",
                      actual_original_rust_executed=True, passed=True)
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        proofs.extend(report.get("original_input_proofs", []))
        if (worker_path / "report.json").is_file():
            try:
                partial, identity = read_json(worker_path / "report.json")
                report["worker_report"] = identity
                started = sum(isinstance(row.get("pid"), int) and row["pid"] > 0
                              for row in partial.get("commands", []) if row.get("label") == "original-batch")
                report["original_processes_started"] = started
                report["actual_original_rust_executed"] = started > 0
                report["worker_completed_observations"] = {key: partial.get(key) for key in (
                    "original_answers_completed", "original_answers_count_complete", "native_attempts",
                    "native_completed", "native_count_complete", "actual_original_decision_expressions")}
                if not report["execution_count_complete"]:
                    report["original_cases"] = report["native_calls"] = report["original_decision_expressions"] = None
                    report["execution_status"] = "incomplete"
                proofs.append(identity)
                proofs.extend(partial.get("inputs_before", []))
            except BaseException as error:
                report["post_errors"].append({"worker_preservation": repr(error)})
        if report["execution_status"] == "started":
            report["execution_status"] = "incomplete"
        try:
            report["native_inputs_unchanged"] = recheck_inputs(report)
            require(report["native_inputs_unchanged"], "current complete native build changed")
        except BaseException as error:
            report["post_errors"].append({"native_recheck": repr(error)})
        try:
            require(source_proofs() == report.get("source_proofs", []), "current source identity set changed")
        except BaseException as error:
            report["post_errors"].append({"source_recheck": repr(error)})
        try:
            input_binding(report, proofs)
        except BaseException as error:
            report["post_errors"].append({"input_recheck": repr(error)})
        report["work_directory"] = str(work)
        report["output_records"] = []
        try:
            report["output_records"] = [record(item) for item in sorted(work.rglob("*"))
                                        if item.is_file() and "dependency-target" not in item.parts]
        except BaseException as error:
            report["post_errors"].append({"output_preservation": repr(error)})
        if report["post_errors"] or report["failure"] is not None:
            report["passed"] = False
        final_report(path, report)
    print(json.dumps({key: report[key] for key in ("passed", "original_cases", "native_calls", "execution_status")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
