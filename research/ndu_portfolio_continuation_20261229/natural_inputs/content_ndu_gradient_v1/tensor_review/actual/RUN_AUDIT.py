import hashlib,json,os,pathlib,resource,signal,subprocess,sys,time,traceback
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
S=C/'content_ndu_gradient_actual_review_source_v1'
W=C/'execution/content_ndu_gradient_actual_rog_v1/content_gradient_work'
O=C/'execution/content_ndu_gradient_tensor_audit_v1';REPORT=O/'results'
PY='/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python'
assert not O.exists();O.mkdir()
def ident(p):
 b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def put(name,v):
 with (O/name).open('x') as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
(O/'RUN_AUDIT.py').write_text(sys.stdin.read())
receipt=dict(schema='hepta.content-gradient-readonly-tensor-audit-run.v1',passed=False,reader_attempts=0,new_model_calls=0,new_backward_calls=0,new_root_solver_calls=0,automatic_retry=False)
start=time.monotonic();process=None;code=None;timed_out=False;cleanup={}
try:
 freeze=S/'SOURCE_FREEZE_V1.json';assert ident(freeze)['sha256']=='fe24a84672049d7c90f92c6cf3fffc2fe24fe6490e973616ac40920672594da7'
 doc=json.loads(freeze.read_bytes());before={}
 for row in doc['files']:
  path=S/row['path'];actual=ident(path);assert actual=={k:row[k] for k in ('bytes','sha256')};before[row['path']]=actual
 for rel,row in doc['original_pins'].items():assert ident(W/rel)==row
 argv=[PY,'-B',str(S/'audit_actual.py'),'--root',str(W),'--output',str(REPORT),'--source-freeze-sha256',ident(freeze)['sha256']]
 put('INVOCATION.json',dict(argv=argv,cwd=str(S),source_freeze=dict(path=str(freeze),**ident(freeze)),h_memory_request_bytes=2147483648,h_cpu_quota_percent=100,h_timeout_seconds=90,reader_timeout_seconds=60,actual_source_files=before))
 put('READING_SCOPE.json',dict(six_prior_external_artifacts='Only original before/after association is checked by the frozen audit; this execution does not claim to reopen all six external prerequisite files.',private_tensor_payloads='Read in place with torch.load(weights_only=True, map_location=cpu); no tensor/raw payload is copied to public reports.',no_scientific_reexecution=True))
 def limits():
  os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});resource.setrlimit(resource.RLIMIT_AS,(17179869184,17179869184))
  data=dict(actual_affinity=sorted(os.sched_getaffinity(0)),actual_per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),threads_environment={k:os.environ.get(k) for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},aggregate_observation_scope='This audit job only; not retroactive evidence for the original scientific run.')
  try:
   rel=next(x.split(':',2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
   cg=pathlib.Path('/sys/fs/cgroup')/rel.lstrip('/')
   data['cgroup']=dict(path=rel,memory_max=(cg/'memory.max').read_text().strip(),cpu_max=(cg/'cpu.max').read_text().strip(),self_pid_in_membership=str(os.getpid()) in (cg/'cgroup.procs').read_text().split())
  except BaseException as e:data['cgroup_observation_error']=str(e)
  raw=(json.dumps(data,indent=2,sort_keys=True)+'\n').encode();fd=os.open(str(O/'RESOURCES.json'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  try:os.write(fd,raw)
  finally:os.close(fd)
 env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
 with (O/'stdout.log').open('xb') as so,(O/'stderr.log').open('xb') as se:
  process=subprocess.Popen(argv,cwd=S,env=env,stdout=so,stderr=se,start_new_session=True,preexec_fn=limits);receipt['reader_attempts']=1
  try:code=process.wait(timeout=60)
  except subprocess.TimeoutExpired:timed_out=True;code=124
  finally:
   try:os.killpg(process.pid,signal.SIGKILL);cleanup['signal_sent']=True
   except ProcessLookupError:cleanup['signal_sent']=False
   cleanup['leader_exit_code']=process.wait(timeout=5)
   cgrel=next(x.split(':',2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
   cg=pathlib.Path('/sys/fs/cgroup')/cgrel.lstrip('/')/'cgroup.procs'
   live=[]
   for pid in cg.read_text().split():
    try:raw=(pathlib.Path('/proc')/pid/'stat').read_text()
    except (FileNotFoundError,ProcessLookupError):continue
    parts=raw[raw.rfind(')')+2:].split()
    if int(parts[2])==process.pid and parts[0]!='Z':live.append(int(pid))
   assert not live,live
   cleanup.update(owned_pgid=process.pid,live_descendants_after=live,completed_before_artifact_reads=True)
 after={name:ident(S/name) for name in before};assert after==before
 report_path=REPORT/'REVIEW.json'
 report=json.loads(report_path.read_bytes()) if report_path.exists() else None
 receipt.update(passed=code==0 and not timed_out and report is not None and report.get('passed') is True,exit_code=code,timed_out=timed_out,elapsed_seconds=time.monotonic()-start,source_before=before,source_after=after,source_unchanged=before==after,cleanup=cleanup,report=dict(path=str(report_path),**ident(report_path)) if report else None,checks=report.get('checks') if report else None,stdout=ident(O/'stdout.log'),stderr=ident(O/'stderr.log'),peak_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
 if not receipt['passed']:raise RuntimeError('Readonly audit failed; original report and logs retained.')
except BaseException as e:
 receipt.update(error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),exit_code=code,timed_out=timed_out,cleanup=cleanup)
 raise
finally:
 receipt['outer_elapsed_seconds']=time.monotonic()-start;put('RUN_RECEIPT.json',receipt)
 print(json.dumps({k:receipt.get(k) for k in ('passed','exit_code','checks','elapsed_seconds','outer_elapsed_seconds','report','error')}|{'run_receipt':dict(path=str(O/'RUN_RECEIPT.json'),**ident(O/'RUN_RECEIPT.json'))},sort_keys=True))
