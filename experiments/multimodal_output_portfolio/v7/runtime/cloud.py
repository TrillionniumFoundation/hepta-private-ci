"""Configured Linux controller only. python3 cloud.py {colab,kaggle} {start,resume} [cpu|T4] < job.py
The job must write result.json in its working directory. Resume never executes a job.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def require(condition, error):
    if not condition:
        raise SystemExit(error)


def emit(**fields):
    print(json.dumps(fields, separators=(",", ":")), flush=True)


def run(provider, mode, accelerator="cpu"):
    require(provider in ("colab", "kaggle") and mode in ("start", "resume")
            and accelerator in ("cpu", "T4"), "invalid provider, mode or accelerator")
    os.umask(0o077)
    cli = Path.home() / ".local/bin/hepta-compute"
    src = sys.stdin.buffer.read(262145)
    require(0 < len(src) <= 262144, "source size invalid")
    compile(src, "job.py", "exec")
    digest = hashlib.sha256(src).hexdigest()
    rid = f"ndu-omni-{provider}-{accelerator}-{digest[:24]}"
    emit(request_id=rid, source_sha256=digest, provider=provider, accelerator=accelerator)

    def step(action, *args):
        p = subprocess.run([str(cli), action, "--request-id", rid, *args],
                           capture_output=True, timeout=700)
        result = json.loads(p.stdout)
        if p.returncode or not result.get("ok"):
            emit(step=action, error=result.get("error", {}).get("code"), exit=p.returncode)
            raise SystemExit(2)
        job = result["result"]
        intent = job["intent"]
        require(job["request_id"] == rid and job["provider"] == provider
                and intent["source_sha256"] == digest and intent["accelerator"] == accelerator
                and intent["artifacts"] == ["result.json"], "unexpected request binding")
        emit(step=action, state=job["state"], updated_at=job["updated_at"],
             router_version=job.get("router_version"))
        return job

    if mode == "start":
        with tempfile.TemporaryDirectory(prefix="ndu-omni-") as tmp:
            path = Path(tmp) / "job.py"
            path.write_bytes(src)
            job = step("plan", "--provider", provider, "--source", str(path),
                       "--accelerator", accelerator, "--timeout", "300",
                       "--artifact", "result.json", "--json")
            if job["state"] == "PLANNED":
                job = step("execute")
    else:
        job = step("inspect")
    for _ in range(36):
        if job["state"] in ("REMOTE_TERMINAL", "RELEASE_PENDING"):
            job = step("collect")
        if job["state"] not in ("RUNNING", "PREPARING", "EFFECT_PENDING", "RELEASE_PENDING"):
            break
        time.sleep(12)
        job = step("inspect")
    require(job["state"] == "COLLECTED", "review current request before resuming")
    success = job["outcome"]["compute_succeeded"]
    emit(compute_succeeded=success, release=(job.get("effects", {}).get("release") or {}).get("status"))
    require(success is True, "remote computation failed")
    directory = Path(job["outputs"]["directory"])
    path = directory / "artifacts/result.json"
    entry, = (e for e in job["outputs"]["files"] if e["name"] == "result.json")
    require(path.is_absolute() and str(path) == entry["path"] and not path.is_symlink()
            and path.resolve().is_relative_to((Path.home()/".local/state/hepta-compute/jobs").resolve()),
            "unexpected result path")
    payload = path.read_bytes()
    require(len(payload) == entry["bytes"] and hashlib.sha256(payload).hexdigest() == entry["sha256"],
            "artifact verification failed")
    json.loads(payload)
    emit(result_sha256=entry["sha256"], result_bytes=len(payload))
    print("ARTIFACT " + payload.decode("utf-8"), flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
