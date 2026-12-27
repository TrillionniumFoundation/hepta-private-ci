"""Standard CPU source envelope. Builder prepends frozen payloads; no preexec_fn."""
import base64,datetime,hashlib,json,os,resource,signal,subprocess,sys,time,traceback
from pathlib import Path

def hepta_nullspace_one_fixed_system():
 started=time.monotonic();child=None
 receipt={'schema':'hepta.closed2241-exact-nullspace-colab-envelope.v1','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
  'source_execution_attempts':1,'worker_started':False,'worker_terminal':False,'both_proof_gates_passed':False,
  'witness_sha256':WITNESS_SHA,'worker_sha256':WORKER_SHA,'protocol_sha256':PROTOCOL_SHA,
  'scientific_wall_limit_seconds':60,'worker_cpu_hard_seconds':45,'worker_address_space_bytes':268435456,'worker_cores':1,
  'new_model_checkpoints':0,'new_models':0,'new_Actor':0,'new_DP':0,'automatic_retry':False}
 try:
  root=Path('/tmp/hepta-exact-nullspace-original50-v1-'+WITNESS_SHA[:16]);root.mkdir(mode=0o700,exist_ok=False)
  for name,encoded,digest in [('WITNESS.private.json.gz',WITNESS_B64,WITNESS_SHA),('solve_once.py',WORKER_B64,WORKER_SHA),('PROTOCOL_FROZEN.json',PROTOCOL_B64,PROTOCOL_SHA)]:
   data=base64.b64decode(encoded,validate=True)
   if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('embedded frozen payload SHA '+name)
   with (root/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
  cpus=sorted(os.sched_getaffinity(0))
  if not cpus:raise ValueError('no admitted CPU')
  cpu=cpus[0];env=os.environ.copy()
  for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[key]='1'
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
  command=[sys.executable,'-I','-S','-c',bootstrap,str(cpu),str(root/'solve_once.py'),str(root/'WITNESS.private.json.gz'),WITNESS_SHA,str(root/'PROTOCOL_FROZEN.json'),PROTOCOL_SHA]
  receipt.update(command=command,requested_cpu=cpu)
  if time.monotonic()-started>=60:raise TimeoutError('preparation consumed frozen wall budget')
  with (root/'worker.stdout').open('xb') as out,(root/'worker.stderr').open('xb') as err:
   child=subprocess.Popen(command,stdout=out,stderr=err,cwd=root,env=env,start_new_session=True)
   receipt['worker_started']=True
   try:receipt['worker_exit_code']=child.wait(timeout=max(0.001,60-(time.monotonic()-started)));receipt['wall_timeout']=False
   except subprocess.TimeoutExpired:
    os.killpg(child.pid,signal.SIGKILL);child.wait();receipt['worker_exit_code']=child.returncode;receipt['wall_timeout']=True
   receipt['worker_terminal']=True
  out=(root/'worker.stdout').read_bytes();err=(root/'worker.stderr').read_bytes()
  if len(out)>1048576 or len(err)>1048576:raise ValueError('bounded capture file extent')
  receipt.update(worker_stdout_bytes=len(out),worker_stdout_sha256=hashlib.sha256(out).hexdigest(),worker_stderr_bytes=len(err),worker_stderr_sha256=hashlib.sha256(err).hexdigest(),
   worker_stdout_base64=base64.b64encode(out).decode(),worker_stderr_base64=base64.b64encode(err).decode())
  events=[]
  for line in out.splitlines():events.append(json.loads(line))
  result=events[-1].get('result') if events and events[-1].get('event')=='RESULT' else None
  receipt['last_complete_worker_event']=events[-1].get('event') if events else None
  if result is not None:
   receipt.update(scientific_status=result['status'],scientific_counts=result['counts'],rank=result.get('rank'),
    ideal_real_head_infeasible_proved=result['ideal_real_head_infeasible_proved'],original_R4_F32_infeasible_reverified=result['original_R4_F32_infeasible_reverified'])
   receipt['both_proof_gates_passed']=receipt['worker_exit_code']==0 and not receipt['wall_timeout'] and result['ideal_real_head_infeasible_proved'] and result['original_R4_F32_infeasible_reverified']
  receipt['original_stdout_bytes_retained_exactly']=True
 except BaseException as error:
  if child is not None and child.poll() is None:os.killpg(child.pid,signal.SIGKILL);child.wait()
  receipt.update(error=repr(error),traceback=traceback.format_exc())
 receipt.update(wall_seconds=time.monotonic()-started,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 encoded=json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
 if len(encoded)>1048576:
  encoded=json.dumps({'schema':receipt['schema'],'status':'FAILED_CLOSED_COMPLETE_ENVELOPE_OUTPUT_CAP','receipt_bytes':len(encoded),'receipt_sha256':hashlib.sha256(encoded).hexdigest(),
   'worker_stdout_sha256':receipt.get('worker_stdout_sha256'),'worker_stderr_sha256':receipt.get('worker_stderr_sha256'),
   'both_proof_gates_passed':False,'no_retry':True,'original_capture_retained_in_cloud_work_directory':str(root)},sort_keys=True,separators=(',',':')).encode()
  receipt['both_proof_gates_passed']=False
 sys.stdout.buffer.write(encoded+b'\n');sys.stdout.buffer.flush()
 if not receipt['both_proof_gates_passed']:raise RuntimeError('one frozen nullspace attempt did not pass both fixed-scope proof gates; preserve without retry')

hepta_nullspace_one_fixed_system()
