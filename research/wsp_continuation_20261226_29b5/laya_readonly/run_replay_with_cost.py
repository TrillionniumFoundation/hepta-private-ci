"""Complete-process receipt for the fixed read-only historical Laya replay."""
import argparse,hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);a=p.parse_args()
 if a.out.exists() or a.receipt.exists():raise RuntimeError('fresh replay outputs')
 log=a.receipt.parent/'REPLAY_STDOUT.private.log';err=a.receipt.parent/'REPLAY_STDERR.private.log'
 before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
 with log.open('xb') as stdout,err.open('xb') as stderr:
  done=subprocess.run([sys.executable,str(a.root/'replay_laya_candidate.py'),'--root',str(a.root),'--out',str(a.out)],stdout=stdout,stderr=stderr,timeout=30,check=False)
 after=resource.getrusage(resource.RUSAGE_CHILDREN)
 r={'schema':'hepta.wsp.real-laya-replay-process-cost.v1','exit_code':done.returncode,
  'CPU_user_seconds':after.ru_utime-before.ru_utime,'CPU_system_seconds':after.ru_stime-before.ru_stime,
  'CPU_total_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,'wall_seconds':time.monotonic()-start,
  'RUSAGE_CHILDREN_ru_maxrss_KiB':after.ru_maxrss,'scope':'complete fresh CPU replay subprocess including Python and NumPy imports; no encoder/model forward',
  'stdout_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),'stderr_bytes':err.stat().st_size}
 with a.receipt.open('x') as f:json.dump(r,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(r),flush=True)
 if done.returncode:raise SystemExit(1)
if __name__=='__main__':main()
