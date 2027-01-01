from pathlib import Path
import argparse, hashlib, json, os, resource, subprocess, sys, time
p=argparse.ArgumentParser();p.add_argument("--base",type=Path,required=True);a=p.parse_args()
r=a.base.resolve();cost=r/"PROCESS_COST.public.json"
if cost.exists() or (r/"run_v1").exists():raise RuntimeError("Existing experiment output; no replay")
env=dict(os.environ)
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]="1"
t=time.monotonic();before=resource.getrusage(resource.RUSAGE_CHILDREN)
with (r/"stdout.log").open("xb") as out,(r/"stderr.log").open("xb") as err:
 process=subprocess.run([sys.executable,str(r/"qualify_law_ambiguity.py"),"--source",str(r/"reference_joint_law.py"),"--protocol",str(r/"PROTOCOL.public.json"),"--out",str(r/"run_v1")],stdout=out,stderr=err,env=env,timeout=300)
 out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
after=resource.getrusage(resource.RUSAGE_CHILDREN)
receipt={"schema":"hepta.wsp.synthetic-law-complete-process-cost.v1","exit_code":process.returncode,
 "CPU_user_seconds":after.ru_utime-before.ru_utime,"CPU_system_seconds":after.ru_stime-before.ru_stime,
 "CPU_total_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
 "wall_seconds":time.monotonic()-t,"maximum_RSS_KiB":after.ru_maxrss,
 "scope":"one complete child including imports, source checks, finite generator calls, directed integer uniformization and writes; not training",
 "new_Actor_calls":0,"new_entropy":0,"planned_synthetic_schedules":1,"planned_synthetic_physical_parameterizations":2,
 "completed_parameterizations":2 if process.returncode==0 else None,
 "stdout":{"bytes":(r/"stdout.log").stat().st_size,"sha256":hashlib.sha256((r/"stdout.log").read_bytes()).hexdigest()},
 "stderr":{"bytes":(r/"stderr.log").stat().st_size,"sha256":hashlib.sha256((r/"stderr.log").read_bytes()).hexdigest()}}
with cost.open("xb") as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode());f.flush();os.fsync(f.fileno())
print(json.dumps(receipt));sys.exit(process.returncode)
