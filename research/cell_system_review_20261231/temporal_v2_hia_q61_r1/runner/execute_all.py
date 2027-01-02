"""Execute one explicit native validation identity and retain every stage on disk."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    with pending.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(path)


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "execution"
    output.mkdir(exist_ok=False)
    started = time.monotonic_ns()
    record = {"schema": "hepta.research.temporal-q61.execution.r1",
              "execution_id": "cell-rsi-d053-hia-temporal-r1-rog-001",
              "execution_site": "configured h operator host rog",
              "status": "running", "remote_execution": True,
              "replacement_for_lost_execution": False,
              "new_execution_after_r0_evidence_loss": True,
              "platform": {"system": platform.system(), "machine": platform.machine(),
                           "python_version": platform.python_version()},
              "stages": [], "cloud_request_replay": False,
              "new_independent_task_samples": 0, "production_owner_adoptions": 0}
    record_path = output / "EXECUTION_R1.json"
    save(record_path, record)
    try:
        manifest_bytes = (root / "INPUT_MANIFEST.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        for entry in manifest["files"]:
            data = (root / entry["path"]).read_bytes()
            if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
                raise ValueError("Input changed before execution: " + entry["path"])
        record["input_manifest_sha256"] = sha(manifest_bytes)
        runner = root / "runner"
        common = [sys.executable, "-I", "-S", "-B"]
        stages = [
            ("build", common + [str(runner / "build_native.py"),
             "--hepta-root", str(root / "compiler_source"),
             "--source-export", str(root / "COMPILER_SOURCE_EXPORT.json"),
             "--toolchain", str(root / "reference/toolchain.json"),
             "--kernel", str(root / "kernel/temporal_q61_scalar.hepta"),
             "--output", str(output / "build"),
             "--execution-id", record["execution_id"],
             "--execution-site", record["execution_site"], "--remote-execution"], 180),
            ("native", common + [str(runner / "verify_native.py"),
             "--build", str(output / "build"),
             "--retained-r2", str(root / "reference/RESULT_R2.json"),
             "--output", str(output / "native")], 30),
            ("original_observer", common + [str(runner / "verify_official.py"),
             "--hepta-root", str(root / "compiler_source"),
             "--build", str(output / "build"),
             "--output", str(output / "original_observer")], 60),
        ]
        for name, command, timeout in stages:
            stage = {"name": name, "command": command, "timeout_seconds": timeout,
                     "status": "running"}
            record["stages"].append(stage)
            save(record_path, record)
            before = time.monotonic_ns()
            stdout, stderr = output / (name + ".stdout"), output / (name + ".stderr")
            with stdout.open("xb") as out, stderr.open("xb") as err:
                result = subprocess.run(command, cwd=root, stdout=out, stderr=err,
                                        timeout=timeout, check=False)
                out.flush()
                err.flush()
                os.fsync(out.fileno())
                os.fsync(err.fileno())
            stage.update(exit_code=result.returncode, elapsed_ns=time.monotonic_ns() - before,
                         stdout_sha256=sha(stdout.read_bytes()), stderr_sha256=sha(stderr.read_bytes()),
                         status="passed" if result.returncode == 0 else "failed")
            save(record_path, record)
            print(json.dumps({"execution_id": record["execution_id"], "stage": name,
                              "status": stage["status"], "elapsed_ns": stage["elapsed_ns"]}), flush=True)
            if result.returncode != 0:
                raise RuntimeError("Native validation stage failed: " + name)
        for entry in manifest["files"]:
            data = (root / entry["path"]).read_bytes()
            if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
                raise ValueError("Input changed after execution: " + entry["path"])
        record.update(status="passed", input_manifest_verified_before_and_after=True)
    except Exception as error:
        record.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
    finally:
        record["elapsed_ns"] = time.monotonic_ns() - started
        save(record_path, record)
        files = []
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.name != "DELIVERY_MANIFEST.json":
                data = path.read_bytes()
                files.append({"path": path.relative_to(root).as_posix(), "bytes": len(data), "sha256": sha(data)})
        save(root / "DELIVERY_MANIFEST.json", {"schema": "hepta.research.temporal-q61.delivery.r1",
             "execution_id": record["execution_id"], "files": files,
             "execution_status": record["status"], "total_bytes": sum(f["bytes"] for f in files)})
    print(json.dumps({"execution_id": record["execution_id"], "status": record["status"],
                      "elapsed_ns": record["elapsed_ns"], "exception": record.get("exception")}), flush=True)
    raise SystemExit(0 if record["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
