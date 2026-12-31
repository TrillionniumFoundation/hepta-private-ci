#!/usr/bin/env python3
"""Reviewed one-shot entry for the frozen 36-case SOURCE_ONLY menu.

External normal owner enforces wall/CPU/memory/log/total-file limits.
No provider dispatch, model/native import, sampling, or training.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import types

PER_FILE = 4 * 1024 * 1024
TOTAL_SOURCE = 12 * 1024 * 1024
ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def error_record(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:2048],
            "traceback": traceback.format_exc()[-8192:]}


def write_result(path, data):
    if len(data) > PER_FILE:
        raise ValueError("RESULT_above_4MiB")
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    actual = path.read_bytes()
    if actual != data:
        raise IOError("RESULT_full_readback_mismatch")
    return {"file": path.name, "bytes": len(actual), "sha256": digest(actual)}


def load_frozen_module(name, raw):
    module = types.ModuleType(name)
    module.__file__ = str(ROOT / (name + ".py"))
    module.__package__ = ""
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    before, after, payloads = {}, {}, {}
    primary, integrity, final_error = None, [], None
    work = {
        "cases_started": 0, "cases_completed": 0, "current_case": None,
        "checks_completed": 0, "checks_failed": 0,
        "lattice_pairs_started": 0, "lattice_pairs_completed": 0,
        "rows": [], "checks": [],
    }
    output = Path(args.output).resolve()
    output_created = source_complete = qualification_complete = False
    try:
        if output == ROOT or ROOT in output.parents or output in ROOT.parents:
            raise ValueError("output_must_be_separate_from_source_tree")
        output.mkdir(parents=False, exist_ok=False)
        output_created = True
        freeze_bytes = (ROOT / "SOURCE_FREEZE.json").read_bytes()
        before["SOURCE_FREEZE.json"] = {"bytes": len(freeze_bytes), "sha256": digest(freeze_bytes)}
        if digest(freeze_bytes) != args.freeze_sha256:
            raise ValueError("freeze_pin_mismatch")
        freeze = json.loads(freeze_bytes)
        if freeze.get("schema") != "hepta.ndu.first_passage_reset.freeze.v1":
            raise ValueError("freeze_schema")
        names = set()
        total = len(freeze_bytes)
        for item in freeze["files"]:
            name = item["name"]
            if name in names or Path(name).name != name or name == "SOURCE_FREEZE.json":
                raise ValueError("source_member_name")
            names.add(name)
            path = ROOT / name
            if path.is_symlink():
                raise ValueError("symlink_source")
            raw = path.read_bytes()
            total += len(raw)
            before[name] = {"bytes": len(raw), "sha256": digest(raw)}
            if len(raw) > PER_FILE or total > TOTAL_SOURCE:
                raise ValueError("source_size_limit")
            if before[name] != {"bytes": item["bytes"], "sha256": item["sha256"]}:
                raise ValueError("source_pin_mismatch:" + name)
            payloads[name] = raw
        required = {"RUN_FIXED_MENU.py", "lattice_first_passage.py", "reflection_renewal.py",
                    "qualify_checks.py", "MENU_SPEC.json", "FIRST_PASSAGE_RESET_NDU_ZH.md",
                    "IMPLEMENTATION_CONTRACT_ZH.md", "README.md"}
        if names != required:
            raise ValueError("complete_source_member_set")
        if (ROOT / "RUN_FIXED_MENU.py").read_bytes() != payloads["RUN_FIXED_MENU.py"]:
            raise ValueError("executing_entry_identity")
        source_complete = True
        spec = json.loads(payloads["MENU_SPEC.json"])
        if spec["schema"] != "hepta.ndu.first_passage_reset.menu.v1":
            raise ValueError("menu_schema")
        load_frozen_module("lattice_first_passage", payloads["lattice_first_passage.py"])
        load_frozen_module("reflection_renewal", payloads["reflection_renewal.py"])
        checker = load_frozen_module("qualify_checks", payloads["qualify_checks.py"])
        scientific_started = time.monotonic()
        try:
            checker.run_menu(spec, work)
            qualification_complete = True
        finally:
            work["scientific_seconds"] = time.monotonic() - scientific_started
        if work["checks_failed"]:
            raise AssertionError("qualification_predicates_failed")
    except BaseException as exc:
        primary = error_record(exc)
    finally:
        for name, original in before.items():
            try:
                raw = (ROOT / name).read_bytes()
                after[name] = {"bytes": len(raw), "sha256": digest(raw)}
                if after[name] != original:
                    integrity.append({"name": name, "error": "changed_identity"})
            except BaseException as exc:
                integrity.append({"name": name, "error": error_record(exc)})
        if source_complete and set(after) != set(before):
            integrity.append({"error": "incomplete_after_identity_set"})
    passed = primary is None and not integrity and qualification_complete
    result = {
        "schema": "hepta.ndu.first_passage_reset.result.v1",
        "status": "PASS" if passed else "FAIL",
        "qualification_scope": "exact_finite_lattice_first_hit_and_reset_interface",
        "continuous_Brownian_or_HCSN_qualification": False,
        "new_risk_root_calls": 0, "new_sqrt_calls": 0, "new_exp_calls": 0,
        "stochastic_samples": 0, "native_calls": 0, "training_calls": 0,
        "provider_calls_by_candidate": 0,
        "source_complete": source_complete, "qualification_complete": qualification_complete,
        "partial_case_work_unknown": work["current_case"] is not None,
        "before": before, "after": after,
        "primary_failure": primary, "integrity_failures": integrity,
        "output_directory_created": output_created,
        "work": work, "owner_seconds_before_save": time.monotonic() - started,
    }
    seal = None
    try:
        if not output_created:
            raise IOError("fresh_output_not_created")
        data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
        seal = write_result(output / "RESULT.json", data)
    except BaseException as exc:
        final_error = error_record(exc)
    summary = {
        "status": "PASS" if passed and seal is not None else "FAIL",
        "cases_started": work["cases_started"], "cases_completed": work["cases_completed"],
        "checks_completed": work["checks_completed"], "checks_failed": work["checks_failed"],
        "current_case": work["current_case"], "source_complete": source_complete,
        "qualification_complete": qualification_complete,
        "primary_failure": primary, "integrity_failures": integrity[:16],
        "final_write_failure": final_error, "result_seal": seal,
        "result_partial_file_present": output_created and (output / "RESULT.json").exists(),
        "continuous_Brownian_or_HCSN_qualification": False,
    }
    try:
        sys.stdout.write(json.dumps(summary, ensure_ascii=False, sort_keys=True) + "\n")
        sys.stdout.flush()
    except BaseException:
        return 3
    return 0 if passed and seal is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())

