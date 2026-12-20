"""Bound a single published CPU qualification and retain raw/public artifacts."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--publication-commit", required=True)
    parser.add_argument("--public-output", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    args = parser.parse_args()
    args.public_output.mkdir(parents=True, exist_ok=False)
    args.private_output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    assert all(identity(ROOT / name) == expected for name, expected in freeze["repository_files"].items())
    limits = protocol["execution"]
    assert limits["wall_timeout_seconds"] == 180 and limits["address_space_limit_bytes"] == 4294967296
    record = {"schema": "hepta.ndu.real-qwen3-cpu-invocation.v1", "status": "prepared",
              "publication_commit": args.publication_commit, "attempt_number": 1,
              "source_freeze": identity(HERE / "SOURCE_FREEZE.json"),
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "wall_timeout_seconds": 180, "address_space_limit_bytes": 4294967296,
              "existing_isolated_environment_reused": True, "new_package_installation": False,
              "original_cloud_request_touched": False, "model_weights_downloaded": False}
    receipt = args.public_output / "INVOCATION.json"
    write(receipt, record)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1")
    env.pop("PYTHONPATH", None); env.pop("PYTHONHOME", None)
    argv = [str(args.python), "-B", str(HERE / "check_interface.py"),
            "--publication-commit", args.publication_commit, "--output", str(args.private_output / "RESULT.json")]

    def bounded():
        resource.setrlimit(resource.RLIMIT_AS, (4294967296, 4294967296))

    started = time.perf_counter()
    record["status"] = "started"; write(receipt, record)
    try:
        with (args.private_output / "stdout.log").open("wb") as stdout, (args.private_output / "stderr.log").open("wb") as stderr:
            done = subprocess.run(argv, stdout=stdout, stderr=stderr, env=env, timeout=180,
                                  preexec_fn=bounded, check=False)
        record.update(exit_code=done.returncode, status="completed" if done.returncode == 0 else "failed")
    except subprocess.TimeoutExpired:
        record["status"] = "timeout"
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.perf_counter() - started,
                      maximum_child_RSS_bytes=usage.ru_maxrss * 1024,
                      child_user_CPU_seconds=usage.ru_utime, child_system_CPU_seconds=usage.ru_stime,
                      finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      actual_currency_cost=None)
        originals, changed = {}, []
        for path in sorted(args.private_output.iterdir()):
            originals[path.name] = identity(path)
            raw = path.read_bytes()
            public = raw
            for old, new in ((str(ROOT), "<repository>"), (str(args.private_output), "<private-result-dir>"),
                             (str(args.python.parent.parent), "<isolated-environment>")):
                public = public.replace(old.encode(), new.encode())
            if public != raw:
                changed.append(path.name)
            (args.public_output / path.name).write_bytes(public)
            if path.name == "RESULT.json":
                record["qualification_passed"] = json.loads(raw)["passed"]
        record["raw_artifact_identities"] = originals
        record["path_redacted_artifacts"] = changed
        record["source_bytes_unchanged"] = all(identity(ROOT / name) == expected for name, expected in freeze["repository_files"].items())
        write(receipt, record)
        print(json.dumps({key: record.get(key) for key in ("status", "exit_code", "qualification_passed", "wall_seconds", "maximum_child_RSS_bytes")}, sort_keys=True))
    return 0 if record.get("qualification_passed") is True and record.get("source_bytes_unchanged") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
