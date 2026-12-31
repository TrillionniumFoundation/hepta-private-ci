"""Sequential bounded execution and immutable artifact retention."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
MAIN_SECONDS, CHECK_SECONDS, SCIENCE_SECONDS, EXTERNAL_SECONDS = 90., 90., 180., 240.


def execute(training_archive, fit_archive, output_directory, source_commit):
    if sys.flags.optimize or len(source_commit) != 40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("Assertions and full frozen source commit required")
    output, training, fit = Path(output_directory).resolve(), Path(training_archive).resolve(), Path(fit_archive).resolve()
    artifact = Path("NONNEGATIVE_POSTERIOR_V1.zip").resolve()
    if output.exists() or artifact.exists():
        raise ValueError("A fresh execution directory and artifact are required")
    output.mkdir(parents=True)
    started = time.perf_counter()
    receipt = dict(schema="hepta.hcsn.nonnegative-posterior-execution.v1",
        execution_id=str(uuid.uuid4()), utc=datetime.now(timezone.utc).isoformat(),
        source_commit=source_commit, provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU"),
        status="preparing", scientific_resubmissions=0,
        budgets=dict(main_seconds=MAIN_SECONDS, checker_seconds=CHECK_SECONDS,
            combined_scientific_seconds=SCIENCE_SECONDS, external_supervisor_seconds=EXTERNAL_SECONDS,
            cpu_affinity_count=1, wrapper_soft_as_bytes=67108864, worker_as_bytes=1006632960,
            application_soft_as_sum_bytes=1073741824))
    manifest, exit_code = {}, 1
    def save():
        (output/"EXECUTION_IDENTITY.json").write_text(json.dumps(receipt, indent=2)+"\n")
    def child(label, module, args, timeout):
        with (output/(label+".stdout")).open("wb") as stdout, (output/(label+".stderr")).open("wb") as stderr:
            proc = subprocess.Popen([sys.executable, "-B", "-m", module, *args],
                stdout=stdout, stderr=stderr, start_new_session=True)
            receipt[label+"_pid"] = proc.pid
            save()
            try:
                code = proc.wait(timeout=max(.001, timeout))
            except subprocess.TimeoutExpired:
                receipt[label+"_timed_out"] = True
                try: os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: proc.wait(timeout=5.)
                except subprocess.TimeoutExpired:
                    try: os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait(timeout=5.)
                code = proc.returncode
            receipt[label+"_exit_code"] = code
            save()
            return code
    save()
    try:
        manifest = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
        actual = {name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in manifest["own_sources"]}
        if actual != manifest["source_sha256"]:
            raise ValueError("Source hash refusal before any scientific child")
        receipt["source_sha256"] = dict(actual, **{"SOURCE_MANIFEST.json":hashlib.sha256((HERE/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()})
        for label, path in (("training", training), ("fit", fit)):
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != manifest["inputs"][label]["sha256"]:
                raise ValueError("Frozen input refusal before any scientific child")
            (output/("INPUT_"+label.upper()+".zip")).write_bytes(raw)
        save()
        pipeline = time.perf_counter()
        prefix = "tools.hcsn.nonnegative_posterior_edit_20261230_r5"
        main = child("main", prefix+".main", ["--training-archive",str(training),"--fit-archive",str(fit),
            "--output-directory",str(output/"science"),"--source-commit",source_commit], MAIN_SECONDS)
        if main:
            raise RuntimeError("Original main failed; retained and not retried")
        remaining = min(CHECK_SECONDS, SCIENCE_SECONDS-(time.perf_counter()-pipeline))
        check = child("checker", prefix+".verify", ["--training-archive",str(training),"--fit-archive",str(fit),
            "--directory",str(output/"science"),"--output-file",str(output/"INDEPENDENT_CHECK.json")], remaining)
        receipt["combined_scientific_seconds"] = time.perf_counter()-pipeline
        if check:
            raise RuntimeError("Original independent check failed; retained and not retried")
        receipt["status"] = "completed"
        exit_code = 0
    except Exception as error:
        receipt.update(status="failed", error=type(error).__name__+": "+str(error))
        (output/"wrapper_exception.log").write_text(traceback.format_exc())
    finally:
        receipt["wrapper_seconds"] = time.perf_counter()-started
        receipt["wrapper_maximum_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt["maximum_worker_rss_bytes"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024
        receipt["application_rss_upper_bound_bytes"] = receipt["wrapper_maximum_rss_bytes"]+receipt["maximum_worker_rss_bytes"]
        receipt["counts_finalized"] = False
        result_file = output/"science/RESULTS.json"
        if result_file.exists():
            try:
                actual_result = json.loads(result_file.read_text())
                receipt.update(science_execution_id=actual_result["execution_id"],
                    last_persisted_lp_calls=actual_result["lp_call_attempts"],
                    scientific_admitted_fields=actual_result.get("admitted_fields", []))
                receipt["counts_finalized"] = actual_result["status"] == "completed" and receipt.get("checker_exit_code") == 0
            except Exception as error:
                receipt["result_read_error"] = type(error).__name__+": "+str(error)
        save()
        with zipfile.ZipFile(artifact, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(output.rglob("*")):
                if path.is_file(): archive.write(path, "results/"+str(path.relative_to(output)))
            for name in [*manifest.get("own_sources", []), "SOURCE_MANIFEST.json"]:
                path = HERE/name
                if path.is_file(): archive.write(path, "sources/"+name)
        receipt["artifact_bytes"] = artifact.stat().st_size
        receipt["artifact_sha256"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
        if receipt["artifact_bytes"] > 33554432:
            receipt["artifact_size_refused"] = True
            exit_code = 1
        print(json.dumps(receipt, separators=(",", ":"), allow_nan=False))
    return exit_code


if __name__ == "__main__":
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (67108864, 1006632960))
    parser = argparse.ArgumentParser()
    for name in ("training-archive", "fit-archive", "output-directory", "source-commit"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    raise SystemExit(execute(args.training_archive, args.fit_archive, args.output_directory, args.source_commit))
