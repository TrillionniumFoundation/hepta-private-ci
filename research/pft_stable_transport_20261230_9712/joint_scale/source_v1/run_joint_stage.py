"""Bound one sealed phase; write cost and failure receipts without scientific retry."""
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


def validate_arguments(stage, argv, root, out):
    if stage == 'synthetic':
        if argv != [str(out/'JOINT_SCALE_CORE_CONTROLS.json')]:
            raise ValueError('synthetic output must be the fixed operator artifact')
        return
    paths = {'--inputs', '--input-manifest', '--protocol', '--source-manifest', '--source-root', '--out'}
    hashes = {'--protocol-sha256', '--source-manifest-sha256'}
    if stage == 'native':
        paths.add('--construction-seal'); hashes.add('--construction-seal-sha256')
    flags = paths | hashes | {'--stage'}
    if len(argv) != 2*len(flags) or set(argv[::2]) != flags or len(set(argv[::2])) != len(flags):
        raise ValueError('exact complete flag/value pairs required')
    values = dict(zip(argv[::2], argv[1::2]))
    if values['--stage'] != stage:
        raise ValueError('phase argument mismatch')
    for key in paths:
        if not Path(values[key]).is_absolute():
            raise ValueError('absolute bound paths required')
    if Path(values['--source-root']).resolve() != root or Path(values['--out']).resolve() != out:
        raise ValueError('phase source/output must match operator scope')
    if any(len(values[key]) != 64 or any(c not in '0123456789abcdef' for c in values[key]) for key in hashes):
        raise ValueError('complete lowercase SHA256 required')


def main():
    os.umask(0o077)
    q = json.load(sys.stdin)
    stage = q["stage"]
    if stage not in {"construct", "native", "synthetic"}:
        raise ValueError("unknown fixed phase")
    root = Path(q["source_root"]).resolve()
    entry = root/("test_joint_scale_core.py" if stage == "synthetic" else "run_joint_scale.py")
    if entry.is_symlink() or sha(entry) != q["entry_sha256"]:
        raise ValueError("phase source identity mismatch")
    argv = q.get("argv", [])
    if not isinstance(argv, list) or any(type(x) is not str for x in argv):
        raise ValueError("argv must be a string list")
    out = Path(q["out_dir"]).resolve()
    if out == root or root in out.parents:
        raise ValueError("operator output must be outside the sealed source tree")
    validate_arguments(stage, argv, root, out)
    out.mkdir(parents=True, exist_ok=True)
    paths = {key: out/(stage+suffix) for key, suffix in [
        ("stdout", ".stdout"), ("stderr", ".stderr"), ("child_resource", "_CHILD_RESOURCE.json"),
        ("receipt", "_OPERATOR_RECEIPT.json")]}
    if any(p.exists() for p in paths.values()):
        raise ValueError("preserve prior phase receipts")
    thread_env = {k: os.environ.get(k) for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]}
    if any(v != "1" for v in thread_env.values()):
        raise ValueError("single-thread environment required")
    payload = dict(q, entry=str(entry), child_resource=str(paths["child_resource"]))
    bootstrap = '''import json,os,pathlib,resource,runpy,sys
q=json.loads(sys.argv[1]); os.umask(0o077)
limited=q['stage'] in ('construct','synthetic')
if limited:
 old=resource.getrlimit(resource.RLIMIT_AS)
 ceiling=536870912 if old[1] == resource.RLIM_INFINITY else min(536870912,old[1])
 resource.setrlimit(resource.RLIMIT_AS,(ceiling,ceiling))
old=resource.getrlimit(resource.RLIMIT_FSIZE)
ceiling=4194304 if old[1] == resource.RLIM_INFINITY else min(4194304,old[1])
resource.setrlimit(resource.RLIMIT_FSIZE,(ceiling,ceiling))
record={'stage':q['stage'],'address_space_limit_bytes':list(resource.getrlimit(resource.RLIMIT_AS)),
 'per_file_limit_bytes':list(resource.getrlimit(resource.RLIMIT_FSIZE)),
 'scientific_imports_before_limits':False,'address_space_limited_by_this_wrapper':limited}
def cgroup_observation():
 result={'levels':[],'effective_memory_max_bytes':None,'effective_cpu_quota_cores':None}
 try:
  line=next(x for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
  root=pathlib.Path('/sys/fs/cgroup').resolve(); base=(root/line[3:].lstrip('/')).resolve()
  if base!=root and root not in base.parents: raise ValueError('cgroup path outside mounted root')
  mems=[]; cpus=[]
  while True:
   row={'level':len(result['levels'])}
   for name in ['memory.max','cpu.max','memory.peak']:
    p=base/name
    if p.is_file(): row[name]=p.read_text().strip()
   if row.get('memory.max','max')!='max': mems.append(int(row['memory.max']))
   quota=row.get('cpu.max','max 100000').split()
   if quota[0]!='max': cpus.append(int(quota[0])/int(quota[1]))
   result['levels'].append(row)
   if base==root: break
   base=base.parent
  result['effective_memory_max_bytes']=min(mems) if mems else None
  result['effective_cpu_quota_cores']=min(cpus) if cpus else None
 except Exception as error: result['observation_error']=type(error).__name__+': '+str(error)
 return result
record['cgroup_at_start']=cgroup_observation()
record['nice']=os.getpriority(os.PRIO_PROCESS,0)
record['affinity_cpu_count']=len(os.sched_getaffinity(0))
memory=record['cgroup_at_start']['effective_memory_max_bytes']; cpu=record['cgroup_at_start']['effective_cpu_quota_cores']
record['native_supervisor_limits_verified']=bool(isinstance(memory,int) and 0<memory<=536870912 and cpu is not None and 0<cpu<=1)
def save_resource(): pathlib.Path(q['child_resource']).write_text(json.dumps(record,sort_keys=True)+'\\n')
save_resource()
if q['stage']=='native' and not record['native_supervisor_limits_verified']:
 raise ValueError('native supervisor memory/CPU limits not observed before scientific imports')
if q.get('dependency_dir'): sys.path.insert(0,q['dependency_dir'])
sys.path.insert(0,q['source_root'])
sys.argv=[q['entry']]+q.get('argv',[])
try: runpy.run_path(q['entry'],run_name='__main__')
finally:
 record['cgroup_at_end']=cgroup_observation(); record['scientific_peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
 save_resource()
'''
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"schema": "hepta.joint_scale.phase_operator.v1", "stage": stage,
        "entry_sha256": q["entry_sha256"], "timeout_seconds": 120, "timed_out": False,
        "returncode": None, "thread_environment": thread_env,
        "memory_enforcement": "scientific_child_RLIMIT_AS_512MiB" if stage != "native" else "external_native_supervisor_512MiB",
        "scientific_retry": False}
    try:
        with paths["stdout"].open("xb") as stdout, paths["stderr"].open("xb") as stderr:
            process = subprocess.run([sys.executable, "-I", "-B", "-c", bootstrap, json.dumps(payload)],
                stdout=stdout, stderr=stderr, timeout=120, check=False)
        receipt["returncode"] = process.returncode
    except subprocess.TimeoutExpired:
        receipt["timed_out"] = True
        receipt["failure"] = "scientific_phase_wall_timeout"
    except Exception as error:
        receipt["failure"] = {"type": type(error).__name__, "message": str(error)}
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        receipt['entry_unchanged_after_execution'] = not entry.is_symlink() and sha(entry) == q['entry_sha256']
    except OSError as error:
        receipt['entry_unchanged_after_execution'] = False
        receipt['entry_final_error'] = type(error).__name__+': '+str(error)
    receipt["cost"] = {"wall_seconds": time.perf_counter()-started,
        "child_cpu_user_seconds": after.ru_utime-before.ru_utime,
        "child_cpu_system_seconds": after.ru_stime-before.ru_stime,
        "child_peak_rss_kib": after.ru_maxrss}
    receipt["artifacts"] = [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
        for key, p in paths.items() if key != "receipt" and p.exists()]
    paths["receipt"].write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps(receipt, allow_nan=False))
    raise SystemExit(0 if receipt["returncode"] == 0 and not receipt["timed_out"] and receipt['entry_unchanged_after_execution'] else 1)


if __name__ == "__main__":
    main()
