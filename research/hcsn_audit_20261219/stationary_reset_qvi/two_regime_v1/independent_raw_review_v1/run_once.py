"""Exactly one read-only audit invocation; never starts a scientific producer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path,value):
    with path.open("x",encoding="utf-8") as handle:
        json.dump(value,handle,indent=2,allow_nan=False);handle.write("\n")

def main(manifest_sha256):
    root=Path(__file__).resolve().parent
    execution=root/"execution_review_v1";output=root/"results_review_v1"
    execution.mkdir(exist_ok=False)
    if output.exists():
        raise RuntimeError("Independent audit output exists; no retry")
    mf=root/"SOURCE_FREEZE.json"
    if digest(mf)!=manifest_sha256:
        raise RuntimeError("Review manifest identity differs")
    manifest=json.loads(mf.read_text())
    before={row["file"]:digest(root/row["file"]) for row in manifest["files"]}
    expected={row["file"]:row["sha256"] for row in manifest["files"]}
    if before!=expected:
        write(execution/"source_identity_failure.json",dict(actual=before,expected=expected))
        raise RuntimeError("Frozen audit source identity differs")
    protocol=json.loads((root/"protocol.json").read_text())
    env=os.environ.copy()
    threads={k:"1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS")}
    env.update(threads)
    command=[sys.executable,"-B",str(root/"verify_two_regime_arrays.py"),
        "--root",protocol["original_root"],"--archive",protocol["original_archive"],
        "--output",str(output),"--review-manifest-sha256",manifest_sha256]
    def limits():
        resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
        resource.setrlimit(resource.RLIMIT_CPU,(90,90))
    started=time.perf_counter();timeout=False;launch_exception=None
    with (execution/"stdout.txt").open("xb") as out,(execution/"stderr.txt").open("xb") as err:
        try:
            child=subprocess.run(command,cwd=root,env=env,stdout=out,stderr=err,
                preexec_fn=limits,timeout=120,check=False)
            exit_code=child.returncode
        except subprocess.TimeoutExpired:
            timeout=True;exit_code=None
        except Exception as error:
            launch_exception=dict(type=type(error).__name__,reason=str(error));exit_code=None
    elapsed=time.perf_counter()-started
    after={row["file"]:digest(root/row["file"]) for row in manifest["files"]}
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(schema="hcsn.two-regime.raw-review-controller.v1",
        review_manifest_sha256=manifest_sha256,command=command,python=platform.python_version(),
        exit_code=exit_code,timed_out=timeout,launch_exception=launch_exception,
        requested_thread_environment=threads,
        thread_scope="Environment requests only; no CPU affinity/native thread getter verification.",
        wall_seconds=elapsed,child_user_seconds=usage.ru_utime,
        child_system_seconds=usage.ru_stime,child_maxrss_bytes_linux=usage.ru_maxrss*1024,
        limits=dict(address_space_bytes=1024**3,cpu_seconds=90,wall_timeout_seconds=120),
        source_before=before,source_after=after,source_unchanged=before==after,
        stdout_bytes=(execution/"stdout.txt").stat().st_size,
        stderr_bytes=(execution/"stderr.txt").stat().st_size,
        independent_summary_exists=(output/"summary.json").is_file(),
        scientific_producer_invocations=0,root_solves=0,W_calls=0)
    write(execution/"receipt.json",receipt);print(json.dumps(receipt,allow_nan=False))
    return 0 if exit_code==0 and not timeout and before==after else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest-sha256",required=True)
    args=parser.parse_args()
    raise SystemExit(main(args.manifest_sha256))

