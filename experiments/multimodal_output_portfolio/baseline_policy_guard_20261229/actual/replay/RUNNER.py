import hashlib,json,os,resource,subprocess,sys,time,traceback
from pathlib import Path
cfg=json.load(sys.stdin)
base=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
source=base/'baseline_policy_guard_source_v1'
root=base/'execution/baseline_policy_guard_replay_v1';root.mkdir(exist_ok=False)
(root/'RUNNER.py').write_text(cfg['runner_source'])
repo=root/'science_repo';package=repo/'baseline_policy_guard_v1';package.mkdir(parents=True)
def identity(p):
 data=p.read_bytes();return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def write(p,value):p.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
receipt=dict(schema='hepta.baseline-guard.actual-run.v1',phase='stationary-replay',
 completed=False,training_steps=0,natural_model_calls=0,exit_code=None,timed_out=False,timeout_seconds=15,
 source_freeze_sha256='5de2c0e70341f800aee563be61ee669b16e9f11c1efbc552bac03c04b4859760')
started=time.perf_counter()
try:
 assert identity(source/'SOURCE_FREEZE.json')['sha256']==receipt['source_freeze_sha256']
 frozen=json.loads((source/'SOURCE_FREEZE.json').read_text())
 checked={}
 for name,expected in frozen['files'].items():
  expected={key:expected[key] for key in ('bytes','sha256')}
  assert identity(source/name)==expected
  (package/name).write_bytes((source/name).read_bytes())
  assert identity(package/name)==expected
  checked[str(source/name)]=expected;checked[str(package/name)]=expected
 for name in ('SOURCE_FREEZE.json',):
  (package/name).write_bytes((source/name).read_bytes())
  checked[str(source/name)]=identity(source/name);checked[str(package/name)]=identity(package/name)
 replay_inputs=cfg['replay_inputs'];manifest_path=Path(replay_inputs['path'])
 assert identity(manifest_path)=={k:replay_inputs[k] for k in ('bytes','sha256')}
 manifest=json.loads(manifest_path.read_text())
 checked[str(manifest_path)]=identity(manifest_path)
 for name,expected in manifest['files'].items():
  p=Path(replay_inputs['stage5_root'])/name;assert identity(p)==expected;checked[str(p)]=expected
 for path,expected in manifest['qualification_receipts'].items():
  assert identity(Path(path))==expected;checked[path]=expected
 p=Path(replay_inputs['stage5_freeze'])
 assert identity(p)['sha256']=='497db097dd2d9dfce12fcaafebeb8a933a9ec025ec7726dcb4df017fe4342c95'
 checked[str(p)]=identity(p)
 entry="import runpy,sys\nsys.path.insert(0,sys.argv[1])\nsys.argv=['baseline_policy_guard_v1.replay','--stage5-root',sys.argv[2],'--stage5-freeze',sys.argv[3],'--input-manifest',sys.argv[4],'--output',sys.argv[5]]\nrunpy.run_module('baseline_policy_guard_v1.replay',run_name='__main__')\n"
 (root/'ENTRY.py').write_text(entry)
 command=['/usr/bin/python3','-I','-S','-B','-c',entry,str(repo),replay_inputs['stage5_root'],replay_inputs['stage5_freeze'],str(manifest_path),str(root/'results')]
 cpu=min(os.sched_getaffinity(0))
 def constrain():
  os.sched_setaffinity(0,{cpu});resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
  write(root/'RESOURCE_LIMITS.json',dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
   address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)),thread_environment_limit=1))
 env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
 receipt.update(command=command,input_files=checked)
 try:
  child=subprocess.run(command,env=env,capture_output=True,timeout=15,check=False,preexec_fn=constrain)
  out,err=child.stdout,child.stderr;receipt['exit_code']=child.returncode
 except subprocess.TimeoutExpired as error:
  out,err=error.stdout or b'',error.stderr or b'';receipt['timed_out']=True
 (root/'STDOUT.txt').write_bytes(out);(root/'STDERR.txt').write_bytes(err)
 receipt['source_and_inputs_unchanged']=all(identity(Path(path))==expected for path,expected in checked.items())
 limits=json.loads((root/'RESOURCE_LIMITS.json').read_text());receipt['actual_resource_limits']=limits
 receipt['resource_gate_passed']=len(limits['cpu_affinity'])==1 and limits['address_space_limit']==[268435456,268435456] and limits['thread_environment_limit']==1
 result_path=root/'results/REPLAY_QUALIFICATION.json'
 if result_path.is_file():
  result=json.loads(result_path.read_text())
  receipt['qualification']=dict(all_passed=result['all_passed'],case_count=result['case_count'],
   failed_cases=[dict(model_id=row['model_id'],case=row['case']) for row in result['comparisons'] if not row['passed']],elapsed_seconds=result['elapsed_seconds'],replaced_states=result['replaced_states'],cases_without_replacement=result['cases_without_replacement'])
  receipt['result_identity']=identity(result_path)
 receipt['completed']=(receipt['exit_code']==0 and receipt['resource_gate_passed'] and receipt['source_and_inputs_unchanged']
  and receipt.get('qualification',{}).get('all_passed') is True and receipt['qualification']['case_count']==54)
except Exception as error:
 receipt.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
finally:
 receipt.update(elapsed_seconds=time.perf_counter()-started,child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
 write(root/'RUN_RECEIPT.json',receipt)
print(json.dumps(dict(receipt=receipt,receipt_identity=identity(root/'RUN_RECEIPT.json'))),flush=True)
sys.exit(0 if receipt['completed'] else 1)
