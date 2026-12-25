"""One bounded CPU invocation of the previously published frozen qualification.

This wrapper does not change production functions, fixtures or acceptance gates.
Its public result redacts only private path prefixes; raw results stay separate.
"""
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
REPOSITORY = HERE.parents[2]
FROZEN = HERE.parent / "generative_controller/neural_adapter_v4/cpu_autograd_qualification_20261220"


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--public-output", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    args = parser.parse_args()
    args.public_output.mkdir(parents=True, exist_ok=False)
    args.private_output.mkdir(parents=True, exist_ok=False)
    freeze = json.loads((FROZEN / "SOURCE_FREEZE.json").read_text())
    sources = {name: identity(FROZEN / name) for name in freeze["files"]}
    assert sources == freeze["files"], "published qualification source changed"
    protocol = json.loads((FROZEN / "PROTOCOL.json").read_text())
    limits = protocol["execution"]
    assert limits["qualification_timeout_seconds"] == 180
    assert limits["qualification_memory_max_bytes"] == 4294967296
    probe = "import importlib.metadata as m,json,sys;print(json.dumps({'python':sys.version,'torch':m.version('torch'),'numpy':m.version('numpy')}))"
    metadata = json.loads(subprocess.check_output([str(args.python), "-B", "-c", probe], text=True))
    assert metadata["torch"] in limits["accepted_actual_torch_versions"]
    assert metadata["numpy"] == limits["numpy"]
    record = {"schema": "hepta.ndu.cpu-autograd-local-invocation.v1", "status": "prepared",
              "source_publication_commit": "5030a5af496ca1e9207ce6feb2ac2e4d1d1222e0",
              "sources": sources, "wrapper": identity(Path(__file__)), "environment_before": metadata,
              "host_plan_change": "Authorized execution in isolated local workspace instead of original planned Desktop",
              "frozen_protocol_modified": False, "acceptance_gates_modified": False,
              "attempt_number": 1, "timeout_seconds": 180, "address_space_limit_bytes": 4294967296,
              "cloud_request_touched": False, "model_weights_loaded": False,
              "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    receipt = args.public_output / "INVOCATION.json"
    write(receipt, record)
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    output = args.private_output / "RESULT.json"
    argv = [str(args.python), "-B", str(FROZEN / "check_autograd.py"),
            "--expected-torch-version", metadata["torch"], "--output", str(output)]

    def bounded():
        resource.setrlimit(resource.RLIMIT_AS, (4294967296, 4294967296))

    started = time.perf_counter()
    record["status"] = "started"
    write(receipt, record)
    try:
        with (args.private_output / "stdout.log").open("wb") as stdout, (args.private_output / "stderr.log").open("wb") as stderr:
            done = subprocess.run(argv, stdout=stdout, stderr=stderr, env=env,
                                  timeout=180, preexec_fn=bounded, check=False)
        record["exit_code"] = done.returncode
        record["status"] = "completed" if done.returncode == 0 else "failed"
    except subprocess.TimeoutExpired:
        record["status"] = "timeout"
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.perf_counter() - started,
                      maximum_child_RSS_bytes=usage.ru_maxrss * 1024,
                      child_user_CPU_seconds=usage.ru_utime, child_system_CPU_seconds=usage.ru_stime,
                      finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      actual_currency_cost=None)
        replacements = [(str(args.python.parent.parent), "<isolated-environment>"),
                        (str(args.private_output), "<private-result-dir>"), (str(REPOSITORY), "<repository>")]
        redacted_fields = []

        def scrub(value, location="$"):
            if isinstance(value, dict):
                return {k: scrub(v, location + "." + k) for k, v in value.items()}
            if isinstance(value, list):
                return [scrub(v, location + "[" + str(i) + "]") for i, v in enumerate(value)]
            if isinstance(value, str):
                original = value
                for old, new in replacements:
                    value = value.replace(old, new)
                if value != original:
                    redacted_fields.append(location)
            return value

        originals = {}
        for path in sorted(args.private_output.iterdir()):
            originals[path.name] = identity(path)
            if path.name == "RESULT.json":
                parsed = json.loads(path.read_text())
                write(args.public_output / "RESULT_SANITIZED.json", scrub(parsed))
                record["qualification_passed"] = parsed.get("passed")
            else:
                (args.public_output / path.name).write_text(scrub(path.read_text(), path.name))
        record["source_bytes_unchanged"] = all(identity(FROZEN / name) == row for name, row in sources.items())
        record["raw_artifact_identities"] = originals
        record["redacted_fields"] = redacted_fields
        record["sanitization"] = "Only private path prefix strings replaced; unchanged scientific values and acceptance gates"
        write(receipt, record)
        print(json.dumps({key: record.get(key) for key in ("status", "exit_code", "qualification_passed", "wall_seconds", "maximum_child_RSS_bytes")}, sort_keys=True))
    return 0 if record.get("qualification_passed") is True and record.get("source_bytes_unchanged") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
