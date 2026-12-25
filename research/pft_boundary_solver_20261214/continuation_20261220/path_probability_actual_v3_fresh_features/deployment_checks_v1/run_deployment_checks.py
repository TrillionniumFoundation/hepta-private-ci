from pathlib import Path
import sys,json,subprocess,os,time,datetime,hashlib,importlib.metadata,re
r=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-actual-v3-fresh-execution-v1')
s=r/'repo/research/pft_boundary_solver_20261214/continuation_20261220/path_probability_actual_v3_fresh_features'
c='e398b3b60d008d7ec281a48577fdc805ed896707'
p=json.loads((s/'PROTOCOL.json').read_text())
f=json.loads((s/'SOURCE_FREEZE.json').read_text())
h=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
assert h(s/'SOURCE_FREEZE.json')=='9ce711d8cd7f2f2a43486d9767d23c9cb8709c5112846bd753e276cfcc3b2ccb'
assert all(h(s/n)==v for n,v in f['files'].items())
v={k:importlib.metadata.version(k) for k in ['numpy','scipy','torch','transformers','threadpoolctl']}
assert all(v[k]==p['runtime'][k] for k in ['numpy','scipy','torch','transformers']) and v['threadpoolctl']=='3.6.0'
o=r/'deployment_checks_v1';o.mkdir()
e=os.environ.copy();e.update(p['environment_overrides']);e['PYTHONDONTWRITEBYTECODE']='1'
report={'schema':'pft.actual-v3-deployment-checks.v1','source_commit':c,'source_freeze_sha256':h(s/'SOURCE_FREEZE.json'),'python':sys.version,'packages':v,'checks':[],'complete':False,'actual_model_runs':0,'registered_npz_members_opened':0,'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'reason':'Fresh V3 source and lifecycle require all 19 mock and 11 integration checks once in the selected ROG environment.'}
plan=[('preflight','execute_registered.py',['--model',sys.argv[1],'--case-id','case_01','--source-commit',c,'--check-only'],None),('inherited_mocks','test_actual_runner.py',[],19),('fresh_integration','test_fresh_design_integration.py',[],11)]
try:
 for n,file,extra,count in plan:
  argv=[sys.executable,'-u','-B',str(s/file)]+extra;t=time.monotonic()
  x=subprocess.run(argv,env=e,cwd=s,timeout=60,capture_output=True)
  (o/(n+'.stdout.log')).write_bytes(x.stdout);(o/(n+'.stderr.log')).write_bytes(x.stderr)
  rec={'name':n,'argv':argv,'returncode':x.returncode,'wall_seconds':time.monotonic()-t,'stdout_sha256':h(o/(n+'.stdout.log')),'stderr_sha256':h(o/(n+'.stderr.log'))}
  if count is None:
   rec['preflight']=json.loads(x.stdout);ok=rec['preflight']['registered_bytes_verified'] is True and rec['preflight']['source_freeze_sha256']==report['source_freeze_sha256'] and rec['preflight']['source_commit']==c and rec['preflight']['actual_npz_reads']==0 and rec['preflight']['actual_model_runs']==0
  else:
   m=re.search(rb'Ran (\d+) tests? in ',x.stderr);rec['expected_tests']=count;rec['tests_run']=int(m.group(1)) if m else None;ok=rec['tests_run']==count and x.stderr.rstrip().endswith(b'OK')
  rec['passed']=x.returncode==0 and ok;report['checks'].append(rec);print(json.dumps(rec),flush=True)
  assert rec['passed'],n
 assert all(h(s/n)==v for n,v in f['files'].items())
 report['complete']=True;report['sources_unchanged']=True
except BaseException as error:report['error']=repr(error);raise
finally:
 report['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 (o/'DEPLOYMENT_TEST_RECEIPT.json').write_text(json.dumps(report,indent=2)+'\n')
