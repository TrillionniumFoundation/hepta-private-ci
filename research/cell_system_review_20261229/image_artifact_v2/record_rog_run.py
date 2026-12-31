"""Stage exact source bytes and record one bounded ROG storage test; no installation."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    request = json.load(sys.stdin)
    run = Path(request["run_root"])
    run.mkdir(parents=True, exist_ok=False)
    repo, public = run/"repo", run/"public"
    public.mkdir()
    before = {}
    for name, item in request["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("relative source path required")
        raw = item["text"].encode("utf-8")
        if digest(raw) != item["sha256"]:
            raise ValueError("source transfer mismatch: "+name)
        path = repo/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        before[name] = dict(bytes=len(raw), sha256=digest(raw))
    affinity = sorted(os.sched_getaffinity(0))[:2]
    os.sched_setaffinity(0, affinity)
    source_dir = "research/cell_system_review_20261229/image_artifact_v2"
    aggregate = repo/"research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1/results/AGGREGATE.json"
    command = [sys.executable, "-B", str(repo/source_dir/"image_artifacts_v2_tests.py"),
        "--archive", request["archive"], "--archive-sha256", request["archive_sha256"],
        "--aggregate", str(aggregate), "--aggregate-sha256", request["aggregate_sha256"],
        "--source-freeze-sha256", request["source_freeze_sha256"],
        "--private-workdir", str(run/"private")]
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clock = time.perf_counter()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="2",
               MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2")
    timed_out = False
    try:
        completed = subprocess.run(command, cwd=repo, env=env, capture_output=True, timeout=120)
        code, stdout, stderr = completed.returncode, completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        code, stdout, stderr = 124, exc.stdout or b"", exc.stderr or b""
    elapsed = time.perf_counter()-clock
    (public/"stdout.log").write_bytes(stdout)
    (public/"stderr.log").write_bytes(stderr)
    try:
        results = json.loads(stdout)
        (public/"UNIT_RESULTS.json").write_text(json.dumps(results, indent=2, sort_keys=True)+"\n")
    except (ValueError, UnicodeDecodeError):
        results = None
    after = {name: dict(bytes=(repo/name).stat().st_size, sha256=digest((repo/name).read_bytes()))
             for name in before}
    for name in ("pack.stdout.log", "pack.stderr.log"):
        path = run/"private"/name
        if path.exists():
            (public/name).write_bytes(path.read_bytes())
    compaction = run/"private/actual_compaction/COMPACTION_RECEIPT.json"
    if compaction.exists():
        (public/"COMPACTION_RECEIPT.json").write_bytes(compaction.read_bytes())
    receipt = dict(schema="hepta.image-artifact-v2.rog-execution.v1",
        started_utc=started, elapsed_seconds=elapsed, executable=sys.executable, argv=command,
        exit_code=code, timed_out=timed_out, python=platform.python_version(),
        torch=results.get("torch") if results else None, numpy=results.get("numpy") if results else None,
        cpu_affinity=affinity, threads=2, timeout_seconds=120,
        source_freeze_sha256=request["source_freeze_sha256"],
        sources_before=before, sources_unchanged_after=before==after,
        private_archive_sha256_before=request["archive_sha256"],
        private_archive_sha256_after=digest(Path(request["archive"]).read_bytes()),
        original_aggregate_sha256=request["aggregate_sha256"],
        stdout_sha256=digest(stdout), stderr_sha256=digest(stderr),
        scientific_training_steps=0, model_forward_calls=0, qualification_reruns=0,
        original_scientific_records_rewritten=False, environment_installed_or_modified=False)
    (public/"EXECUTION.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    print(json.dumps(dict(run_root=str(run), public=str(public), exit_code=code,
                         timed_out=timed_out, sources_unchanged=before==after)))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
