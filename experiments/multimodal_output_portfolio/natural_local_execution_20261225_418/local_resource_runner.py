"""Explicit local CPU runner for unchanged, published natural-memory CLI entrypoints.

This runner never emits Colab attestation schemas or calls the Colab admission API.
It is a separately identified local execution of public scientific CLI entrypoints.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import subprocess
import sys
import time

SCHEMA = "hepta.natural.local-cpu600.invocation.v1"
PROFILE = "local-natural-phase-cpu600-as16g-v1"
CORE_MANIFEST = "23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526"
ENVIRONMENT_LOCK = "f76f64b67242e0ccc61ef2cca5bccfe5f7f2213ec38409429ee974a1b2440356"
ROLES = {"qualification": "verify_memory.py", "plan": "plan_memory_time.py",
         "prepare": "run_memory_phase.py", "train": "run_memory_phase.py",
         "eval": "run_memory_phase.py", "resource_probe": None}
LIMITS = {"CPU": (550, 560), "AS": (16 << 30, 16 << 30),
          "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate configuration field")
            result[key] = value
        return result
    raw = Path(path).read_bytes()
    return json.loads(raw, object_pairs_hook=unique), raw


def regular(path):
    p = Path(path)
    if not p.is_absolute() or p.is_symlink() or not p.is_file():
        raise ValueError("An absolute regular non-symlink input is required")
    return p


def relative(path):
    p = Path(path)
    if p.is_absolute() or ".." in p.parts or str(p) != path:
        raise ValueError("Canonical relative source member required")
    return p


def create_json(path, data):
    raw = (json.dumps(data, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    with open(path, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return digest(raw)


def check_sources(config):
    root = Path(config["core_root"])
    raw = regular(root/"SOURCE_MANIFEST.json").read_bytes()
    if digest(raw)["sha256"] != CORE_MANIFEST:
        raise ValueError("Published scientific core manifest differs")
    manifest = json.loads(raw)
    checked = {}
    for name, expected in manifest["files"].items():
        p = regular(root/relative(name))
        actual = digest(p.read_bytes())
        if actual != expected:
            raise ValueError("Published scientific source differs: "+name)
        checked["core/"+name] = actual
    pins = json.loads((root/"UPSTREAM_PINS.json").read_bytes())
    for name, expected in pins["files"].items():
        p = regular(Path(config["upstream_root"])/relative(name))
        actual = digest(p.read_bytes())
        if actual != expected:
            raise ValueError("Frozen upstream source differs: "+name)
        checked["upstream/"+name] = actual
    actual = digest(regular(config["environment_lock"]).read_bytes())
    if actual["sha256"] != ENVIRONMENT_LOCK:
        raise ValueError("The exact original environment lock is required")
    checked["ENVIRONMENT_LOCK.json"] = actual
    return checked


def check_inputs(config):
    if config["role"] in ("qualification", "resource_probe") and config["inputs"]:
        raise ValueError("Public qualification cannot inspect private input files")
    result = {}
    for item in config["inputs"]:
        if set(item) != {"path", "bytes", "sha256"}:
            raise ValueError("Exact declared input identities required")
        p = regular(item["path"])
        actual = digest(p.read_bytes())
        if actual != {k: item[k] for k in ("bytes", "sha256")}:
            raise ValueError("Declared input changed: "+p.name)
        result[str(p)] = actual
    return result


def configuration(path):
    config, raw = read_json(path)
    required = {"schema", "profile", "request_id", "role", "job_root", "python",
                "core_root", "upstream_root", "environment_lock", "argv", "inputs"}
    if set(config) != required or config["schema"] != SCHEMA or config["profile"] != PROFILE:
        raise ValueError("The separate local invocation schema is required")
    if config["role"] not in ROLES or not all(isinstance(x, str) for x in config["argv"]):
        raise ValueError("Declared fixed public CLI role required")
    job = Path(config["job_root"])
    if not job.is_absolute() or job.is_symlink():
        raise ValueError("A new absolute local job root is required")
    if config["role"] in ("prepare", "train", "eval"):
        pairs = list(zip(config["argv"][::2], config["argv"][1::2]))
        if len(config["argv"]) % 2 or len(dict(pairs)) != len(pairs):
            raise ValueError("Unique explicit scientific CLI arguments required")
        args = dict(pairs)
        if args.get("--phase") != config["role"]:
            raise ValueError("Scientific phase and local execution role differ")
        if Path(args.get("--output", "")).parent != job:
            raise ValueError("Science output must be in this new local job")
    if config["role"] in ("qualification", "prepare", "train", "eval"):
        pairs = list(zip(config["argv"][::2], config["argv"][1::2]))
        if len(config["argv"]) % 2 or len(dict(pairs)) != len(pairs):
            raise ValueError("Unique explicit scientific CLI arguments required")
        args = dict(pairs)
        expected = {"--upstream-root": config["upstream_root"],
                    "--environment-lock": config["environment_lock"],
                    "--environment-lock-sha256": ENVIRONMENT_LOCK,
                    "--source-manifest-sha256": CORE_MANIFEST,
                    "--freeze-commit": "a20f39b0358bfd516f9cd217b08cdde7f583448b"}
        if any(args.get(key) != value for key, value in expected.items()):
            raise ValueError("The CLI source/environment bindings differ from the local declaration")
        if Path(args.get("--output", "")).parent != job:
            raise ValueError("Science output must be in this new local job")
    return config, raw


def observed_resources():
    return {"rlimits": {n: list(resource.getrlimit(getattr(resource, "RLIMIT_"+n))) for n in LIMITS},
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "pid": os.getpid(), "python": sys.version.split()[0]}


def child(config, raw):
    for name, limit in LIMITS.items():
        resource.setrlimit(getattr(resource, "RLIMIT_"+name), limit)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15-current_nice)
    observed = observed_resources()
    if (observed["rlimits"] != {k: list(v) for k, v in LIMITS.items()}
            or len(observed["affinity"]) != 1 or observed["nice"] < 15):
        raise ValueError("The actual local child limits differ")
    create_json(Path(config["job_root"])/"LOCAL_CHILD_RESOURCES.json", {
        "schema": "hepta.actual-local-child-resources.v1", "profile": PROFILE,
        "invocation": digest(raw), "observed": observed,
        "colab_identity_claimed": False, "cgroup_limit_claimed_by_this_runner": False})
    if config["role"] == "resource_probe":
        print(json.dumps({"resource_probe_passed": True, "profile": PROFILE}), flush=True)
        return
    entry = Path(config["core_root"])/ROLES[config["role"]]
    sys.path.insert(0, str(entry.parent))
    sys.argv = [str(entry)]+config["argv"]
    runpy.run_path(str(entry), run_name="__main__")


def parent(config, raw, config_path):
    sources = check_sources(config)
    inputs = check_inputs(config)
    root = Path(config["job_root"])
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    create_json(root/"LOCAL_INVOCATION.json", {"invocation": config, "identity": digest(raw)})
    runner_identity = digest(Path(__file__).read_bytes())
    create_json(root/"LOCAL_BEFORE.json", {"sources": sources, "inputs": inputs,
        "runner": runner_identity, "private_input_contents_printed": False})
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    started = time.perf_counter()
    timed_out = False
    with open(root/"stdout.txt", "xb") as stdout, open(root/"stderr.txt", "xb") as stderr:
        process = subprocess.Popen([config["python"], str(Path(__file__).resolve()),
            "--child", "--config", str(Path(config_path).resolve())], cwd=root, env=env,
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            exit_code = process.wait(timeout=600)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            exit_code = process.returncode
    after_error = None
    try:
        if Path(config_path).read_bytes() != raw or digest(Path(__file__).read_bytes()) != runner_identity:
            raise ValueError("Runner or invocation bytes changed during execution")
        if check_sources(config) != sources or check_inputs(config) != inputs:
            raise ValueError("Source or input identities changed during execution")
    except Exception as error:
        after_error = {"type": type(error).__name__, "message": str(error)}
    result = {"schema": "hepta.local-natural-execution.v1", "profile": PROFILE,
        "request_id": config["request_id"], "role": config["role"], "exit_code": exit_code,
        "wall_seconds": time.perf_counter()-started, "wall_timeout": timed_out,
        "source_input_after_error": after_error, "automatic_retry": False,
        "colab_identity_claimed": False, "success": exit_code == 0 and not timed_out and after_error is None,
        "stdout": digest((root/"stdout.txt").read_bytes()),
        "stderr": digest((root/"stderr.txt").read_bytes())}
    create_json(root/"LOCAL_EXECUTION.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    if not result["success"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    config, raw = configuration(args.config)
    if args.child:
        child(config, raw)
    else:
        parent(config, raw, args.config)
