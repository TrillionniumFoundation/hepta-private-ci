#!/usr/bin/env python3
"""Execute the compiled actual-crate example under independently supplied pins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--package-root", required=True)
    p.add_argument("--source-freeze", required=True)
    p.add_argument("--expected-source-freeze", required=True)
    p.add_argument("--executable", required=True)
    p.add_argument("--expected-executable", required=True)
    p.add_argument("--export", required=True)
    p.add_argument("--expected-export", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    root = Path(args.package_root).resolve()
    export_path = Path(args.export).resolve()
    executable = Path(args.executable).resolve()
    freeze_bytes = Path(args.source_freeze).read_bytes()
    assert sha(freeze_bytes) == args.expected_source_freeze
    freeze = json.loads(freeze_bytes)

    def verify_members():
        for member in freeze["members"]:
            path = (root / member["path"]).resolve()
            assert path.is_relative_to(root)
            data = path.read_bytes()
            assert len(data) == member["bytes"]
            assert sha(data) == member["sha256"], member["path"]

    verify_members()
    assert sha(executable.read_bytes()) == args.expected_executable
    assert sha(export_path.read_bytes()) == args.expected_export
    export = json.loads(export_path.read_text())
    assert [c["name"] for c in export["cases"]] == ["axis", "alternating", "mixed"]
    artifacts = []
    for case in export["cases"]:
        path = export_path.parent / case["file"]
        data = path.read_bytes()
        assert len(data) == 248 and sha(data) == case["sha256"]
        artifacts.append((path, data))
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    receipt = {"schema": "hepta.native24-cyclic.actual-crate-cold-host.v1",
        "completed": False, "source_freeze_sha256": args.expected_source_freeze,
        "executable_sha256": args.expected_executable,
        "artifact_export_sha256": args.expected_export,
        "hostname": platform.node(), "platform": platform.platform(),
        "libc": platform.libc_ver(), "runner_pid": os.getpid(),
        "started_unix_ns": time.time_ns(), "commands": [],
        "production_adoption": False, "new_python_science_calls": 0}

    def argv(case, path):
        return [str(executable), str(path), case["sha256"], export["session_id"],
                export["physical_source_sha256"], *export["owner_result_sha256"],
                case["boundary_sha256"]]

    def run(label, command):
        start = time.monotonic()
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=15, check=False)
        (out / f"{label}.stdout").write_bytes(proc.stdout)
        (out / f"{label}.stderr").write_bytes(proc.stderr)
        receipt["commands"].append({"label": label, "argv": command,
            "exit_code": proc.returncode, "wall_seconds": time.monotonic() - start,
            "stdout_bytes": len(proc.stdout), "stdout_sha256": sha(proc.stdout),
            "stderr_bytes": len(proc.stderr), "stderr_sha256": sha(proc.stderr)})
        return proc

    try:
        pids = []
        for case, (path, _) in zip(export["cases"], artifacts):
            result = run(case["name"], argv(case, path))
            assert result.returncode == 0 and not result.stderr
            decoded = json.loads(result.stdout)
            assert decoded["new_native_upper_calls"] == 10
            assert decoded["new_cyclic_outputs"] == 5
            assert decoded["loaded_weight_bits"] == case["weights_bits"]
            pids.append(decoded["process_id"])
        assert len(set(pids)) == 3 and os.getpid() not in pids
        case = export["cases"][0]
        path, original = artifacts[0]
        changed = bytearray(original)
        changed[207] ^= 1
        changed_path = out / "changed_weight.bin"
        changed_path.write_bytes(changed)
        truncated_path = out / "truncated.bin"
        truncated_path.write_bytes(original[:-1])
        swapped = argv(case, path)
        swapped[5], swapped[6] = swapped[6], swapped[5]
        controls = [("changed_weight", argv(case, changed_path), b"Identity"),
                    ("truncated", argv(case, truncated_path), b"ModelSize"),
                    ("swapped_owner_pins", swapped, b"Identity")]
        for label, command, reason in controls:
            result = run(label, command)
            assert result.returncode == 2 and not result.stdout
            assert reason in result.stderr
        verify_members()
        assert sha(executable.read_bytes()) == args.expected_executable
        assert all(path.read_bytes() == data for path, data in artifacts)
        receipt["cold_process_ids"] = pids
        receipt["negative_controls_passed"] = True
        receipt["new_native_upper_calls"] = 30
        receipt["new_cyclic_outputs"] = 15
        receipt["new_inverse_solves"] = 0
        receipt["source_and_artifacts_unchanged_after_run"] = True
        receipt["completed"] = True
    except BaseException as error:
        receipt["failure"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        receipt["finished_unix_ns"] = time.time_ns()
        (out / "HOST_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
