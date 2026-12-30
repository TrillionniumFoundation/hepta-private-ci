import hashlib,json,os,pathlib,re,resource,signal,subprocess,sys,time,traceback
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
S=C/'hcsn_run_cpu_failure_evidence_source_v1';O=C/'execution/hcsn_run_cpu_failure_fixture_v1'
assert not O.exists();O.mkdir();(O/'tmp').mkdir()
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(name,obj):
 with (O/name).open('x') as f:json.dump(obj,f,sort_keys=True,indent=2);f.write('\n')
wrapper=sys.stdin.read();(O/'EXECUTION_WRAPPER.py').write_text(wrapper)
candidate_path=S/'SOURCE_CANDIDATE_V1.json';candidate=json.loads(candidate_path.read_bytes())
assert ident(candidate_path)['sha256'].startswith('009e269b')
before={}
for row in candidate['files']:
 p=pathlib.Path(row['path']);assert p.resolve().is_relative_to(S.resolve())
 actual=ident(p);assert actual=={k:row[k] for k in ('bytes','sha256')},str(p)
 before[str(p)]=actual
assert ident(S/'candidate/run_cpu.py')=={'bytes':9176,'sha256':'0432f6a12e070219bf42f56504ed99c9d5855d3d00b93d0212a259ff3c041dae'}
assert ident(S/'test_run_cpu_failures.py')=={'bytes':13554,'sha256':'694d976b5672cbb7b3f402845feb3563012fe7bdff583364c2f24caa350f4df0'}
command=['/usr/bin/python3','-I','-S','-B',str(S/'test_run_cpu_failures.py'),'--candidate',str(S/'candidate/run_cpu.py')]
assert command==candidate['fixture_command'];assert candidate['mechanical_identity_checks']['fixture_test_method_count']==17
put('INVOCATION.json',{'argv':command,'candidate':{'path':str(candidate_path),**ident(candidate_path)},'requested_cpu_count':1,'requested_h_memory_max_bytes':134217728,'requested_h_timeout_seconds':30,'fixture_child_timeout_seconds':25,'scientific_entrypoints_executed':0})
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
put('RESOURCES.json',{'actual_affinity':sorted(os.sched_getaffinity(0)),'actual_per_process_rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),'h_memory_request_is_not_an_independent_aggregate_observation':True,'python':sys.version})
start=time.monotonic();timed=False;cleanup={};code=None
try:
 with (O/'stdout.log').open('xb') as so,(O/'stderr.log').open('xb') as se:
  p=subprocess.Popen(command,cwd=S,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','TMPDIR':str(O/'tmp')},stdout=so,stderr=se,start_new_session=True)
  try:code=p.wait(timeout=25)
  except subprocess.TimeoutExpired:timed=True;code=124
  finally:
   try:os.killpg(p.pid,signal.SIGKILL);cleanup['signal_sent']=True
   except ProcessLookupError:cleanup['signal_sent']=False
   cleanup['leader_exit_code']=p.wait(timeout=3)
   relative=next(x.split(':',2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
   cg=pathlib.Path('/sys/fs/cgroup')/relative.lstrip('/')/'cgroup.procs'
   live=[]
   for pid in cg.read_text().split():
    try:raw=(pathlib.Path('/proc')/pid/'stat').read_text()
    except (FileNotFoundError,ProcessLookupError):continue
    fields=raw[raw.rfind(')')+2:].split()
    if int(fields[2])==p.pid and fields[0]!='Z':live.append(int(pid))
   assert not live,live
   cleanup.update(owned_pgid=p.pid,live_descendants_after=live,completed_before_artifact_reads=True)
 after={path:ident(pathlib.Path(path)) for path in before};assert before==after
 err=(O/'stderr.log').read_text(errors='replace')
 observed={m.group(1):m.group(2) for m in re.finditer(r'^(test_\w+)\s+\([^\n]*\)\s+\.\.\.\s+(\w+)\s*$',err,re.M)}
 expected=candidate['mechanical_identity_checks']['fixture_test_methods']
 passed=code==0 and not timed and set(observed)==set(expected) and all(v=='ok' for v in observed.values()) and 'Ran 17 tests' in err and '\nOK\n' in err
 result={'schema':'hepta.hcsn-run-cpu.failure-fixture-result.v1','passed':passed,'fixture_count':17,'observed_test_methods':observed,'exit_code':code,'timed_out':timed,'elapsed_seconds':time.monotonic()-start,'source_before':before,'source_after':after,'sources_unchanged':before==after,'command':command,'resources':json.loads((O/'RESOURCES.json').read_text()),'cleanup':cleanup,'peak_child_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'scientific_entrypoints_executed':0,'model_calls':0,'native_calls':0,'torch_modules_are_only_fixture_stubs':True,'stdout':ident(O/'stdout.log'),'stderr':ident(O/'stderr.log'),'source_candidate':ident(candidate_path)}
 put('RESULT.json',result);print(json.dumps({'passed':passed,'fixture_count':17,'exit_code':code,'elapsed_seconds':result['elapsed_seconds'],'result':{'path':str(O/'RESULT.json'),**ident(O/'RESULT.json')},'stdout':result['stdout'],'stderr':result['stderr'],'scientific_entrypoints_executed':0},sort_keys=True))
 if not passed:raise SystemExit(code or 90)
except BaseException as e:
 put('OUTER_FAILURE.json',{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'child_exit_code':code,'timed_out':timed,'cleanup':cleanup})
 raise
