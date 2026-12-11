#!/usr/bin/env python3
import hashlib,json,os,pathlib,resource,subprocess,sys,time
root=pathlib.Path(__file__).resolve().parent
script=root/"independent_replay.py"
out=root/"postrun_v1"
log=root/"postrun_v1.log"
receipt=root/"postrun_v1_outer_receipt.json"
if any(p.exists() for p in (out,log,receipt)):raise FileExistsError("Preserve prior verifier attempt")
cmd=[sys.executable,"-B",str(script),"--study","/tmp/hepta-continuation-67ad8f/circuit_adaptive",
     "--base-study","/tmp/hepta-continuation-67ad8f/query_decoder",
     "--input-root","/tmp/hepta-continuation-67ad8f/inputs",
     "--fit-dir","/tmp/hepta-continuation-67ad8f/circuit_adaptive/fit_v1",
     "--fresh-dir","/tmp/hepta-continuation-67ad8f/circuit_adaptive/fresh_v1",
     "--output",str(out),"--tiny-forward"]
env=os.environ.copy()
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS"):env[key]="1"
env["PYTHONDONTWRITEBYTECODE"]="1"
def limit():resource.setrlimit(resource.RLIMIT_CPU,(55,55))
r={"argv":cmd,"verifier_sha256":hashlib.sha256(script.read_bytes()).hexdigest(),
   "task_fits_permitted":0,"outer_wall_limit_seconds":60,"cpu_limit_seconds":55,
   "source_commit":"c2ca6a2e322c7a7af955b1d3bccd53eab3d6980b",
   "fit_commit":"8c6f18651f96432474dfe085c8e74f543aede0bb",
   "fresh_commit":"ec7844c3a0bc757e29ee69ee5e6d6e91b394721d",
   "fit_archive_sha256":"d4a010414c0d6c854e4afab241050aa4e7faca21a7dda7248fee558af2c12438",
   "fresh_archive_sha256":"e8ca3e02a4c57d4ec6229d9c3b4e2e9e2ace23ded478109471315bcc8a64a619",
   "timeout":False}
start=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
with log.open("x") as f:
 child=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,preexec_fn=limit)
 try:r["exit_code"]=child.wait(timeout=60)
 except subprocess.TimeoutExpired:child.kill();r.update(exit_code=child.wait(),timeout=True)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
r.update(wall_seconds=time.perf_counter()-start,child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
         maximum_rss_kib=after.ru_maxrss,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),
         source_unchanged=hashlib.sha256(script.read_bytes()).hexdigest()==r["verifier_sha256"])
receipt.write_text(json.dumps(r,indent=2)+"\n")
print(json.dumps(r))
print(log.read_text())
raise SystemExit(r["exit_code"] if r["exit_code"]>=0 else 1)

