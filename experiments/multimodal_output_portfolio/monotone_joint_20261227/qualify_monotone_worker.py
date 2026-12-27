"""Synthetic no-network/no-training tests of R4 gates and failure collection."""

import argparse
import base64
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile

import numpy as np


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def contract(blob):
    return {"bytes": len(blob), "sha256": digest(blob)}


def packed(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, blob in members.items():
            archive.writestr(name, blob)
    return buffer.getvalue()


def qualify(template):
    prefix = "collections/r3_seed1103/"
    core = {"src/" + name: b"SYNTHETIC FIXTURE ONLY; NEVER EXECUTED\n" for name in
            ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")}
    for name in ("reverse_array.py", "joint_model.py", "execution.py", "train_joint.py", "PROTOCOL.json"):
        core[prefix + "r3/" + name] = b"SYNTHETIC R3 SOURCE FIXTURE ONLY\n"
    train_buffer = io.BytesIO()
    np.savez_compressed(train_buffer, id=np.arange(1078, dtype=np.int64))
    train_blob = train_buffer.getvalue()
    old_zip = packed({"old_bundle/data/train.npz": train_blob,
                      "old_bundle/data/test_inputs.npz": b"SYNTHETIC UNREAD SENTINEL; NO REAL EVALUATION DATA"})
    core_zip = packed(core)
    blobs, downloads = {"fixture://restored": old_zip}, {}
    input_manifest = {name: contract(blob) for name, blob in core.items()}
    input_manifest["train.npz"] = contract(train_blob)
    for name in ("CANDIDATE_SEAL.json", "joint_moment.npz", "joint_expected_net.npz"):
        blob, target = b"SYNTHETIC COEFFICIENT BYTES; NEVER LOADED", prefix + "result/" + name
        url = "fixture://" + target
        blobs[url] = blob
        downloads[target] = {"url": url, **contract(blob)}
        input_manifest[target] = contract(blob)
    config = {"seed": 1103, "core_b85": base64.b85encode(core_zip).decode(), "core_sha256": digest(core_zip),
              "core_members": {name: contract(blob) for name, blob in core.items()},
              "candidate_downloads": downloads, "input_manifest": input_manifest,
              "restored_parts": [{"url": "fixture://restored", **contract(old_zip)}], "restored_sha256": digest(old_zip)}
    cases = ("valid_mock_output", "checksum_rejection_before_science", "child_failure_keeps_partial",
             "child_timeout_keeps_logs", "wrong_training_ids_rejected", "worsening_moment_rejected", "mutated_input_rejected")
    records, previous_cwd = [], Path.cwd()
    for case in cases:
        spec = importlib.util.spec_from_file_location("r4_fixture_" + case, template)
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        worker.CONFIG = config
        calls = []

        def fake_fetch(entry):
            blob = blobs[entry["url"]]
            if case == "checksum_rejection_before_science" and "/result/" in entry["url"]:
                blob += b"TAMPER"
            return worker.checked(blob, entry)

        def fake_child(command, log_base, remaining):
            calls.append(command)
            log_base.with_suffix(".stdout.log").write_bytes(b"SYNTHETIC MOCK; NO TRAINING OR EVALUATION\n")
            log_base.with_suffix(".stderr.log").write_bytes(b"SYNTHETIC CHILD LOG\n")
            output = Path(command[-1])
            output.mkdir()
            (output / "partial.bin").write_bytes(b"RETAIN SYNTHETIC PARTIAL")
            if case == "child_timeout_keeps_logs":
                return {"exit_code": 124, "termination_reason": "wall_timeout", "logs_truncated": False}
            if case == "child_failure_keeps_partial":
                return {"exit_code": 7, "termination_reason": None, "logs_truncated": False}
            ids = np.arange(1078, dtype=np.int64)
            if case == "wrong_training_ids_rejected":
                ids[[0, 1]] = ids[[1, 0]]
            final = 0.5 if case == "worsening_moment_rejected" else 0.3
            np.savez_compressed(output / "retained_training_law.npz", id=ids,
                                moment=np.full(1078, final), mass=np.ones(1078), quality=np.zeros(1078),
                                macs=np.full(1078, 5992), net=np.zeros(1078))
            (output / "retained_parameters.npz").write_bytes(b"SYNTHETIC FINAL PARAMETER BYTES; NEVER LOADED")
            seal = {"seed": 1103, "source_sha256": {name: input_manifest["src/" + name]["sha256"] for name in
                    ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")}, "training_rows": 1078,
                    "complete_leaves_per_input": 320, "new_evaluation_data_read": False,
                    "frozen_r2_r3_candidates_modified": False, "frozen_21_comparison_family_modified": False,
                    "accepted_steps": 1, "termination": "gradient_tolerance", "selected_initial_moment": 0.4,
                    "retained_moment": final, "initial_moments": {"joint_moment": 0.4, "joint_expected_net": 0.41},
                    "retained_root_ce": -math.log(final) / 2, "initial_root_ce": -math.log(0.4) / 2,
                    "retained_parameters_sha256": digest((output / "retained_parameters.npz").read_bytes()),
                    "retained_training_law_sha256": digest((output / "retained_training_law.npz").read_bytes()),
                    "fixture_only": True}
            (output / "CANDIDATE_SEAL.json").write_text(json.dumps(seal))
            manifest = {path.name: contract(path.read_bytes()) for path in output.iterdir() if path.is_file()}
            (output / "FILE_MANIFEST.json").write_text(json.dumps(manifest))
            if case == "mutated_input_rejected":
                Path("ndu_r4_work/src/monotone_method.py").write_bytes(b"MUTATED SYNTHETIC SOURCE")
            return {"exit_code": 0, "termination_reason": None, "logs_truncated": False}

        worker.fetch = fake_fetch
        original_run = worker.run_child
        worker.run_child = fake_child
        try:
            with tempfile.TemporaryDirectory(prefix="ndu_r4_worker_fixture_") as temporary:
                os.chdir(temporary)
                status = worker.main()
                receipt = json.loads(Path("r4_receipt.json").read_text())
                with zipfile.ZipFile("r4_artifacts.zip") as archive:
                    names = archive.namelist()
                    if "evidence/RUN_CONFIG.json" not in names:
                        raise AssertionError("Input bindings were not collected")
                    if case != "valid_mock_output" and "evidence/FAILED_RUN.json" not in names:
                        raise AssertionError("Failure evidence was not collected")
                    if case in ("child_failure_keeps_partial", "child_timeout_keeps_logs"):
                        if archive.read("result/partial.bin") != b"RETAIN SYNTHETIC PARTIAL":
                            raise AssertionError("Partial result was discarded")
                        if not {"logs/child.stdout.log", "logs/child.stderr.log"}.issubset(names):
                            raise AssertionError("Child logs were discarded")
                if Path("ndu_r4_work/old_bundle/data/test_inputs.npz").exists():
                    raise AssertionError("An undeclared evaluation member was materialized")
                if case == "checksum_rejection_before_science":
                    if status != 1 or calls or receipt["scientific_execution_started"]:
                        raise AssertionError("Bad input reached scientific execution")
                elif case == "valid_mock_output":
                    if status != 0 or receipt["status"] != "complete" or len(calls) != 1:
                        raise AssertionError("Valid synthetic completion was rejected")
                elif status != 1 or receipt["status"] != "failed" or len(calls) != 1:
                    raise AssertionError("Failed synthetic run was declared complete")
                records.append({"case": case, "passed": True, "exit_code": status, "mock_child_calls": len(calls)})
        finally:
            worker.run_child = original_run
            os.chdir(previous_cwd)
    spec = importlib.util.spec_from_file_location("r4_real_bounded_child_fixture", template)
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    child_cases = (
        ("bounded_child_normal", "import sys; print('normal stdout'); print('normal stderr', file=sys.stderr)", 3.0, 0, None),
        ("bounded_child_timeout", "import time; time.sleep(10)", 0.08, 124, "wall_timeout"),
        ("bounded_child_log_stop", "import os\nwhile True: os.write(1, b'x' * 4096)\n", 3.0, 137, "log_budget_stop"),
    )
    for name, code, timeout, expected_exit, expected_reason in child_cases:
        with tempfile.TemporaryDirectory(prefix="ndu_r4_child_fixture_") as temporary:
            log_base = Path(temporary) / "child"
            result = worker.run_child([sys.executable, "-c", code], log_base, timeout)
            if result["exit_code"] != expected_exit or result["termination_reason"] != expected_reason or result["logs_truncated"]:
                raise AssertionError("Bounded child did not preserve its declared termination state")
            for stream in ("stdout", "stderr"):
                if Path(result[stream]).stat().st_size != result["log_bytes"][stream]:
                    raise AssertionError("Bounded child did not collect every recorded log byte")
            if max(result["log_bytes"].values()) > worker.LOG_COLLECTED_BOUND:
                raise AssertionError("Actual child log exceeded the proved bound")
            records.append({"case": name, "passed": True, "exit_code": result["exit_code"],
                            "termination_reason": result["termination_reason"], "log_bytes": result["log_bytes"],
                            "logs_truncated": False, "scientific_execution": False})
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    template = Path(__file__).with_name("monotone_worker_template.py")
    records = qualify(template)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({"schema": "hepta.ndu.monotone-worker.isolated-qualification.v1", "all_passed": True, "cases": records,
                   "template_sha256": digest(template.read_bytes()), "qualifier_sha256": digest(Path(__file__).read_bytes()),
                   "scope": "All downloads and scientific subprocesses replaced by synthetic fixtures. Three additional real child processes exercise only print/sleep/log-burst termination. No training, original data read or evaluation executed.",
                   "temporary_fixtures_removed": True}, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"cases": len(records), "all_passed": True, "output": str(args.output)}))
