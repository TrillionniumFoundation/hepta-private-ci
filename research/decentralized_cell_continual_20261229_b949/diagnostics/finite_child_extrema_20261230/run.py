"""Bounded frozen source assembly, two candidate processes, then independent reference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("--repository", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--source-commit", required=True)
args = parser.parse_args()
HERE = Path(__file__).resolve().parent
PREFIX = "research/decentralized_cell_continual_20261229_b949/diagnostics/finite_child_extrema_20261230/"
args.output.mkdir(parents=True, exist_ok=False)


def save(name, value):
    data = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with (args.output / name).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 121))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))


manifest_raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
manifest = json.loads(manifest_raw)
save("ENTERED.json", {"source_commit": args.source_commit,
    "source_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
    "input_sha256": manifest["input_sha256"], "python": sys.version, "platform": platform.platform(),
    "stage": "pre_execution_source_check", "subprocess_timeout_seconds": 120,
    "process_address_space_limit_bytes": 1 << 30, "process_cpu_soft_limit_seconds": 120,
    "process_cpu_hard_limit_seconds": 121, "total_output_cap_bytes": 16 << 20,
    "native_runs": 0, "model_forwards": 0, "training_runs": 0})
for path, identity in manifest["qualification_files"].items():
    data = (HERE / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != identity["sha256"]:
        raise RuntimeError("qualification source differs: " + path)

execution = []
env = dict(os.environ)
env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
with tempfile.TemporaryDirectory(prefix="hepta-finite-extrema-runtime-") as temporary:
    runtime = Path(temporary)
    for mode, files in manifest["runtimes"].items():
        for relative, identity in files.items():
            name = identity["repository_path"]
            source = HERE / name[len(PREFIX):] if name.startswith(PREFIX) else args.repository / name
            data = source.read_bytes()
            blob = hashlib.sha1(("blob " + str(len(data)) + "\0").encode() + data).hexdigest()
            if hashlib.sha256(data).hexdigest() != identity["sha256"] or blob != identity["git_blob"]:
                raise RuntimeError("runtime source differs: " + name)
            target = runtime / mode / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    steps = [(mode, [str(HERE / "capture.py"), "--runtime", str(runtime / mode), "--mode", mode,
                    "--output", str(args.output / mode), "--source-commit", args.source_commit])
             for mode in ("continuum", "finite")]
    steps.append(("reference", [str(HERE / "reference.py"), "--run", str(args.output)]))
    for name, parameters in steps:
        started = time.monotonic()
        process = subprocess.Popen([sys.executable, "-B", *parameters], stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env, start_new_session=True, preexec_fn=limits)
        timed_out = False
        try:
            stdout, stderr = process.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            stdout, stderr = process.communicate()
        for kind, raw in (("stdout", stdout), ("stderr", stderr)):
            with (args.output / (name + "." + kind + ".log")).open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        record = {"name": name, "exit_code": process.returncode, "timed_out": timed_out,
                  "elapsed_seconds": time.monotonic() - started,
                  "stdout_bytes": len(stdout), "stderr_bytes": len(stderr),
                  "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
                  "stderr_sha256": hashlib.sha256(stderr).hexdigest()}
        execution.append(record)
        save(f"{len(execution):02d}_{name}_PROCESS.json", record)
        print(json.dumps(record, sort_keys=True), flush=True)
        if process.returncode != 0 or timed_out:
            break
        total = sum(p.stat().st_size for p in args.output.rglob("*") if p.is_file())
        if total > 16 << 20:
            raise RuntimeError("total output byte cap reached")
complete = len(execution) == 3 and all(x["exit_code"] == 0 and not x["timed_out"] for x in execution)
save("EXECUTION.json", {"source_commit": args.source_commit, "processes": execution,
                       "complete": complete, "native_runs": 0, "model_forwards": 0, "training_runs": 0})
raise SystemExit(0 if complete else 1)
