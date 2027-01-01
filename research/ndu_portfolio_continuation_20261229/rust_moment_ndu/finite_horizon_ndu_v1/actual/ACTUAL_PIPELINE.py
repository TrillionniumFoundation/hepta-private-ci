import ast,hashlib,json,os,platform,shutil,subprocess,sys,time,traceback
from pathlib import Path
payload=json.load(sys.stdin);spec=payload['spec']
root=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust');base=Path(spec['base']);repo=base/'repo';out=base/spec.get('gate_directory','gates_v1')
assert base.resolve().is_relative_to((root/'continuation-20261229').resolve())
out.mkdir(exist_ok=False)
def ident(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return {'bytes':path.stat().st_size,'sha256':h.hexdigest()}
fpath=repo/spec['freeze'];assert ident(fpath)['sha256']==spec['freeze_sha256']
freeze=json.loads(fpath.read_text())
helper=out/'RUN_STAGE.py';helper.write_text(payload['helper']);ast.parse(payload['helper'])
(out/'ACTUAL_PIPELINE.py').write_text(payload['pipeline'])
record={'schema':'hepta.bounded-rust-scientific-pipeline.v1','stage':spec.get('stage',freeze.get('stage','unspecified')),'started_unix':time.time(),'source_freeze':{'path':str(fpath),**ident(fpath)},'runner':ident(out/'ACTUAL_PIPELINE.py'),'stage_runner':ident(helper),'stages':[],'tests_repeated_after_fix':False,'prior_stationary_failed_qualification_changed':False,'execution_route':'authorized-isolated-ROG-native-candidate'}
def persist():
 (out/'FINAL_GATE_RECEIPT.json').write_text(json.dumps(record,indent=2)+'\n')
def phase(name,argv,timeout,science=False):
 request={**spec,'name':name,'argv':argv,'timeout':timeout,'science':science}
 (out/(name+'.request.json')).write_text(json.dumps(request,indent=2)+'\n')
 start=time.monotonic()
 process=subprocess.run(['/usr/bin/python3','-I','-S',str(helper)],input=json.dumps(request).encode(),capture_output=True,timeout=timeout+45)
 (out/(name+'-outer.stdout.log')).write_bytes(process.stdout);(out/(name+'-outer.stderr.log')).write_bytes(process.stderr)
 result={'name':name,'wrapper_exit_code':process.returncode,'elapsed_seconds':time.monotonic()-start}
 receipt=out/(name+'.receipt.json')
 if receipt.exists():
  data=json.loads(receipt.read_text());result.update({'receipt':ident(receipt),'child_exit_code':data['exit_code'],'source_changed':data['source_changed']})
 record['stages'].append(result);persist()
 print(json.dumps({'stage':name,**result}),flush=True)
 if process.returncode:raise RuntimeError('stage failed: '+name+'; preserved raw logs')
 assert receipt.exists() and data['exit_code']==0 and not data['source_changed']
try:
 target_root=Path(spec['cargo_target']);assert not target_root.exists(),'fresh candidate target already exists'
 (out/'TARGET_ADMISSION.json').write_text(json.dumps({'path':str(target_root),'existed_before_pipeline':False,'shared_target_reused':False},indent=2)+'\n')
 baseline=None
 if spec.get('stage',freeze.get('stage','unspecified'))=='range':
  matches=[]
  old=root/'continuation-20261229/rust_moment_ndu_candidate_v1'
  for path in old.glob('gates*/**/moment_ndu_probe'):
   if path.is_file() and ident(path)['sha256']=='a81bc77c1f72c05ac01591b032dd6b6ea0601515b05d78b74f9626d2285365e6':matches.append(path)
  assert matches,'exact retained scalar V1 executable not found'
  baseline=sorted(matches)[0]
  (out/'BASELINE_REFERENCE.json').write_text(json.dumps({'path':str(baseline),**ident(baseline)},indent=2)+'\n')
 versions={'python':sys.version,'python_executable':sys.executable,'platform':platform.platform()}
 env=dict(os.environ);env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
 for command in ('rustc','cargo','just'):
  p=subprocess.run(['/home/qian-qi/.cargo/bin/'+command,'--version'],cwd=repo/'codex-rs',env=env,capture_output=True,timeout=20)
  versions[command]={'exit_code':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace')}
 (out/'ENVIRONMENT.json').write_text(json.dumps(versions,indent=2)+'\n')
 phase('just-test',['/home/qian-qi/.cargo/bin/just','test','--locked','-p','codex-hepta-bellman-operator'],300)
 phase('just-fix',['/home/qian-qi/.cargo/bin/just','fix','-p','codex-hepta-bellman-operator'],300)
 target=freeze['probe_target']
 phase('build-probe',['/home/qian-qi/.cargo/bin/cargo','build','--locked','-p','codex-hepta-bellman-operator','--example',target,'-j','3'],240)
 original=Path(spec.get('cargo_target',str(root/'target')))/'debug/examples'/target;retained=out/'retained_binary';retained.mkdir(exist_ok=False);probe=retained/target;shutil.copy2(original,probe);assert ident(original)==ident(probe)
 (out/'BINARY_RETENTION_RECEIPT.json').write_text(json.dumps({'original_path':str(original),'private_retained_path':str(probe),**ident(probe)},indent=2)+'\n')
 qout=out/'qualification_v1';assert not qout.exists()
 if spec.get('use_frozen_qualification_argv'):
  argv=[str(probe) if word=='<separately-built-and-pinned-finite_moment_ndu_probe>' else str(qout) if word=='<new-output-directory>' else word for word in freeze['qualification_argv']]
  assert '<' not in ''.join(argv)
 else:
  argv=['/usr/bin/python3',str(repo/freeze['qualifier']),'--probe',str(probe)]
  if baseline is not None:argv+=['--baseline-probe',str(baseline)]
  if 'prior_stationary_artifacts' in freeze:
   prior=freeze['prior_stationary_artifacts'];argv+=['--inputs',prior['INPUTS.json']['path'],'--prior-output',prior['RUST_OUTPUT.tsv']['path']]
  argv+=['--output',str(qout)]
 phase('scientific-qualification',argv,spec['scientific_timeout'],True)
 reports={}
 for path in sorted(qout.iterdir()):
  if path.is_file():reports[path.name]=ident(path)
 primary=qout/('RANGE_QUALIFICATION.json' if spec.get('stage',freeze.get('stage','unspecified'))=='range' else 'QUALIFICATION.json')
 document=json.loads(primary.read_text());success_key=spec.get('success_key','passed' if spec.get('stage',freeze.get('stage','unspecified'))=='range' else 'all_passed');assert document.get(success_key) is True
 record['scientific_success_field']=success_key
 record.update({'all_passed':True,'scientific_reports':reports,'primary_report':{'path':str(primary),**ident(primary)},'finished_unix':time.time()})
 persist();print(json.dumps({'all_passed':True,'stage':spec.get('stage',freeze.get('stage','unspecified')),'primary_report':record['primary_report'],'receipt':str(out/'FINAL_GATE_RECEIPT.json')}),flush=True)
except BaseException as error:
 record.update({'all_passed':False,'error_type':type(error).__name__,'error':str(error),'finished_unix':time.time()});persist()
 (out/'exception.txt').write_text(traceback.format_exc())
 print(json.dumps({'all_passed':False,'error':str(error),'receipt':str(out/'FINAL_GATE_RECEIPT.json')}),flush=True)
 raise
