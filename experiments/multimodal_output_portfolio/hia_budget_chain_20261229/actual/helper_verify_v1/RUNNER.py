import hashlib,json,os,resource,subprocess,sys,time,traceback
from pathlib import Path
cfg=json.load(sys.stdin)
base=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
source=base/'hia_budget_chain_20261229'
root=base/'execution/hia_budget_chain_actual_v2'
root.mkdir(parents=True,exist_ok=True)
record=root/'helper_verify_v1';record.mkdir(exist_ok=False)
(record/'RUNNER.py').write_text(cfg['runner_source'])
inputs=base/'execution/ndu_budget_rounding_actual_rog_v1/results'
def ident(p):
 data=p.read_bytes();return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
receipt=dict(schema='hepta.hia-budget-chain.helper-run.v1',phase='verify',source_freeze_sha256='6d94b9da1a98bca1577e5a8ea49c7b7ba53157f85bf31c7a4a486e4d58e7c752',native_executed=False,completed=False,exit_code=None,timed_out=False,timeout_seconds=10)
start=time.perf_counter()
try:
 assert ident(source/'SOURCE_FREEZE.json')['sha256']==receipt['source_freeze_sha256']
 frozen=json.loads((source/'SOURCE_FREEZE.json').read_text())
 checked={str(source/n):ident(source/n) for n in frozen['files']}
 assert all(checked[str(source/n)]==v for n,v in frozen['files'].items())
 for n,s in frozen['fixed_inputs'].items():
  checked[str(inputs/n)]=ident(inputs/n);assert checked[str(inputs/n)]['sha256']==s
 checked[str(source/'SOURCE_FREEZE.json')]=ident(source/'SOURCE_FREEZE.json')
 command=['/usr/bin/python3','-I','-S',str(source/'chain.py'),'verify','--workload',str(inputs/'HIA_WORKLOAD.json'),'--case-map',str(inputs/'HIA_CASE_MAP.json'),'--output',str(root/'chain'),'--early-measurement',str(root/'early_provider/MEASUREMENT.json'),'--early-reference',str(root/'early_provider/MEASUREMENT_ARTIFACT.json'),'--early-context',str(root/'early_provider/CONTEXT_RESPONSE.json')]
 for n,h in {'MEASUREMENT.json':'595038a2c982aa03f517eafaba9c0e4963e058f4f6165825c44c40fd75993195','MEASUREMENT_ARTIFACT.json':'9743e87041f02763054f253d44bc032c2537a083a6080fee9b60c66c6934df32','CONTEXT_RESPONSE.json':'061413b9044aced55656de71e757dffca46a6c7ee684ff00f8b5f6ba5bb0bb03'}.items():
  p=root/'early_provider'/n;checked[str(p)]=ident(p);assert checked[str(p)]['sha256']==h
 late_review_path=root/'late_provider/ARTIFACT_REVIEW.json'
 checked[str(late_review_path)]=ident(late_review_path)
 assert checked[str(late_review_path)]['sha256']==cfg['late_review_sha256']
 late_review=json.loads(late_review_path.read_text());assert late_review['all_exact'] is True
 for flag,n in [('measurement','MEASUREMENT.json'),('reference','MEASUREMENT_ARTIFACT.json'),('context','CONTEXT_RESPONSE.json')]:
  p=root/'late_provider'/n;checked[str(p)]=ident(p);assert checked[str(p)]==late_review['files'][n]
  command.extend(['--late-'+flag,str(p)])
 for n in ('EARLY_WORKLOAD.json','EARLY_PLAN.json','LATE_WORKLOAD.json','DERIVATION.json'):
  checked[str(root/'chain'/n)]=ident(root/'chain'/n)
 checked[str(root/'helper_derive_v2/RUN_RECEIPT.json')]=ident(root/'helper_derive_v2/RUN_RECEIPT.json')
 assert checked[str(root/'helper_derive_v2/RUN_RECEIPT.json')]['sha256']=='9aee12fb66c9d7027d1d445ded195f707babe005548c9e6f50de930d394e5fc9'
 env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
 cpu=min(os.sched_getaffinity(0))
 def constrain():
  os.sched_setaffinity(0,{cpu});resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
  save(record/'RESOURCE_LIMITS.json',dict(cpu_affinity=sorted(os.sched_getaffinity(0)),address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)),threads=1))
 receipt.update(command=command,inputs=checked)
 try:
  child=subprocess.run(command,env=env,capture_output=True,timeout=10,check=False,preexec_fn=constrain)
  out,err=child.stdout,child.stderr;receipt['exit_code']=child.returncode
 except subprocess.TimeoutExpired as error:
  out,err=error.stdout or b'',error.stderr or b'';receipt['timed_out']=True
 (record/'STDOUT.txt').write_bytes(out);(record/'STDERR.txt').write_bytes(err)
 receipt['source_and_inputs_unchanged']=all(ident(Path(n))==v for n,v in checked.items())
 receipt['output_files']={str(p.relative_to(root)):ident(p) for p in (root/'chain').glob('*') if p.is_file()} if (root/'chain').exists() else {}
 limits=json.loads((record/'RESOURCE_LIMITS.json').read_text())
 receipt['actual_resource_limits']=limits
 receipt['resource_gate_passed']=(len(limits['cpu_affinity'])==1 and limits['address_space_limit']==[134217728,134217728] and limits['threads']==1)
 receipt['previous_derive']=dict(job_id='1a2c18dab5d-49c7-15124',receipt_sha256='2c27d7880d179cf4bcc5953421c5f272a167624bdb5351968722a09028384527',reason='transcribed context hash had one extra 4; stopped before child; corrected from original ARTIFACT_REVIEW and independent actual bytes',original_review_sha256='a1611139b933e215750ecdbcd8343e1819755b0e198fb4ce1b3595e7820fec56')
 receipt['qualified_prepare']=dict(job_id='1a2c1759e6e-49c7-14dad',receipt_sha256='a2627de9300300505cc23ccef0e40095d56e70ba72614dff5c7d552f00bb5f62')
 receipt['qualified_derive']=dict(job_id='1a2c18eb02c-49c7-15160',receipt_sha256='9aee12fb66c9d7027d1d445ded195f707babe005548c9e6f50de930d394e5fc9')
 receipt['cost_ledger_scope']='Provider full_cost_ledger is service cumulative history; only issued artifact references are retained for this experiment, not interpreted as complete experiment cost.'
 receipt['completed']=receipt['exit_code']==0 and receipt['source_and_inputs_unchanged'] and receipt['resource_gate_passed']
except Exception as error:
 receipt.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
finally:
 receipt.update(elapsed_seconds=time.perf_counter()-start,child_peak_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
 save(record/'RUN_RECEIPT.json',receipt)
print(json.dumps(dict(receipt=receipt,receipt_identity=ident(record/'RUN_RECEIPT.json'))),flush=True)
sys.exit(0 if receipt['completed'] else 1)
