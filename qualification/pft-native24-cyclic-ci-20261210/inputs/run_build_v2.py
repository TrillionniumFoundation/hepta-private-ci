#!/usr/bin/env python3
"""Run the unchanged repository test recipe with a proven domain restriction."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    root = Path(sys.argv[1]).resolve()
    freeze_path = root / "FORMATTED_SOURCE_FREEZE.json"
    freeze_hash = "99d06857c96fb4da3b024f0cc139d7b2f76174fd9988cac1ce403dcebb859a59"
    assert sha(freeze_path.read_bytes()) == freeze_hash
    freeze = json.loads(freeze_path.read_text())
    config_path = root / "nextest_three_crate.toml"
    config_hash = "6035f7c9db0d3418f3eaa34377c6dd7793d24d5b302e6b9902c94c44ab0c9372"
    assert sha(config_path.read_bytes()) == config_hash
    lock_path = root / "base_snapshot/codex-rs/Cargo.lock"
    lock_hash = "34f9e79814d6385e2fe2fc80e42e3466f581b948d5c22e9c6d4fd97f424b4d55"
    assert sha(lock_path.read_bytes()) == lock_hash
    previous_path = root / "BUILD_RECEIPT.json"
    previous_bytes = previous_path.read_bytes()
    assert sha(previous_bytes) == "8003ddd5a5c502802a104f07fafacbb6905a4c8d210e9805aa7d903bcdb37920"
    logs = root / "build_logs_v2"
    logs.mkdir(exist_ok=False)
    record = {"schema": "pft-native24-actual-crate-build-v2", "success": False,
              "source_freeze_sha256": freeze_hash, "config_sha256": config_hash,
              "resolved_lock_sha256": lock_hash,
              "prior_failed_build_receipt_sha256": sha(previous_bytes),
              "toolchain": "1.96.0", "commands": [], "started_unix": time.time()}

    def verify():
        changed = []
        for entry in freeze["members"]:
            path = (root / entry["path"]).resolve()
            assert path.is_relative_to(root)
            data = path.read_bytes()
            if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
                changed.append({"path": entry["path"], "expected_sha256": entry["sha256"],
                                "actual_sha256": sha(data), "bytes": len(data)})
        assert sha(lock_path.read_bytes()) == lock_hash
        assert previous_path.read_bytes() == previous_bytes
        return changed

    def run(label, argv, timeout=900):
        started = time.monotonic()
        process = subprocess.run(argv, cwd=root / "base_snapshot/codex-rs",
                                 capture_output=True, timeout=timeout, check=False)
        entry = {"label": label, "argv": argv, "exit_code": process.returncode,
                 "wall_seconds": time.monotonic() - started}
        for stream in ("stdout", "stderr"):
            data = getattr(process, stream)
            (logs / f"{label}.{stream}").write_bytes(data)
            entry[stream] = {"bytes": len(data), "sha256": sha(data)}
        record["commands"].append(entry)
        (root / "BUILD_PARTIAL_V2.json").write_text(json.dumps(record, indent=2) + "\n")
        if process.returncode != 0:
            raise RuntimeError(f"{label} exited {process.returncode}: " + process.stderr.decode(errors="replace")[-16000:])
        return process

    try:
        assert not verify(), "frozen source changed before execution"
        run("rustc_version", ["rustc", "-Vv"], 15)
        run("nextest_version", ["cargo", "nextest", "--version"], 15)
        run("just_test", ["just", "test", "-p", "codex-hepta-neuron", "--offline", "--locked",
                          "--config-file", str(config_path)])
        run("just_fix", ["just", "fix", "-p", "codex-hepta-neuron", "--offline", "--locked"])
        changes = verify()
        record["post_fix_source_changes"] = changes
        if changes:
            raise RuntimeError("clippy changed frozen source; independent review and a new freeze are required")
        run("cargo_build_cold", ["cargo", "build", "--offline", "--locked", "-p",
                                "codex-hepta-neuron", "--example", "native24_cyclic_cold"])
        assert not verify()
        executable = root / "target/debug/examples/native24_cyclic_cold"
        record["executable"] = {"path": str(executable), "bytes": executable.stat().st_size,
                                "sha256": sha(executable.read_bytes())}
        record["success"] = True
    except BaseException as error:
        record["failure"] = f"{type(error).__name__}: {error}"
    finally:
        record["finished_unix"] = time.time()
        record["elapsed_seconds"] = record["finished_unix"] - record["started_unix"]
        (root / "BUILD_RECEIPT_V2.json").write_text(json.dumps(record, indent=2) + "\n")
        print(json.dumps(record, indent=2))
    if not record["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
