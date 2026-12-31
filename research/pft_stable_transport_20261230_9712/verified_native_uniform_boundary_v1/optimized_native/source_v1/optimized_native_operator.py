"""Bounded operator; native requires observed external cgroup caps before imports."""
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
    if q.get("mode") not in {"native", "synthetic"} or not isinstance(q.get("request_id"), str):
        raise ValueError("fixed_operator_identity_required")
    entry = Path(q["entry"])
    expected_name = "optimized_native_run.py" if q["mode"] == "native" else "test_optimized_native.py"
    if not entry.is_absolute() or entry.is_symlink() or entry.name != expected_name or sha(entry) != q["entry_sha256"]:
        raise ValueError("operator_entry_identity_mismatch")
    out = Path(q["out_dir"])
    if not out.is_absolute() or out == entry.parent or entry.parent in out.parents:
        raise ValueError("output_outside_source_required")
    out.mkdir(parents=True, exist_ok=False)
    env = {k: os.environ.get(k) for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]}
    if any(v != "1" for v in env.values()):
        raise ValueError("single_thread_environment_required")
    payload = {"mode": q["mode"], "entry": str(entry), "entry_sha256": q["entry_sha256"],
               "child": dict(q["child_request"], out_dir=str(out)), "resource_path": str(out / "CHILD_RESOURCE.json")}
    bootstrap = r'''import hashlib,io,json,os,pathlib,resource,sys
p=json.load(sys.stdin)
os.umask(0o077)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
old=resource.getrlimit(resource.RLIMIT_FSIZE)
cap=8388608 if old[1]==resource.RLIM_INFINITY else min(8388608,old[1])
resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap))
if p['mode']=='synthetic':
 old=resource.getrlimit(resource.RLIMIT_AS)
 cap=536870912 if old[1]==resource.RLIM_INFINITY else min(536870912,old[1])
 resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
def cgroup_observation():
 result={'levels':[],'effective_memory_max_bytes':None,'effective_cpu_quota_cores':None}
 try:
  line=next(x for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
  root=pathlib.Path('/sys/fs/cgroup').resolve(); here=(root/line[3:].lstrip('/')).resolve()
  if here!=root and root not in here.parents: raise ValueError('cgroup_outside_mount')
  memories=[]; quotas=[]
  while True:
   row={'level':len(result['levels'])}
   for name in ['memory.max','memory.peak','cpu.max']:
    path=here/name
    if path.is_file(): row[name]=path.read_text().strip()
   if row.get('memory.max','max')!='max': memories.append(int(row['memory.max']))
   parts=row.get('cpu.max','max 100000').split()
   if parts[0]!='max': quotas.append(int(parts[0])/int(parts[1]))
   result['levels'].append(row)
   if here==root: break
   here=here.parent
  result['effective_memory_max_bytes']=min(memories) if memories else None
  result['effective_cpu_quota_cores']=min(quotas) if quotas else None
 except Exception as error: result['observation_error_type']=type(error).__name__
 return result
record={'mode':p['mode'],'scientific_imports_before_limits':False,
 'affinity_cpu_count':len(os.sched_getaffinity(0)),
 'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),
 'address_space_limited_by_wrapper':p['mode']=='synthetic',
 'per_file_limit_bytes':list(resource.getrlimit(resource.RLIMIT_FSIZE)),
 'cgroup_at_start':cgroup_observation()}
def save(): pathlib.Path(p['resource_path']).write_text(json.dumps(record,sort_keys=True)+'\n')
mem=record['cgroup_at_start']['effective_memory_max_bytes']; cpu=record['cgroup_at_start']['effective_cpu_quota_cores']
record['native_cgroup_limits_verified']=bool(isinstance(mem,int) and 0<mem<=536870912 and cpu is not None and 0<cpu<=1)
save()
if p['mode']=='native' and not record['native_cgroup_limits_verified']:
 raise ValueError('native_external_cgroup_limits_not_observed')
raw=pathlib.Path(p['entry']).read_bytes()
if hashlib.sha256(raw).hexdigest()!=p['entry_sha256']:raise ValueError('child_entry_snapshot_mismatch')
sys.stdin=io.TextIOWrapper(io.BytesIO(json.dumps(p['child']).encode('utf-8')),encoding='utf-8')
sys.argv=[p['entry']]
try: exec(compile(raw,p['entry'],'exec'),{'__name__':'__main__','__file__':p['entry']})
finally:
 usage=resource.getrusage(resource.RUSAGE_SELF)
 record['peak_rss_kib']=usage.ru_maxrss
 record['cpu_user_seconds']=usage.ru_utime
 record['cpu_system_seconds']=usage.ru_stime
 record['cgroup_at_end']=cgroup_observation()
 save()
'''
    timeout = 110 if q["mode"] == "native" else 40
    receipt = {"schema": "hepta.optimized_native.operator.v1", "mode": q["mode"], "request_id": q["request_id"],
               "entry_sha256": q["entry_sha256"], "returncode": None, "timed_out": False, "timeout_seconds": timeout,
               "thread_environment": env, "scientific_retry": False, "monetary_cost": None}
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        with (out / "operator.stdout").open("xb") as stdout, (out / "operator.stderr").open("xb") as stderr:
            result = subprocess.run([sys.executable, "-I", "-B", "-c", bootstrap], input=json.dumps(payload).encode(),
                                    stdout=stdout, stderr=stderr, timeout=timeout, check=False)
        receipt["returncode"] = result.returncode
    except subprocess.TimeoutExpired:
        receipt.update(timed_out=True, failure="child_wall_timeout")
    except Exception as error:
        receipt["failure_type"] = type(error).__name__
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt["cost"] = {"wall_seconds": time.perf_counter() - started,
        "child_cpu_user_seconds": after.ru_utime - before.ru_utime, "child_cpu_system_seconds": after.ru_stime - before.ru_stime,
        "child_peak_rss_kib": after.ru_maxrss, "includes_child_imports_and_final_artifacts": True}
    try: receipt["entry_unchanged_after_execution"] = not entry.is_symlink() and sha(entry) == q["entry_sha256"]
    except OSError: receipt["entry_unchanged_after_execution"] = False
    receipt["artifacts"] = [{"name": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}
                            for path in sorted(out.iterdir()) if path.is_file()]
    raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (out / "OPERATOR_RECEIPT.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(receipt, allow_nan=False))
    return 0 if receipt["returncode"] == 0 and not receipt["timed_out"] and receipt["entry_unchanged_after_execution"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
