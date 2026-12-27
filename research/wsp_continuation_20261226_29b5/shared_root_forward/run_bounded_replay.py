"""One bounded child for an existing-world engineering replay; no retry."""
from pathlib import Path
import argparse,hashlib,json,os,resource,shutil,subprocess,sys,time,traceback

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,obj):
 with Path(p).open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',required=True);ap.add_argument('--mode',choices=('qualification','full'),required=True)
 ap.add_argument('--output',required=True);ap.add_argument('--process-output',required=True);ap.add_argument('--qualification-result');ap.add_argument('--qualification-process');a=ap.parse_args()
 rr=Path(a.request).read_bytes();r=json.loads(rr);c=r['limits'][a.mode]
 me=r['source_files']['run_bounded_replay.py'];assert pin(Path(__file__).read_bytes())==me['identity']
 out=Path(a.process_output);out.mkdir(parents=True,exist_ok=False);env=dict(os.environ)
 for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
 snap={'time_ns':time.time_ns(),'mode':a.mode,'disk_free_bytes':shutil.disk_usage(out).free,'logical_CPUs':os.cpu_count(),'load_average':list(os.getloadavg()),'host_memory_info':Path('/proc/meminfo').read_text(),'request':pin(rr)}
 save(out/'RESOURCE_SNAPSHOT.private.json',snap)
 args=[sys.executable,str(Path(__file__).with_name('run_shared_replay.py')),'--request',a.request,'--mode',a.mode,'--output',a.output]
 if a.mode=='full':
  assert a.qualification_result and a.qualification_process
  args+=['--qualification-result',a.qualification_result,'--qualification-process',a.qualification_process]
 save(out/'STARTED.private.json',{'started_unix_ns':time.time_ns(),'args':args,'limits':c,'request':pin(rr)})
 before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic();rc=None;timeout=False;started=False;failure=None
 try:
  if snap['disk_free_bytes']<c['minimum_start_disk_bytes']:raise RuntimeError('FROZEN_DISK_MINIMUM')
  def limits():resource.setrlimit(resource.RLIMIT_CPU,(c['CPU_seconds'],c['CPU_seconds']))
  with (out/'stdout.log').open('x') as stdout,(out/'stderr.log').open('x') as stderr:
   started=True
   try:rc=subprocess.run(args,env=env,stdout=stdout,stderr=stderr,timeout=c['wall_seconds'],preexec_fn=limits).returncode
   except subprocess.TimeoutExpired:timeout=True
 except Exception as e:failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
 after=resource.getrusage(resource.RUSAGE_CHILDREN);elapsed=time.monotonic()-wall;cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
 rp=Path(a.output)/'RESULT.public.json';raw=rp.read_bytes() if rp.exists() else None;worker=json.loads(raw) if raw else None
 okay=started and rc==0 and not timeout and failure is None and cpu<=c['CPU_seconds'] and elapsed<=c['wall_seconds'] and worker is not None and worker['completed'] is True and worker['request']==pin(rr)
 result={'schema':'hepta.shared-root.whole-process.v1','mode':a.mode,'request':pin(rr),'returncode':rc,'worker_started':started,'wall_timeout':timeout,'failure':failure,
  'worker_CPU_including_import_and_exit':cpu,'wall_seconds':elapsed,'max_rss_KiB':after.ru_maxrss,'hard_child_RLIMIT_CPU_seconds':c['CPU_seconds'],'subprocess_wall_timeout_seconds':c['wall_seconds'],
  'worker_result':None if raw is None else pin(raw),'successful_complete_process':okay,'attempt_count':1,'new_sampling_or_training':0}
 save(out/'PROCESS_COST.public.json',result);print(json.dumps(result),flush=True)
 if not okay:raise SystemExit(1)
if __name__=='__main__':main()
