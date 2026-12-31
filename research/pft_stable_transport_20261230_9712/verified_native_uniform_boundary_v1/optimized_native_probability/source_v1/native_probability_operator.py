"""One bounded child invocation; complete cost/failure receipt; no retries."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    os.umask(0o077)
    q = json.load(sys.stdin)
    if q.get("mode") not in {"synthetic", "audit"} or not isinstance(q.get("request_id"), str):
        raise ValueError("fixed_request_identity_required")
    entry = Path(q["entry"])
    if not entry.is_absolute() or entry.is_symlink() or sha(entry) != q["entry_sha256"]:
        raise ValueError("entry_identity_mismatch")
    expected_entry = "test_native_probability.py" if q["mode"] == "synthetic" else "native_probability_audit.py"
    if entry.name != expected_entry:
        raise ValueError("mode_entry_mismatch")
    out = Path(q["out_dir"])
    if not out.is_absolute() or out == entry.parent or entry.parent in out.parents:
        raise ValueError("output_must_be_outside_source")
    out.mkdir(parents=True, exist_ok=False)
    env = {k: os.environ.get(k) for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]}
    if any(v != "1" for v in env.values()):
        raise ValueError("single_thread_environment_required")
    child = dict(q["child_request"], out_dir=str(out))
    payload = {"entry": str(entry), "entry_sha256": q["entry_sha256"], "child": child,
               "resource_path": str(out / "CHILD_RESOURCE.json")}
    bootstrap = r'''import hashlib,io,json,os,pathlib,resource,sys,time
p=json.load(sys.stdin)
os.umask(0o077)
allowed=os.sched_getaffinity(0)
os.sched_setaffinity(0,{min(allowed)})
for kind,ceiling in [(resource.RLIMIT_AS,536870912),(resource.RLIMIT_CPU,30),(resource.RLIMIT_FSIZE,16777216)]:
 old=resource.getrlimit(kind)
 bound=ceiling if old[1]==resource.RLIM_INFINITY else min(ceiling,old[1])
 resource.setrlimit(kind,(bound,bound))
record={'scientific_imports_before_limits':False,'affinity_cpu_count':len(os.sched_getaffinity(0)),
 'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),
 'cpu_limit_seconds':list(resource.getrlimit(resource.RLIMIT_CPU)),
 'per_file_limit_bytes':list(resource.getrlimit(resource.RLIMIT_FSIZE))}
def save():
 pathlib.Path(p['resource_path']).write_text(json.dumps(record,sort_keys=True)+'\n')
save()
if record['affinity_cpu_count']!=1 or record['address_space_limit_bytes'][0]>536870912:
 raise ValueError('bounded_child_limits_not_observed')
raw=pathlib.Path(p['entry']).read_bytes()
if hashlib.sha256(raw).hexdigest()!=p['entry_sha256']:
 raise ValueError('child_entry_snapshot_mismatch')
sys.stdin=io.TextIOWrapper(io.BytesIO(json.dumps(p['child']).encode('utf-8')),encoding='utf-8')
sys.argv=[p['entry']]
try:
 exec(compile(raw,p['entry'],'exec'),{'__name__':'__main__','__file__':p['entry']})
finally:
 u=resource.getrusage(resource.RUSAGE_SELF)
 record['peak_rss_kib']=u.ru_maxrss
 record['cpu_user_seconds']=u.ru_utime
 record['cpu_system_seconds']=u.ru_stime
 save()
'''
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"schema": "hepta.native_probability.operator.v1", "mode": q["mode"],
               "request_id": q["request_id"], "entry_sha256": q["entry_sha256"],
               "scientific_retry": False, "timeout_seconds": 40, "timed_out": False,
               "returncode": None, "thread_environment": env, "scientific_forwards": 0,
               "weight_writes": 0, "monetary_cost": None}
    try:
        with (out / "operator.stdout").open("xb") as stdout, (out / "operator.stderr").open("xb") as stderr:
            completed = subprocess.run([sys.executable, "-I", "-B", "-c", bootstrap],
                input=json.dumps(payload).encode(), stdout=stdout, stderr=stderr, timeout=40, check=False)
        receipt["returncode"] = completed.returncode
    except subprocess.TimeoutExpired:
        receipt.update(timed_out=True, failure="child_wall_timeout")
    except Exception as error:
        receipt["failure"] = {"type": type(error).__name__, "message": str(error)}
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt["cost"] = {"wall_seconds": time.perf_counter() - started,
        "child_cpu_user_seconds": after.ru_utime - before.ru_utime,
        "child_cpu_system_seconds": after.ru_stime - before.ru_stime,
        "child_peak_rss_kib": after.ru_maxrss,
        "includes_child_imports_and_final_artifacts": True,
        "excludes_operator_final_serialization": True}
    try:
        receipt["entry_unchanged_after_execution"] = not entry.is_symlink() and sha(entry) == q["entry_sha256"]
    except OSError:
        receipt["entry_unchanged_after_execution"] = False
    receipt["artifacts"] = [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
                            for p in sorted(out.iterdir()) if p.is_file()]
    raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (out / "OPERATOR_RECEIPT.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(receipt, allow_nan=False))
    return 0 if receipt["returncode"] == 0 and not receipt["timed_out"] and receipt["entry_unchanged_after_execution"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
