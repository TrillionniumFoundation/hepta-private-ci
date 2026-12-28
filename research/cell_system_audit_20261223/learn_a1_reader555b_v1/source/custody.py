"""Create-only evidence, source admission and explicit A1 execution GO checks."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def write_bytes(path, data):
    with Path(path).open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

def write_json(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    write_bytes(path, raw)

def admit_source(source, manifest):
    source, manifest = Path(source).resolve(), Path(manifest).resolve()
    value = json.loads(manifest.read_bytes())
    require(value["schema"] == "hepta.learn.a1.source-manifest.v1", "source manifest schema")
    files = value["files"]
    require(0 < len(files) <= 64, "source inventory count")
    expected = {}
    for item in files:
        name = item["path"]
        require(isinstance(name, str) and Path(name).name == name and name not in expected,
                "flat unique source filename")
        path = source / name
        require(path.is_file() and not path.is_symlink(), "regular source " + name)
        raw = path.read_bytes()
        require(len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"],
                "source identity " + name)
        expected[name] = item["sha256"]
    require({p.name for p in source.iterdir()} == set(expected), "unexpected/missing source member")
    return expected

def admit_go(go_path, manifest, phase):
    require(sys.flags.optimize == 0, "Python optimization forbidden")
    go = json.loads(Path(go_path).read_bytes())
    require(go["schema"] == "hepta.learn.a1.execution-go.v1", "explicit root GO schema")
    require(go["source_manifest_sha256"] == sha(manifest), "GO/source identity")
    require(go["status"] == "GO" and phase in go["permitted_phases"], "phase not authorized")
    require(go["public_data_reads"] == 0 and go["training_runs"] == 0, "A1-only GO")
    return go

def run_recorded(command, cwd, evidence, label, timeout, stdin=None, env=None):
    evidence = Path(evidence)
    require(label and all(c.isalnum() or c in "_-" for c in label), "safe unique label")
    started = time.perf_counter_ns()
    write_json(evidence / (label + ".BEGIN.json"), {
        "argv": [str(v) for v in command], "cwd": str(cwd), "timeout_seconds": timeout,
        "stdin_sha256": hashlib.sha256(stdin).hexdigest() if stdin is not None else None,
        "python_optimize": sys.flags.optimize,
    })
    outcome = {"status": "FAIL", "returncode": None, "timeout": False}
    with (evidence / (label + ".stdout")).open("xb") as stdout, \
         (evidence / (label + ".stderr")).open("xb") as stderr:
        try:
            completed = subprocess.run(command, cwd=cwd, input=stdin, stdout=stdout,
                                       stderr=stderr, timeout=timeout, env=env, check=False)
            outcome["returncode"] = completed.returncode
            outcome["status"] = "RETURNED"
        except subprocess.TimeoutExpired:
            outcome["timeout"] = True
            raise
        finally:
            stdout.flush(); os.fsync(stdout.fileno())
            stderr.flush(); os.fsync(stderr.fileno())
            outcome["wall_ns"] = time.perf_counter_ns() - started
            for channel in ("stdout", "stderr"):
                path = evidence / (label + "." + channel)
                outcome[channel + "_bytes"] = path.stat().st_size
                outcome[channel + "_sha256"] = sha(path)
            write_json(evidence / (label + ".COMMAND.json"), outcome)
    require(outcome["returncode"] == 0, label + " command failed")
    return outcome
