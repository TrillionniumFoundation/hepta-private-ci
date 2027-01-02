"""Run one bounded build/native qualification, preserving failures and bytes."""
import argparse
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
    temp = path.with_suffix(path.suffix + ".pending")
    with temp.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler-root", type=Path, required=True)
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--parent-native-ledger", type=Path, required=True)
    parser.add_argument("--execution-site", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic_ns()
    files = sorted(list((root / "kernel").rglob("*.hepta")) + list((root / "runner").glob("*.py"))
                   + list((root / "reference").glob("*.json")))
    pins = [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for p in files]
    record = {"schema": "hepta.research.temporal-secant-q61.execution.v1",
              "execution_id": args.execution_id, "execution_site": args.execution_site,
              "status": "running", "stages": [], "wire_version": 5,
              "input_sources": pins, "process_id": os.getpid(),
              "python_executable": sys.executable, "platform": platform.platform(),
              "new_independent_task_samples": 0, "model_calls": 0, "production_owner_adoptions": 0,
              "colab_or_kaggle_request": False, "replay_of_prior_unknown_job": False,
              "planned_main_native_calls": 5490, "planned_original_observer_native_calls": 10}
    receipt = output / "EXECUTION_R1.json"
    save(receipt, record)
    try:
        runner = root / "runner"
        common = [sys.executable, "-I", "-S", "-B"]
        stages = [
            ("build", common + [str(runner / "build_native.py"), "--hepta-root", str(args.compiler_root.resolve()),
                "--source-export", str(root / "reference/COMPILER_SOURCE_EXPORT.json"),
                "--toolchain", str(root / "reference/toolchain.json"),
                "--kernel", str(root / "kernel/temporal_secant_q61.hepta"),
                "--output", str(output / "build"), "--execution-id", args.execution_id,
                "--execution-site", args.execution_site], 180),
            ("native", common + [str(runner / "verify_native.py"), "--build", str(output / "build"),
                "--output", str(output / "native"), "--execution-id", args.execution_id, "--parent-native-ledger", str(args.parent_native_ledger.resolve())], 60),
            ("original_observer", common + [str(runner / "verify_official.py"),
                "--hepta-root", str(args.compiler_root.resolve()), "--build", str(output / "build"),
                "--output", str(output / "original_observer")], 60),
        ]
        for name, command, timeout in stages:
            stage = {"name": name, "command": command, "timeout_seconds": timeout, "status": "running"}
            record["stages"].append(stage)
            save(receipt, record)
            before = time.monotonic_ns()
            stdout, stderr = output / (name + ".stdout"), output / (name + ".stderr")
            with stdout.open("xb") as out, stderr.open("xb") as err:
                result = subprocess.run(command, cwd=str(root), stdout=out, stderr=err, timeout=timeout, check=False)
                out.flush(); err.flush(); os.fsync(out.fileno()); os.fsync(err.fileno())
            stage.update(status="passed" if result.returncode == 0 else "failed",
                         exit_code=result.returncode, elapsed_ns=time.monotonic_ns() - before,
                         stdout_sha256=sha(stdout.read_bytes()), stderr_sha256=sha(stderr.read_bytes()))
            save(receipt, record)
            print(json.dumps({"stage": name, "status": stage["status"], "elapsed_ns": stage["elapsed_ns"]}), flush=True)
            if result.returncode:
                raise RuntimeError("Qualification stage failed: " + name)
        for pin in pins:
            p = root / pin["path"]
            if p.stat().st_size != pin["bytes"] or sha(p.read_bytes()) != pin["sha256"]:
                raise RuntimeError("Input source changed: " + pin["path"])
        native = json.loads((output / "native/RESULT_NATIVE.json").read_text())
        observer = json.loads((output / "original_observer/ORIGINAL_OBSERVER_RESULT.json").read_text())
        if native["physical_scalar_calls"] != 5490 or observer["physical_native_calls"] != 10:
            raise RuntimeError("Physical call count differs from frozen protocol")
        record.update(status="passed", input_sources_verified_before_and_after=True,
                      main_native_calls=native["physical_scalar_calls"],
                      original_observer_native_calls=observer["physical_native_calls"])
    except Exception as error:
        record.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
    finally:
        record["elapsed_ns"] = time.monotonic_ns() - started
        save(receipt, record)
    print(json.dumps({"execution_id": args.execution_id, "status": record["status"],
                      "elapsed_ns": record["elapsed_ns"], "exception": record.get("exception")}), flush=True)
    raise SystemExit(0 if record["status"] == "passed" else 1)

if __name__ == "__main__":
    main()
