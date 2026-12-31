"""One bounded process, one frozen study; no restart."""
from pathlib import Path
import argparse,hashlib,json,os,resource,shutil,subprocess,sys,time

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,x):
 with Path(p).open('xb') as f:f.write((json.dumps(x,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
def main():
 p=argparse.ArgumentParser()
 for name in ('freeze','receipt','output','process-output'):p.add_argument('--'+name,required=True)
 a=p.parse_args();fr=Path(a.freeze).read_bytes();r=json.loads(fr)['request']
 if r['execution_driver']['identity']!=pin(Path(__file__).read_bytes()):raise ValueError('driver identity')
 out=Path(a.process_output);out.mkdir(exist_ok=False,parents=True);env=dict(os.environ)
 for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
 disk=shutil.disk_usage(out)
 save(out/'RESOURCE_SNAPSHOT.private.json',{'time_ns':time.time_ns(),'disk_free_bytes':disk.free,'logical_CPUs':os.cpu_count(),
  'host_memory_info':Path('/proc/meminfo').read_text(),'load_average':list(os.getloadavg()),
  'worker_threads_environment':{k:env[k] for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')},
  'choice':'local CPU under recorded root authorization; no cloud or remote launch by driver'})
 if disk.free<2*2**30:raise RuntimeError('less than 2 GiB free workspace')
 args=[sys.executable,str(Path(__file__).with_name('root_scope_run.py')),'--freeze',a.freeze,'--receipt',a.receipt,'--output',a.output]
 save(out/'STARTED.private.json',{'started_unix_ns':time.time_ns(),'freeze':pin(fr),'args':args,'CPU_limit':1800,'wall_limit':3600})
 def limits():resource.setrlimit(resource.RLIMIT_CPU,(1800,1800))
 before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic();timeout=False;rc=None
 with (out/'stdout.log').open('x') as stdout,(out/'stderr.log').open('x') as stderr:
  try:rc=subprocess.run(args,env=env,stdout=stdout,stderr=stderr,timeout=3600,preexec_fn=limits).returncode
  except subprocess.TimeoutExpired:timeout=True
 after=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;elapsed=time.monotonic()-wall
 rp=Path(a.output)/'RESULT.public.json';worker=json.loads(rp.read_bytes()) if rp.exists() else None
 ok=rc==0 and not timeout and cpu<=1800 and elapsed<=3600 and worker is not None and worker['completed'] is True and worker['freeze']==pin(fr)
 result={'schema':'hepta.root-scope.whole-process.v3','successful_complete_process':ok,'returncode':rc,'wall_timeout':timeout,
  'worker_CPU_including_import_and_exit':cpu,'wall_seconds':elapsed,'max_rss_KiB':after.ru_maxrss,'freeze':pin(fr),
  'worker_result':pin(rp.read_bytes()) if rp.exists() else None,'hard_child_RLIMIT_CPU_seconds':1800,
  'subprocess_wall_timeout_seconds':3600,'internal_polling_is_not_a_hard_interrupt':True,'ended_unix_ns':time.time_ns(),'attempt_count':1}
 save(out/'PROCESS_COST.public.json',result);print(json.dumps(result,sort_keys=True),flush=True)
 if not ok:raise SystemExit(1)
if __name__=='__main__':main()
