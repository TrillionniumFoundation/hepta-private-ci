"""Isolated no-network worker gate/failure tests; no scientific training/evaluation."""

import argparse
import base64
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import zipfile

import numpy as np


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def packed(members):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, blob in members.items():
            archive.writestr(name, blob)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-map", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    source_map = json.loads(args.input_map.read_text())
    local = {name: Path(entry["local_path"]).read_bytes() for name, entry in source_map.items()}
    core = {name: blob for name, blob in local.items() if name.startswith("src/")}
    joint_names = ("reverse_array.py", "joint_model.py", "execution.py", "train_joint.py", "PROTOCOL.json")
    for name in joint_names:
        core["common_r3/" + name] = local["collections/r3_seed1103/r3/" + name]
    core_zip = packed(core)
    old_zip = packed({"old_bundle/data/train.npz": local["train.npz"],
                      "source/numpy_model.py": local["numpy_model.py"],
                      "old_bundle/data/test_inputs.npz": b"UNREAD_SYNTHETIC_SENTINEL_NOT_REAL_DATA"})
    blobs, contracts = {"fixture://restored": old_zip}, {}
    for name, blob in local.items():
        if "/result/" in name:
            url = "fixture://" + name
            blobs[url] = blob
            contracts[name] = {"url": url, "bytes": len(blob), "sha256": sha(blob)}
    config = {"core_b85": base64.b85encode(core_zip).decode(), "core_sha256": sha(core_zip),
              "core_members": {name: {"bytes": len(blob), "sha256": sha(blob)} for name, blob in core.items()},
              "joint_source_names": joint_names, "candidate_downloads": contracts,
              "restored_parts": [{"url": "fixture://restored", "bytes": len(old_zip), "sha256": sha(old_zip)}],
              "restored_sha256": sha(old_zip), "input_manifest": {
                  name: {"bytes": entry["bytes"], "sha256": entry["sha256"]} for name, entry in source_map.items()}}
    template = Path(__file__).with_name("shadow_worker_template.py")
    cases = ("valid_mock_output", "checksum_rejection_before_science", "child_failure_keeps_partial",
             "child_timeout_keeps_logs", "wrong_ids_rejected")
    records = []
    cwd = Path.cwd()
    for case in cases:
        spec = importlib.util.spec_from_file_location("shadow_fixture_" + case, template)
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        worker.CONFIG = config
        calls = []

        def fake_fetch(contract):
            blob = blobs[contract["url"]]
            if case == "checksum_rejection_before_science" and "/result/" in contract["url"]:
                blob += b"bad"
            return worker.checked_bytes(blob, contract)

        def fake_child(command, stdout, stderr, check, timeout):
            calls.append(command)
            stdout.write(b"ISOLATED MOCK; NO SCIENTIFIC EXECUTION\n")
            stderr.write(b"ISOLATED MOCK LOG\n")
            output = Path(command[-1])
            output.mkdir()
            (output / "partial.bin").write_bytes(b"PRESERVE MOCK PARTIAL")
            if case == "child_timeout_keeps_logs":
                raise subprocess.TimeoutExpired(command, timeout)
            if case == "child_failure_keeps_partial":
                return SimpleNamespace(returncode=7)
            with np.load("ndu_shadow_work/train.npz", allow_pickle=False) as archive:
                ids = archive["id"].copy()
            if case == "wrong_ids_rejected":
                ids[[0, 1]] = ids[[1, 0]]
            np.savez_compressed(output / "SHADOW_TRANSFER_ROWS.npz", ids=ids,
                seeds=np.repeat((1103, 2207, 3301), 3),
                models=np.tile(("initial_soft", "joint_moment", "joint_expected_net"), 3),
                conditional_tv=np.zeros((9, 1078, 6)))
            summary = {"completed_models": 9, "training_rows_per_model": 1078,
                       "source_sha256": {name: source_map["src/" + name]["sha256"] for name in
                                         ("diagnose_shadow_profile.py", "shadow_profile.py", "numeric_transfer_bound.py")},
                       "new_evaluation_data_read": False, "no_candidate_updates": True, "HIA_executed": False,
                       "fixture_only": True}
            (output / "SHADOW_TRANSFER_SUMMARY.json").write_text(json.dumps(summary))
            manifest = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                        for p in output.iterdir() if p.is_file()}
            (output / "FILE_MANIFEST.json").write_text(json.dumps(manifest))
            return SimpleNamespace(returncode=0)

        worker.fetch = fake_fetch
        real_run = worker.subprocess.run
        worker.subprocess.run = fake_child
        try:
            with tempfile.TemporaryDirectory(prefix="shadow_worker_fixture_") as directory:
                os.chdir(directory)
                status = worker.main()
                receipt = json.loads(Path("shadow_receipt.json").read_text())
                with zipfile.ZipFile("shadow_artifacts.zip") as artifact:
                    names = artifact.namelist()
                    assert "evidence/RUN_CONFIG.json" in names
                    if case != "valid_mock_output":
                        assert "evidence/FAILED_RUN.json" in names
                    if case in ("child_failure_keeps_partial", "child_timeout_keeps_logs"):
                        assert artifact.read("result/partial.bin") == b"PRESERVE MOCK PARTIAL"
                        assert "logs/stdout.log" in names and "logs/stderr.log" in names
                assert not Path("ndu_shadow_work/old_bundle/data/test_inputs.npz").exists()
                if case == "checksum_rejection_before_science":
                    assert status == 1 and not calls and not receipt["scientific_execution_started"]
                elif case == "valid_mock_output":
                    assert status == 0 and receipt["status"] == "complete" and len(calls) == 1
                else:
                    assert status == 1 and receipt["status"] == "failed" and len(calls) == 1
                records.append({"case": case, "passed": True, "exit_code": status,
                                "mock_child_calls": len(calls), "partial_artifact_collected": True})
        finally:
            os.chdir(cwd)
            worker.subprocess.run = real_run
    receipt = {"schema": "hepta.shadow-worker.isolated-qualification.v1", "passed": True,
               "cases": records, "template_sha256": sha(template.read_bytes()),
               "qualifier_sha256": sha(Path(__file__).read_bytes()),
               "scope": "All network and scientific subprocess calls mocked; fixtures removed. No actual R3 diagnostic/training or MNIST evaluation executed."}
    args.output.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
