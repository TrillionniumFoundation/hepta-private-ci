"""External 120-second supervisor. Requires an explicitly supplied published freeze."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(expected):
    path = BASE/"SOURCE_MANIFEST.json"
    if not re.fullmatch("[0-9a-f]{64}", expected) or digest(path) != expected:
        raise ValueError("external frozen source-manifest SHA differs")
    manifest = json.loads(path.read_text())
    for section in ("sources", "inputs"):
        for role, record in manifest[section].items():
            source = (BASE/record["path"]).resolve()
            if digest(source) != record["sha256"] or source.stat().st_size != record["bytes"]:
                raise ValueError("frozen "+section+" identity differs: "+role)
    return manifest, json.loads((BASE/"PROTOCOL.json").read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.frozen_commit):
        raise ValueError("published 40-character frozen commit required")
    manifest, protocol = validate(args.expected_source_manifest_sha256)
    output = args.output.resolve()
    if args.worker:
        from fit import fit_once
        fit_once(BASE, output, manifest, protocol, args.frozen_commit)
        return 0
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    run_protocol = dict(source_manifest=manifest, protocol=protocol, frozen_commit=args.frozen_commit,
        source_manifest_sha256=args.expected_source_manifest_sha256, actual_model_calls=0,
        next64_tokenization_or_evaluation_used=False)
    (output/"RUN_PROTOCOL.json").write_text(json.dumps(run_protocol, indent=2)+"\n")
    command = [sys.executable, "-B", str(BASE/"run.py"), "--worker", "--frozen-commit", args.frozen_commit,
        "--expected-source-manifest-sha256", args.expected_source_manifest_sha256, "--output", str(output)]
    environment = os.environ.copy()
    environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")
    timed_out, returncode = False, None
    with (output/"STDOUT.txt").open("x") as stdout, (output/"STDERR.txt").open("x") as stderr:
        try:
            child = subprocess.run(command, stdout=stdout, stderr=stderr, env=environment,
                timeout=protocol["external_worker_wall_seconds"], check=False)
            returncode = child.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    elapsed = time.monotonic()-started
    worker_path = output/"WORKER_RESULTS.json"
    worker, parse_error = {}, None
    if worker_path.exists():
        try:
            parsed = json.loads(worker_path.read_text())
            if not isinstance(parsed, dict):
                raise ValueError("worker result must be a JSON object")
            worker = parsed
        except (OSError, UnicodeError, ValueError) as exc:
            # Preserve an interrupted write verbatim and still emit a failed final receipt.
            parse_error = type(exc).__name__+": "+str(exc)
    unchanged = True
    try:
        validate(args.expected_source_manifest_sha256)
    except Exception:
        unchanged = False
    complete = bool(not timed_out and returncode == 0 and elapsed <= protocol["external_worker_wall_seconds"]
                    and parse_error is None and worker.get("completed") is True and unchanged)
    result = dict(worker)
    result.update(schema="hepta.pft.direct-nll-diagnostic.results.v1", completed=complete,
        frozen_commit=args.frozen_commit, source_manifest_sha256=args.expected_source_manifest_sha256,
        external_execution=dict(completed=complete, timed_out=timed_out, returncode=returncode,
            wall_seconds=elapsed, maximum_seconds=protocol["external_worker_wall_seconds"],
            source_and_inputs_unchanged=unchanged, worker_result_parse_error=parse_error),
        worker_results_preserved=worker_path.exists())
    admission = worker.get("actual_admission", dict(update_array=None,
        parent_statistics_sha256=manifest["inputs"]["parent_statistics"]["sha256"],
        next64_tokenization_or_evaluation_used=False))
    admission["all_cached_joint_gates_passed"] = bool(complete and worker.get("cache_joint_gate_before_external_completion") is True)
    result["actual_admission"] = admission
    if not complete:
        result["candidate_status"] = "incomplete_or_failed_external_execution"
    with (output/"RESULTS.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps(dict(completed=complete, actual_admission=admission,
        candidate_status=result.get("candidate_status"), external_wall_seconds=elapsed), indent=2))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
