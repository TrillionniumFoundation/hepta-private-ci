"""Same one rational system, local fallback envelope; no cloud/scientific retry."""
from pathlib import Path
import datetime,fractions,hashlib,json,os,platform,resource,shutil,signal,subprocess,sys,time,traceback

START=time.monotonic();CPU=time.process_time();ROOT=Path(__file__).resolve().parent
def need(ok,text):
 if not ok:raise ValueError(text)
def sha(b):return hashlib.sha256(b).hexdigest()
def put(path,obj):
 b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def pin(row):
 p=Path(row['path']);need(p.is_file() and not p.is_symlink(),'regular pinned file '+str(p))
 b=p.read_bytes();need(len(b)==row['bytes'] and sha(b)==row['sha256'],'pin '+str(p));return b
def main():
 need(len(sys.argv)==3,'envelope path/hash');eraw=Path(sys.argv[1]).read_bytes();need(sha(eraw)==sys.argv[2],'envelope SHA')
 E=json.loads(eraw);need(E['schema']=='hepta.closed2241-exact-nullspace-local-envelope.v1','envelope schema')
 need(E['execution_authorization_required_from_root'],'explicit review contract')
 need(Path(sys.executable)==Path(E['profile_expected']['python_executable']),'exact pinned launch executable')
 need(shutil.disk_usage(ROOT).free>=E['minimum_free_bytes'],'frozen small-job disk reserve before launch intent')
 for row in E['pins'].values():pin(row)
 expected=E['profile_expected']
 need(sha(Path(sys.executable).read_bytes())==expected['python_executable_sha256'] and
      sha(Path(fractions.__file__).read_bytes())==expected['fractions_source_sha256'] and
      sys.version==expected['python_version'] and platform.platform()==expected['platform'] and
      platform.python_implementation()==expected['implementation'],'frozen actual local integer runtime')
 need(sys.flags.isolated==sys.flags.no_site==1,'isolated parent/no site')
 cpus=sorted(os.sched_getaffinity(0));need(cpus==expected['available_CPU_affinity'],'original CPU admission set')
 cpu=cpus[0];need(resource.getrlimit(resource.RLIMIT_CPU)[1] in (-1,resource.RLIM_INFINITY) or resource.getrlimit(resource.RLIMIT_CPU)[1]>=45,'child may inherit hard45')
 out=ROOT/'local_execution';out.mkdir(mode=0o700,exist_ok=False)
 intent={'schema':'hepta.closed2241-exact-nullspace-local-once-intent.v1','envelope_sha256':sha(eraw),'protocol_sha256':E['pins']['protocol']['sha256'],
  'worker_sha256':E['pins']['worker']['sha256'],'witness_sha256':E['pins']['witness']['sha256'],
  'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':os.getpid(),'selected_CPU':cpu,'scientific_worker_not_yet_started':True,'no_retry':True}
 put(out/'LAUNCH_INTENT.json',intent)
 child=None;receipt={**intent,'worker_started':False,'worker_terminal':False,'both_proof_gates_passed':False}
 try:
  env=os.environ.copy()
  for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
  env['PYTHONDONTWRITEBYTECODE']='1'
  bootstrap="""import os,resource,runpy,sys
cpu=int(sys.argv[1]);worker=sys.argv[2];witness=sys.argv[3];wsha=sys.argv[4];protocol=sys.argv[5];psha=sys.argv[6]
os.sched_setaffinity(0,{cpu})
resource.setrlimit(resource.RLIMIT_CPU,(45,45))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
sys.argv=[worker,witness,wsha,protocol,psha]
runpy.run_path(worker,run_name='__main__')
"""
  command=[expected['python_executable'],'-I','-S','-c',bootstrap,str(cpu),E['pins']['worker']['path'],E['pins']['witness']['path'],E['pins']['witness']['sha256'],E['pins']['protocol']['path'],E['pins']['protocol']['sha256']]
  receipt['command']=command
  need(time.monotonic()-START<60,'preparation within original deadline')
  with (out/'worker.stdout').open('xb') as so,(out/'worker.stderr').open('xb') as se:
   child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=so,stderr=se,cwd=out,env=env,start_new_session=True)
   receipt['worker_started']=True
   # Applied only after fork/exec; the child does not inherit the parent's lower hard CPU limit.
   resource.setrlimit(resource.RLIMIT_CPU,(10,10))
   try:receipt['worker_exit_code']=child.wait(timeout=max(0.001,60-(time.monotonic()-START)));receipt['wall_timeout']=False
   except subprocess.TimeoutExpired:
    os.killpg(child.pid,signal.SIGKILL);child.wait();receipt['worker_exit_code']=child.returncode;receipt['wall_timeout']=True
   receipt['worker_terminal']=True
  so=(out/'worker.stdout').read_bytes();se=(out/'worker.stderr').read_bytes()
  need(len(so)<=1048576 and len(se)<=1048576,'bounded original output files')
  receipt['captures']={'stdout':{'bytes':len(so),'sha256':sha(so)},'stderr':{'bytes':len(se),'sha256':sha(se)}}
  events=[json.loads(line) for line in so.splitlines()]
  receipt['last_complete_event']=events[-1].get('event') if events else None
  observed=next((v['profile'] for v in events if v.get('event')=='PROFILE_BEFORE'),None)
  if observed is not None:
   need(observed['executable']==expected['python_executable'] and observed['executable_sha256']==expected['python_executable_sha256'] and
        observed['python_version']==expected['python_version'] and observed['fractions_source_sha256']==expected['fractions_source_sha256'] and
        observed['cpu_affinity']==[cpu] and observed['rlimit_cpu']==[45,45] and observed['rlimit_as']==[268435456,268435456] and
        observed['rlimit_fsize']==[1048576,1048576] and observed['isolated']==observed['no_site']==1,'actual child profile/limits')
  result=events[-1]['result'] if events and events[-1].get('event')=='RESULT' else None
  if result is not None:
   put(out/'RESULT.json',result);receipt.update(scientific_status=result['status'],counts=result['counts'],rank=result.get('rank'),
    ideal_real_head_infeasible_proved=result['ideal_real_head_infeasible_proved'],original_R4_F32_infeasible_reverified=result['original_R4_F32_infeasible_reverified'])
   receipt['both_proof_gates_passed']=receipt['worker_exit_code']==0 and not receipt['wall_timeout'] and result['ideal_real_head_infeasible_proved'] and result['original_R4_F32_infeasible_reverified']
  for row in E['pins'].values():pin(row)
 except BaseException as error:
  if child is not None and child.poll() is None:os.killpg(child.pid,signal.SIGKILL);child.wait()
  receipt.update(error=repr(error),traceback=traceback.format_exc(),both_proof_gates_passed=False)
 receipt.update(wall_seconds=time.monotonic()-START,parent_CPU_seconds=time.process_time()-CPU,
  completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),automatic_scientific_retry=False,
  worker_deadline_includes_preparation_and_wait=True,parent_collection_may_extend_beyond_worker_deadline=True)
 put(out/'EXECUTION_RECEIPT.json',receipt)
 print(json.dumps(receipt,sort_keys=True,separators=(',',':')),flush=True)
 return 0 if receipt['both_proof_gates_passed'] else 1
if __name__=='__main__':raise SystemExit(main())
