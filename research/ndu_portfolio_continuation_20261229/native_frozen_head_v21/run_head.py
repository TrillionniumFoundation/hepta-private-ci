#!/usr/bin/env python3
"""Run one pre-reviewed frozen native-head menu. Never retry or alter the menu."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

FILE_LIMIT = 4*1024*1024
TOTAL_LIMIT = 12*1024*1024
FINAL_RECEIPT_RESERVE = 1024*1024
EMERGENCY_STDOUT_LIMIT = 65536
FINAL_FILE_LIMIT = FINAL_RECEIPT_RESERVE-EMERGENCY_STDOUT_LIMIT
DATA_LIMIT = TOTAL_LIMIT-FINAL_RECEIPT_RESERVE
OUTPUT_SEALS = {}


FIXED_FIXTURE_PINS = {
    "trained_raw.hcsnq": {"bytes": 1526, "sha256": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299"},
    "development_inputs.bin": {"bytes": 240715, "sha256": "ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6"},
    "holdout16.golden": {"bytes": 116400, "sha256": "e6d801736a500968ce56614589357055295d47011ea5cc9ec6c7beed1f13fb86"},
}


def observe(path):
    try:
        return {"state": "READ", **pin(path.read_bytes())}
    except BaseException as error:
        return {"state": "READ_ERROR", "error_type": type(error).__name__, "error": str(error)}


def artifact_inventory(root):
    result = {}
    try:
        items = list(root.iterdir())
    except BaseException as error:
        return {"inventory_error": {"state": "READ_ERROR", "error": str(error)}}
    for path in items:
        value = observe(path)
        result[path.name] = ({k: value[k] for k in ("bytes", "sha256")}
                             if value["state"] == "READ" else value)
    return result


def track(targets, label, path, expected):
    targets[label] = {"path": path, "expected": expected, "before": observe(path)}


def inspect_final(targets, output, jobs):
    all_targets = dict(targets)
    for name, expected in OUTPUT_SEALS.items():
        all_targets["output:"+name] = {"path": output/name, "expected": expected,
                                      "before": {"state": "READ", **expected}}
    for job in jobs:
        for name, expected in job.get("logs", {}).items():
            if set(expected) == {"bytes", "sha256"}:
                all_targets["capture:"+name] = {"path": output/name, "expected": expected,
                                               "before": {"state": "READ", **expected}}
            else:
                all_targets["capture:"+name] = {"path": output/name, "expected": None,
                                               "before": expected}
    checks, errors = [], []
    for label, item in all_targets.items():
        after, before, expected = observe(item["path"]), item["before"], item["expected"]
        matched = lambda x: expected is not None and x.get("state") == "READ" and all(x.get(k) == v for k, v in expected.items())
        ok = matched(before) and matched(after)
        checks.append({"label": label, "expected": expected, "before": before,
                       "after": after, "identity_ok": ok})
        if not ok:
            errors.append({"label": label, "reason": "before/after identity missing, unreadable or mismatched"})
    known = {item["path"] for item in all_targets.values()}
    try:
        for path in output.iterdir():
            if path.is_file() and path not in known:
                checks.append({"label": "unsealed_output:"+path.name, "expected": None,
                               "before": {"state": "NOT_SEALED"}, "after": observe(path),
                               "identity_ok": False})
                errors.append({"label": "unsealed_output:"+path.name, "reason": "partial or unsealed file preserved"})
    except BaseException as error:
        errors.append({"label": "output_directory", "reason": str(error)})
    return checks, errors


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_pin(path, size, digest):
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("fixed input identity: "+path.name)
    return raw


def encoded(value):
    if isinstance(value, Fraction):
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 262144:
            raise ValueError("fixed rational bit limit")
        return {"n_hex": hex(value.numerator), "d_hex": hex(value.denominator)}
    if isinstance(value, dict):
        return {k: encoded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(v) for v in value]
    return value


def write_bytes(root, name, raw):
    final = name == "RESULT.json"
    per_file = FINAL_FILE_LIMIT if final else FILE_LIMIT
    total = TOTAL_LIMIT-EMERGENCY_STDOUT_LIMIT if final else DATA_LIMIT
    if len(raw) > per_file or sum(p.stat().st_size for p in root.iterdir()
                                 if p.is_file())+len(raw) > total:
        raise ValueError("fixed artifact budget with final receipt reserve: "+name)
    with (root/name).open("xb") as f:
        f.write(raw)
    if (root/name).read_bytes() != raw:
        raise OSError("artifact full readback")
    if not final:
        OUTPUT_SEALS[name] = pin(raw)


def write_json(root, name, data):
    raw = (json.dumps(encoded(data), sort_keys=True, indent=2)+"\n").encode()
    write_bytes(root, name, raw)
    return raw


def check_sources(root, raw):
    manifest = json.loads(raw)
    if manifest.get("schema") != "hepta.native_head.source_pins.v1":
        raise ValueError("source manifest schema")
    result = {}
    for name, expected in manifest["files"].items():
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("flat source member path")
        content = read_pin(root/name, expected["bytes"], expected["sha256"])
        result[name] = pin(content)
    if (root/"run_head.py").read_bytes() != Path(__file__).read_bytes():
        raise ValueError("running entry differs from checked entry")
    return result


def capture(binary, model, inputs, output, stage, jobs):
    if sum(f.stat().st_size for f in output.iterdir() if f.is_file())+262144 > DATA_LIMIT:
        raise ValueError("reserve for fixed bounded native capture")
    stdout, stderr, target = output/(stage+".stdout"), output/(stage+".stderr"), output/(stage+".json")
    entry = {"stage": stage, "returncode": None, "timeout": False}
    jobs.append(entry)
    start = time.monotonic()
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            result = subprocess.run([str(binary), str(model), str(inputs), str(target)],
                                    stdout=out, stderr=err, timeout=120, check=False)
        entry["returncode"] = result.returncode
    except subprocess.TimeoutExpired:
        entry["timeout"] = True
        raise
    finally:
        entry["elapsed_seconds"] = time.monotonic()-start
        entry["logs"] = {}
        for path in (stdout, stderr, target):
            value = observe(path)
            entry["logs"][path.name] = ({k: value[k] for k in ("bytes", "sha256")}
                                        if value["state"] == "READ" else value)
    if entry["returncode"] != 0:
        raise RuntimeError("native capture failed; no retry: "+stage)
    return json.loads(target.read_text())



def preserved_failure(value):
    """Keep full errors when bounded; otherwise retain an explicit pinned prefix."""
    if value is None:
        return None
    raw = json.dumps(value, sort_keys=True, ensure_ascii=True,
                     separators=(",", ":")).encode("ascii")
    if len(raw) <= 12288:
        return value
    return {"complete": False, "original_json_pin": pin(raw),
            "serialized_json_prefix": raw[:4096].decode("ascii"),
            "truncation_reason": "bounded emergency stdout; original result may be partial"}


def emit_final_failure(output, original_failure, integrity_failure, error,
                       head_write_sealed):
    final_error = {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc()}
    report = {"schema": "hepta.native_head.final_receipt_failure.v2_1",
              "status": "FAILED_FINAL_RECEIPT",
              "failure": preserved_failure(original_failure),
              "integrity_failure": preserved_failure(integrity_failure),
              "final_receipt_failure": preserved_failure(final_error),
              "result_file_observation": preserved_failure(observe(output/"RESULT.json")),
              "head_gradient_ascent_updates_written": int(head_write_sealed),
              "normal_provider_status": "not_observed_by_candidate",
              "final_receipt_complete": False}
    raw = (json.dumps(report, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"))+"\n").encode("ascii")
    if len(raw) > EMERGENCY_STDOUT_LIMIT:
        raise RuntimeError("emergency stdout bound invariant")
    sys.stdout.write(raw.decode("ascii"))
    sys.stdout.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute-reviewed-head-menu", action="store_true")
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--source-pins-bytes", type=int, required=True)
    p.add_argument("--source-pins-sha256", required=True)
    p.add_argument("--fixtures", type=Path, required=True)
    p.add_argument("--native-binary", type=Path, required=True)
    p.add_argument("--native-binary-bytes", type=int, required=True)
    p.add_argument("--native-binary-sha256", required=True)
    p.add_argument("--build-receipt", type=Path, required=True)
    p.add_argument("--build-receipt-bytes", type=int, required=True)
    p.add_argument("--build-receipt-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    if not args.execute_reviewed_head_menu:
        p.error("SOURCE_ONLY staging cannot execute the scientific menu")
    root, output, binary = args.source_root.resolve(), args.output.resolve(), args.native_binary.resolve()
    output.mkdir(parents=True, exist_ok=False)
    before_sources, after_sources, fixture_pins = {}, {}, {}
    jobs, work, failure, certificate = [], {}, None, None
    unique_inputs = None
    source_raw, native_raw, build_raw = None, None, None
    targets = {}
    start = time.monotonic()
    for name, expected in FIXED_FIXTURE_PINS.items():
        track(targets, "fixture:"+name, args.fixtures/name, expected)
    track(targets, "binary", binary, {"bytes": args.native_binary_bytes, "sha256": args.native_binary_sha256})
    track(targets, "build_receipt", args.build_receipt, {"bytes": args.build_receipt_bytes, "sha256": args.build_receipt_sha256})
    track(targets, "source_manifest", root/"SOURCE_PINS.json", {"bytes": args.source_pins_bytes, "sha256": args.source_pins_sha256})
    try:
        source_raw = read_pin(root/"SOURCE_PINS.json", args.source_pins_bytes, args.source_pins_sha256)
        for name, expected in json.loads(source_raw)["files"].items():
            if "/" in name or "\\" in name or name in ("", ".", ".."):
                raise ValueError("flat source member path")
            track(targets, "source:"+name, root/name, expected)
        before_sources = check_sources(root, source_raw)
        required = {"head_math.py", "head_contract.py", "head_certificate.py",
                    "head_negatives.py", "run_head.py", "capture.rs", "hcsn_qvi.rs", "HEAD_MENU.json"}
        if not required <= set(before_sources):
            raise ValueError("complete source entry points")
        native_raw = read_pin(binary, args.native_binary_bytes, args.native_binary_sha256)
        build_raw = read_pin(args.build_receipt, args.build_receipt_bytes, args.build_receipt_sha256)
        sys.path.insert(0, str(root))
        from head_contract import (NATIVE_SHA, read_fixtures, frozen_inputs, pack_inputs,
                                   validate_capture, sha)
        from head_certificate import base_gradient, propose_model, certify
        from head_negatives import run_negatives
        if before_sources["hcsn_qvi.rs"]["sha256"] != NATIVE_SHA:
            raise ValueError("authoritative native source")
        menu = json.loads((root/"HEAD_MENU.json").read_text())
        if (menu.get("schema") != "hepta.native_head.fixed_menu.v2"
                or menu["native_forward_calls_if_complete"] != 12 or menu["step"] != "1/128"
                or menu["negative_contract_rejections"] != 16):
            raise ValueError("fixed menu identity")
        fixtures = read_fixtures(args.fixtures)
        fixture_pins = {n: pin(b) for n, b in fixtures.items()}
        inputs = frozen_inputs(fixtures)
        unique_inputs = len({tuple(w for row in c for w in row) for c in inputs})
        packed = pack_inputs(inputs)
        raw_model = fixtures["trained_raw.hcsnq"]
        write_bytes(output, "INPUTS.bin", packed)
        write_bytes(output, "BEFORE.hcsnq", raw_model)
        before = capture(binary, output/"BEFORE.hcsnq", output/"INPUTS.bin", output, "BEFORE_CAPTURE", jobs)
        old_records = validate_capture(before, raw_model, inputs)
        baseline = base_gradient(raw_model, old_records, work)
        write_json(output, "BASE_GRADIENT.json", baseline)
        after_model, operations = propose_model(raw_model, baseline)
        write_bytes(output, "AFTER.hcsnq", after_model)
        write_json(output, "UPDATE_OPERATIONS.json", operations)
        after = capture(binary, output/"AFTER.hcsnq", output/"INPUTS.bin", output, "AFTER_CAPTURE", jobs)
        new_records = validate_capture(after, after_model, inputs)
        certificate = certify(raw_model, after_model, old_records, new_records, baseline, work)
        write_json(output, "CERTIFICATE.json", certificate)
        negatives = run_negatives(raw_model, before, inputs)
        write_bytes(output, "NEGATIVES.jsonl", "".join(json.dumps(x, sort_keys=True)+"\n"
                    for x in negatives).encode())
        if len(negatives) != 16 or not all(x["pass"] for x in negatives):
            raise ArithmeticError("fixed negative menu failed")
        if {n: pin(b) for n, b in read_fixtures(args.fixtures).items()} != fixture_pins:
            raise ValueError("fixture bytes changed")
        if binary.read_bytes() != native_raw or args.build_receipt.read_bytes() != build_raw:
            raise ValueError("binary or external build receipt changed")
        if (output/"INPUTS.bin").read_bytes() != packed or (output/"BEFORE.hcsnq").read_bytes() != raw_model:
            raise ValueError("preserved native inputs changed")
        if (output/"AFTER.hcsnq").read_bytes() != after_model:
            raise ValueError("stored native update changed")
        if certificate["B_native"] <= 0:
            failure = {"type": "NoPositiveCertificate", "message": "fixed step retained; no retry"}
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}

    finally:
        identity_checks, integrity_errors = inspect_final(targets, output, jobs)
        integrity_failure = {"errors": integrity_errors} if integrity_errors else None
        after_sources = {row["label"][7:]: {k: row["after"][k] for k in ("bytes", "sha256")}
                         for row in identity_checks if row["label"].startswith("source:")
                         and row["after"].get("state") == "READ"}
    observed_calls, observed_ticks, missing_capture = 0, 0, False
    for job in jobs:
        saved = output/(job["stage"]+".json")
        try:
            observed = json.loads(saved.read_text())
            observed_calls += observed["native_forward_calls"]
            observed_ticks += observed["native_ticks"]
            missing_capture = missing_capture or observed["failed_partial_ticks_unknown"]
        except Exception:
            missing_capture = True
    status = "FAILED_OR_INCOMPLETE" if failure or integrity_failure else certificate["status"]
    head_write_sealed = "AFTER.hcsnq" in OUTPUT_SEALS
    head_file_observation = observe(output/"AFTER.hcsnq")
    head_file_unknown = (head_file_observation["state"] == "READ_ERROR"
                         and head_file_observation.get("error_type") != "FileNotFoundError")
    head_file_unsealed = head_file_observation["state"] == "READ" and not head_write_sealed
    receipt = {"schema": "hepta.native_head.fixed_menu.result.v2_1", "status": status,
               "failure": failure, "integrity_failure": integrity_failure,
               "identity_checks": identity_checks, "final_receipt_reserved_bytes": FINAL_RECEIPT_RESERVE,
               "ordinary_artifact_budget_bytes": DATA_LIMIT,
               "final_result_file_limit_bytes": FINAL_FILE_LIMIT,
               "emergency_stdout_reserved_bytes": EMERGENCY_STDOUT_LIMIT,
               "elapsed_seconds": time.monotonic()-start, "jobs": jobs,
               "source_before": before_sources, "source_after": after_sources,
               "source_unchanged": bool(before_sources) and before_sources == after_sources
                   and all(row["identity_ok"] for row in identity_checks
                           if row["label"].startswith("source:") or row["label"] == "source_manifest"),
               "fixture_pins": fixture_pins, "analytic_work": work,
               "unique_input_sequences": unique_inputs, "declared_duplicate_pairs": [[0, 2], [1, 3]],
               "native_forward_calls_observed": observed_calls,
               "successful_native_ticks_observed": observed_ticks,
               "failed_partial_native_work_unknown": missing_capture,
               "head_gradient_ascent_updates_written": int(head_write_sealed),
               "head_update_write_seal": OUTPUT_SEALS.get("AFTER.hcsnq"),
               "head_update_file_observation": head_file_observation,
               "head_update_unsealed_file_present": head_file_unsealed,
               "head_update_partial_presence_unknown": head_file_unknown,
               "full_body_optimizer_steps": 0, "native_backward_calls": 0,
               "head_update_binary_operations_if_complete": 180,
               "head_gradient_RNE_conversions_if_complete": 90,
               "normal_provider_status": "not_observed_by_candidate",
               "build_provenance_external_receipt_only": True,
               "build_receipt_pin": pin(build_raw) if build_raw is not None else None,
               "native_binary_pin": pin(native_raw) if native_raw is not None else None,
               "artifacts": artifact_inventory(output),
               "scientific_scope": "single shared trained_raw head; fixed authored payoff; frozen features"}
    try:
        expected_receipt = write_json(output, "RESULT.json", receipt)
        raw = (output/"RESULT.json").read_bytes()
        if raw != expected_receipt:
            raise OSError("final receipt second full readback")
    except BaseException as error:
        emit_final_failure(output, failure, integrity_failure, error, head_write_sealed)
        return 1
    print(json.dumps({"status": status, "result_pin": pin(raw),
                      "normal_provider_status": "not_observed_by_candidate"}))
    return 0 if status == "CERTIFIED_POSITIVE_FIXED_HEAD" else 1


if __name__ == "__main__":
    sys.exit(main())
