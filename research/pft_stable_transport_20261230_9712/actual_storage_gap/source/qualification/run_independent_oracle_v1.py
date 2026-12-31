"""One foreground independent storage-gap qualification; no retry."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).parent.resolve()
AUTHOR = ROOT/"author"
FILES = [AUTHOR/"storage_gap.py", AUTHOR/"test_storage_gap.py",
         AUTHOR/"SYNTHETIC_CONTROLS_V1.json",
         ROOT/"independent_as_integer_ratio_v1.py", Path(__file__).resolve()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")


def restrict():
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(180,180))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))


def main():
    before = {str(p.relative_to(ROOT)):sha(p) for p in FILES}
    freeze = dict(schema="hepta.storage-gap.independent-oracle-freeze.v1",
                  files=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=sha(p)) for p in FILES],
                  planned_finite_F32_words=4080, planned_finite_F64_words=32752,
                  planned_nonfinite_rejections=32, planned_tiny_matrix_audits=16,
                  actual_model_npz_reads=0, actual_storage_gap_audits=0,
                  expected_core_sha256="a48eb074824f36d172168d4c68495e4301fff809410f3c4560650e8f40cd0f5b")
    fp = ROOT/"INDEPENDENT_ORACLE_FREEZE_V1.json"
    save(fp,freeze)
    stdout,stderr = ROOT/"INDEPENDENT_ORACLE_RESULTS_V1.json",ROOT/"INDEPENDENT_ORACLE_V1.stderr.log"
    env = dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONOPTIMIZE",None)
    start = time.monotonic()
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    code,error,timed_out = None,None,False
    try:
        with stdout.open("xb") as out,stderr.open("xb") as err:
            child = subprocess.Popen([sys.executable,"-B",str(ROOT/"independent_as_integer_ratio_v1.py")],
                                     cwd=ROOT,env=env,stdout=out,stderr=err,preexec_fn=restrict)
            try:
                code = child.wait(timeout=180)
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                code = child.wait()
    except Exception as exc:
        error = dict(type=type(exc).__name__,message=str(exc))
    after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = {str(p.relative_to(ROOT)):sha(p) for p in FILES}
    receipt = dict(schema="hepta.storage-gap.independent-oracle-operator.v1",
                   freeze_sha256=sha(fp),exit_code=code,timed_out=timed_out,operator_error=error,
                   source_before=before,source_after=after,sources_unchanged=before==after,
                   whole_child_wall_seconds=time.monotonic()-start,
                   whole_child_user_cpu_seconds=after_usage.ru_utime-before_usage.ru_utime,
                   whole_child_system_cpu_seconds=after_usage.ru_stime-before_usage.ru_stime,
                   peak_child_rss_kib=after_usage.ru_maxrss,actual_model_npz_reads=0,
                   actual_candidate_constructions=0,actual_storage_gap_audits=0,native_forwards=0,
                   synthetic_validation_attempts=1,automatic_retries=0,
                   stdout_sha256=sha(stdout) if stdout.exists() else None,
                   stderr_sha256=sha(stderr) if stderr.exists() else None)
    receipt["successful"] = code==0 and not timed_out and error is None and before==after
    rp = ROOT/"INDEPENDENT_ORACLE_OPERATOR_RECEIPT_V1.json"
    save(rp,receipt)
    print(json.dumps(dict(successful=receipt["successful"],receipt_sha256=sha(rp),
                         whole_child_wall_seconds=receipt["whole_child_wall_seconds"],
                         whole_child_cpu_seconds=receipt["whole_child_user_cpu_seconds"]+receipt["whole_child_system_cpu_seconds"],
                         peak_child_rss_kib=receipt["peak_child_rss_kib"])))
    return receipt["successful"]


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
