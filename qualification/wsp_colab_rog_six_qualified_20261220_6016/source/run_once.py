"""SOURCE ONLY: two fixed children for six previously unfinished test methods.

Never repeats the two completed methods, never retries a child, stops after
the first unsuccessful child. No science/provider/registry operation exists.
"""
import sys
sys.stderr.write('ROG_SIX_CONTROLLER_ENTRY_BEFORE_STDLIB\n');sys.stderr.flush()
assert sys.version_info[:3]==(3,14,4), 'pinned_python_version_changed'
from pathlib import Path
import hashlib,json,os,resource,subprocess,sys,time

ROOT=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/source/continuation')
OUT=Path('/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/execution')
GROUPS=('group_a','group_b')

SOURCE=ROOT.parent
INTERPRETER=Path('/usr/bin/python3.14')
INTERPRETER_SHA256='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
assert Path(sys.executable).resolve()==INTERPRETER
assert hashlib.sha256(INTERPRETER.read_bytes()).hexdigest()==INTERPRETER_SHA256
for kind,value in ((resource.RLIMIT_CPU,(3,6)),(resource.RLIMIT_AS,(268435456,268435456)),
 (resource.RLIMIT_FSIZE,(8388608,8388608)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
 resource.setrlimit(kind,value)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
controller_CPU_at_entry=time.process_time()
sys.stderr.write('ROG_SIX_CONTROLLER_IDENTITY_LIMITS_READY\n');sys.stderr.flush()

def sha(data):return hashlib.sha256(data).hexdigest()
def save(path,value):
 with path.open('x') as stream:
  json.dump(value,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(fd)
 finally:os.close(fd)

pins=json.loads((ROOT/'FROZEN_INPUTS.json').read_bytes())
def verify_pins():
 for row in pins:
  body=Path(row['path']).read_bytes()
  assert len(body)==row['bytes'] and sha(body)==row['sha256']
verify_pins()
sys.stderr.write('ROG_SIX_CONTROLLER_SOURCE_PINS_VERIFIED\n');sys.stderr.flush()
prior=json.loads((ROOT/'PREVIOUS_RUN_BINDING.json').read_bytes())
old=json.loads(Path(prior['receipt_path']).read_bytes())
assert old['child_returncode']==-9 and old['timeout'] is True
assert sha(Path(prior['receipt_path']).read_bytes())==prior['receipt_sha256']
assert sha(Path(prior['stderr_path']).read_bytes())==prior['stderr_sha256']
OUT.mkdir(mode=0o700)
save(OUT/'CONTINUATION_CLAIM.json',{
 'schema':'wsp-colab-full-entry-rog-venue-continuation-claim-v2','previous_run':prior,
 'venue':'rog','python_binary_sha256':INTERPRETER_SHA256,
 'prior_six_continuation_receipt':str(SOURCE/'history/PRIOR_SIX_CONTINUATION_RECEIPT.json'),
 'bootstrap_unknown_reconciliation':str(SOURCE/'history/BOOTSTRAP_RECONCILIATION.json'),
 'controller_CPU_soft_hard_seconds':[3,6],
 'aggregate_controller_and_children_CPU_soft_hard_seconds':[13,18],
 'durable_remote_supervisor_wall_seconds':40,
 'original_eight_test_run_remains_partial':True,'max_new_functional_invocations':6,
 'previously_completed_cases_reexecuted':0,'max_children':2,
 'per_child_CPU_seconds':[5,6],'per_child_wall_seconds':15,
 'aggregate_requested_CPU_soft_seconds':10,'aggregate_requested_CPU_hard_seconds':12,
 'aggregate_requested_child_wall_seconds':30,'per_child_AS_bytes':268435456,
 'source_pins':pins,'automatic_retry':False,'stop_after_first_unsuccessful_child':True,
 'scientific_executions':0,'live_account_provider_registry_operations':0})

def limits():
 for kind,value in ((resource.RLIMIT_CPU,(5,6)),(resource.RLIMIT_AS,(268435456,268435456)),
   (resource.RLIMIT_FSIZE,(4194304,4194304)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
  resource.setrlimit(kind,value)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))

receipts=[];all_qualified=True;begin=time.monotonic()
for group in GROUPS:
 target=OUT/group;target.mkdir(mode=0o700)
 for name in ('tmp','fixtures','cases'):(target/name).mkdir(mode=0o700)
 verify_pins()
 argv=[sys.executable,'-I','-S','-u',str(ROOT/'child.py'),group]
 env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'LANG':'C.UTF-8',
      'TMPDIR':str(target/'tmp'),'HEPTA_STAGE_TEST_FIXTURE_PARENT':str(target/'fixtures')}
 if 'HOME' in os.environ:env['HOME']=os.environ['HOME']
 save(target/'PARENT_LAUNCH_STARTED.json',{'group':group,'argv':argv,
     'new_functional_continuation':True,'previous_run_receipt_sha256':prior['receipt_sha256']})
 before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic()
 timeout=False;launch_error=None;returncode=None;process=None
 with (target/'stdout.bin').open('xb') as stdout,(target/'stderr.bin').open('xb') as stderr:
  try:
   process=subprocess.Popen(argv,cwd=target,env=env,stdin=subprocess.DEVNULL,
       stdout=stdout,stderr=stderr,preexec_fn=limits)
   save(target/'CHILD_PID.json',{'pid':process.pid,'group':group,
       'Popen_returned_after_seconds':time.monotonic()-started,
       'original_per_child_wall_seconds':15})
   sys.stderr.write('ROG_SIX_CHILD_PID_SAVED '+group+' '+str(process.pid)+'\n');sys.stderr.flush()
   remaining=max(0.0,15-(time.monotonic()-started))
   try:returncode=process.wait(timeout=remaining)
   except subprocess.TimeoutExpired:
    timeout=True;process.kill();returncode=process.wait()
  except Exception as exc:
   launch_error=type(exc).__name__
   if process is not None:
    if process.poll() is None:process.kill()
    returncode=process.wait()
 after=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.monotonic()-started
 unchanged=True
 try:verify_pins()
 except BaseException:unchanged=False
 qualified=False;result_error=None
 if returncode==0 and not timeout and launch_error is None and unchanged:
  try:
   raw=(target/'TEST_RESULT.json').read_bytes();assert len(raw)<=65536
   result=json.loads(raw)
   assert result['group']==group and result['qualified'] is True and result['tests_run']==3
   assert result['failures']==result['errors']==result['skipped']==0
   for number in (1,2,3):
    start=json.loads((target/'cases'/('%02d_STARTED.json'%number)).read_bytes())
    done=json.loads((target/'cases'/('%02d_COMPLETED.json'%number)).read_bytes())
    assert start['group']==done['group']==group and start['method']==done['method']
    assert done['outcome']=='OK' and done['source_test_body_unchanged'] is True
   qualified=True
  except Exception as exc:result_error=type(exc).__name__
 streams=[]
 for name in ('stdout.bin','stderr.bin'):
  body=(target/name).read_bytes();streams.append({'name':name,'bytes':len(body),'sha256':sha(body)})
 receipt={'group':group,'argv':argv,'child_returncode':returncode,'timeout':timeout,
  'launch_error':launch_error,'Popen_wall_seconds':wall,
  'child_user_CPU_seconds':after.ru_utime-before.ru_utime,
  'child_system_CPU_seconds':after.ru_stime-before.ru_stime,
  'source_pins_unchanged_after':unchanged,'qualified':qualified,'result_error':result_error,
  'streams':streams,'automatic_retry':False,'scientific_executions':0}
 save(target/'EXECUTION_RECEIPT.json',receipt);receipts.append(receipt)
 if not qualified:
  all_qualified=False
  break
answer={'schema':'wsp-colab-full-entry-rog-venue-continuation-receipt-v2','children':receipts,
 'venue':'rog','python':sys.version,'python_binary_sha256':INTERPRETER_SHA256,
 'controller_CPU_seconds_after_limits':time.process_time()-controller_CPU_at_entry,
 'first_continuation_and_bootstrap_history_preserved':True,
 'children_launched':len(receipts),'max_children':2,'all_six_qualified':all_qualified and len(receipts)==2,
 'remaining_groups_not_launched':[name for name in GROUPS if name not in {x['group'] for x in receipts}],
 'aggregate_child_CPU_seconds':sum(x['child_user_CPU_seconds']+x['child_system_CPU_seconds'] for x in receipts),
 'aggregate_Popen_wall_seconds':sum(x['Popen_wall_seconds'] for x in receipts),
 'controller_elapsed_wall_seconds':time.monotonic()-begin,
 'old_eight_test_run_status_unchanged':True,'previous_two_tests_reexecuted':0,
 'scientific_executions':0,'live_SDK_account_registry_operations':0,'automatic_retry':False}
save(OUT/'CONTINUATION_RECEIPT.json',answer)
print(json.dumps(answer,sort_keys=True))
raise SystemExit(0 if answer['all_six_qualified'] else 1)
