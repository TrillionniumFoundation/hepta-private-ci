#!/usr/bin/env python3
"""One precheck, 60s hard process-group cap, zero scientific fit/Actor."""
import argparse,datetime,hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
THREAD_KEYS=("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
 "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True);ap.add_argument("--protocol-sha256",required=True)
    args=ap.parse_args();root=Path(args.root).resolve()
    b=(root/"PRECHECK_PROTOCOL_FROZEN.json").read_bytes()
    if hashlib.sha256(b).hexdigest()!=args.protocol_sha256:raise ValueError("protocol mismatch")
    p=json.loads(b)
    if str(root)!=p["fixed_root"] or p["hard_wall_seconds"]!=60:raise ValueError("root/budget mismatch")
    with (root/"PRECHECK_SUPERVISOR_CLAIM.json").open("x") as f:
        json.dump({"protocol_sha256":args.protocol_sha256,"one_launch":True,
          "utc":datetime.datetime.now(datetime.timezone.utc).isoformat()},f,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    if os.statvfs(root).f_bavail*os.statvfs(root).f_frsize<256*1024*1024:
        raise ValueError("free disk reserve failed")
    env=os.environ.copy();env.update({k:"1" for k in THREAD_KEYS});env["PYTHONDONTWRITEBYTECODE"]="1"
    began=time.monotonic();status="completed"
    with (root/"PRECHECK.stdout").open("xb") as so,(root/"PRECHECK.stderr").open("xb") as se:
        proc=subprocess.Popen([sys.executable,str(root/"source/precheck_reference_value.py"),
          "--root",str(root),"--protocol-sha256",args.protocol_sha256],
          env=env,stdout=so,stderr=se,start_new_session=True)
        try:rc=proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            status="hard_timeout";os.killpg(proc.pid,signal.SIGKILL);rc=proc.wait()
    result={"status":status,"returncode":rc,"wall_seconds":time.monotonic()-began,
      "hard_wall_seconds":60,"protocol_sha256":args.protocol_sha256,
      "solver_calls":0,"Actor_calls":0,"new_worlds":0,"new_seeds":0,"test_worlds_read":0,
      "timeout_no_retry":True}
    with (root/"PRECHECK_SUPERVISOR_RESULT.json").open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print(json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
