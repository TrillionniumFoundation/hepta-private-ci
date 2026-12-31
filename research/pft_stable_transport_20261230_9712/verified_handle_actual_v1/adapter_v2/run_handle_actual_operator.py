"""One bounded actual child after a complete source/evidence preflight; never retries."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import handle_actual_common as common
import handle_actual_freeze as freeze_gate
import handle_actual_process as process
from handle_actual_operations import EXPECTED_API
from handle_actual_contract import PINS


def valid_public(public, frozen_sha):
    common.require(public["schema"] == "hepta.verified-handles.actual-result.v1" and
        public["status"] == "passed" and public["freeze_sha256"] == frozen_sha and
        public["freeze_unchanged"] is True and public["all_bound_bytes_unchanged"] is True,
        "successful unchanged public result")
    common.require(public["experiment_attempts"] == public["experiment_completions"] == 1 and
        public["operation_sequence_completed"] is True and
        public["all_exact_comparisons_passed"] is True, "one completed scientific sequence")
    common.require(public["JSON_parses"]["private_input"] == {"attempted": 4, "completed": 4},
        "four actual private documents")
    common.require(len(public["comparisons"]) == 13 and
        all(x["completed"] and x["equal"] for x in public["comparisons"]), "thirteen comparisons")
    common.require({x["label"] for x in public["comparisons"]} ==
        {"S" + str(i) for i in range(6)} | {"M" + str(i) for i in range(5)} | {"C0", "C1"},
        "fixed comparison objects")
    common.require(sum(x["method"] == "state_projection" for x in public["comparisons"]) == 5 and
        public["final_states"] == {"forward": PINS["expected_full"],
                                  "withdrawal": PINS["expected_withdrawn"]},
        "five state projections and original sealed final states")
    common.require(public["api_counts"] == {
        k: {"attempted": n, "completed": n} for k, n in EXPECTED_API.items()}, "fixed public API counts")
    for key in ("NPZ_reads", "model_forwards", "optimizer_calls", "candidate_constructions",
        "binary_encodes", "binary_decodes", "new_envelope_batch_preparations",
        "physical_network_experiments", "old_qualification_suites_rerun"):
        common.require(public[key] == 0, "actual scope")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    os.umask(0o077)
    common.require(args.out.is_absolute(), "absolute exclusive output")
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = {"schema": "hepta.verified-handles.actual-operator.v1", "status": "running",
        "retries": 0, "child": {}, "validation_errors": [], "artifacts": [],
        "NPZ_reads": 0, "model_forwards": 0, "optimizer_calls": 0, "candidate_constructions": 0,
        "binary_encodes": 0, "binary_decodes": 0, "physical_network_experiments": 0}
    files, freeze_record, before = {}, None, {}
    public = seal = None
    try:
        raw = common.read_bytes(args.freeze, common.FILE_CAP, result, "freeze_before")
        common.require(common.digest(raw) == args.freeze_sha256, "actual freeze SHA")
        freeze_record = dict(path=str(args.freeze), **common.identity(raw))
        frozen = common.parse_document(raw, result, "freeze", "operator_metadata")
        freeze_gate.validate_freeze(frozen)
        files = frozen["files"]
        paths = {x["path"] for x in files.values()}
        common.require({str(Path(__file__).resolve()), str(Path(process.__file__).resolve()),
                        str(process.CLEANUP.resolve())} <= paths, "frozen operator/helper")
        before, cached, errors = common.scan(files, result, "before", freeze_gate.QUALIFICATION_KEYS)
        result["source_before"], result["source_errors_before"] = before, errors
        common.require(not errors, "source preflight rejected; zero child starts")
        docs = {key: common.parse_document(cached[key], result, key, "operator_metadata")
                for key in freeze_gate.QUALIFICATION_KEYS}
        freeze_gate.validate_new_evidence(docs, frozen)
        cleanup = process.load_cleanup(result)
        command = [sys.executable, "-I", "-B", str(BASE / "run_handle_actual.py"),
            "--freeze", str(args.freeze), "--freeze-sha256", args.freeze_sha256,
            "--out", str(args.out / "audit")]
        process.child_once(command, args.out, "HANDLE_CHILD.private", process.ACTUAL_LIMITS,
                           cleanup, result["child"])
    except BaseException as error:
        result["validation_errors"].append({"stage": "preflight_or_child",
            "error_type": type(error).__name__, "error": str(error)})
    finally:
        try:
            common.require(bool(files), "source roster was not bound")
            after, _, errors = common.scan(files, result, "after")
            result["source_after"], result["source_errors_after"] = after, errors
            result["source_unchanged"] = bool(not errors and before == after and len(before) == len(files))
        except BaseException as error:
            result["source_unchanged"] = False
            result["validation_errors"].append({"stage": "source_after",
                "error_type": type(error).__name__, "error": str(error)})
        try:
            common.require(freeze_record is not None, "freeze was not bound")
            common.read_record(freeze_record, result, "freeze_after")
            result["freeze_unchanged"] = True
        except BaseException as error:
            result["freeze_unchanged"] = False
            result["validation_errors"].append({"stage": "freeze_after",
                "error_type": type(error).__name__, "error": str(error)})
    if result["child"].get("process_started"):
        try:
            raw = common.read_bytes(args.out / "audit/HANDLE_PUBLIC_RESULTS.json",
                                    common.FILE_CAP, result, "public_result")
            result["public"] = common.identity(raw)
            public = common.parse_document(raw, result, "public_result", "operator_metadata")
            valid_public(public, args.freeze_sha256)
            raw_seal = common.read_bytes(args.out / "audit/HANDLE_SEAL.json",
                                         common.FILE_CAP, result, "seal")
            seal = common.parse_document(raw_seal, result, "seal", "operator_metadata")
            common.require(seal["schema"] == "hepta.verified-handles.actual-seal.v1" and
                seal["status"] == "passed" and seal["freeze_sha256"] == args.freeze_sha256,
                "successful matching child seal")
            entries = {row["name"]: row for row in seal["files"]}
            common.require(set(entries) == {"FORWARD_STATE.private.json", "WITHDRAWAL_STATE.private.json",
                "HANDLE_AUDIT.private.json", "HANDLE_PUBLIC_RESULTS.json"} and
                len(seal["files"]) == 4, "exact child artifact roster")
            common.require({k: entries["HANDLE_PUBLIC_RESULTS.json"][k] for k in ("bytes", "sha256")} ==
                result["public"], "public/seal binding")
            inventory = {}
            for name, row in entries.items():
                record = dict(path=str(args.out / "audit" / name),
                              **{k: row[k] for k in ("bytes", "sha256")})
                data = common.read_record(record, result, "sealed_output:" + name)
                inventory[name] = common.identity(data)
            result["sealed_outputs"] = inventory
        except BaseException as error:
            result["validation_errors"].append({"stage": "child_result",
                "error_type": type(error).__name__, "error": str(error)})
    passed = bool(result["child"].get("normal_success") and result["source_unchanged"] and
        result["freeze_unchanged"] and public is not None and seal is not None and
        not result["validation_errors"])
    result["status"] = "passed" if passed else "failed"
    result["whole_operator_wall_seconds"] = time.monotonic() - started
    result["operator_self_cpu_seconds"] = time.process_time() - cpu
    result["operator_cost_scope"] = "source/evidence gate, one child plus bounded cleanup, source/output validation; excludes final receipt serialization"
    try:
        raw = json.dumps(result, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
        common.write_artifact(args.out, "HANDLE_OPERATOR_RECEIPT.json", raw, result)
    except BaseException as error:
        result.update(status="receipt_write_failed", receipt_error_type=type(error).__name__,
                      receipt_error=str(error))
        print(json.dumps({"complete_receipt_fallback": result}, sort_keys=True, allow_nan=False))
        return 1
    print(json.dumps({"status": result["status"], "public": result.get("public"),
                      "child": result["child"]}, sort_keys=True, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

