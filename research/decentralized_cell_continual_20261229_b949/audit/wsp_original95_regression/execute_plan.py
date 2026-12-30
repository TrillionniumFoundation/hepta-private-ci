"""Execute the frozen original 95 controls; preserve outcomes without changing probes."""
from pathlib import Path
import datetime,hashlib,json,os,subprocess,sys,time

base=Path(__file__).resolve().parent
plan_path=base/'PRE_EXECUTION_PLAN.json'
plan=json.loads(plan_path.read_text())
result_path=base/'outputs/full95.current.results.json'
receipt_path=base/'outputs/EXECUTION_RECEIPT.json'
if result_path.exists() or receipt_path.exists():
    raise SystemExit('Refusing to overwrite a completed or partial run')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for item in plan['files']:
    if sha(base/'inputs'/item['path'])!=item['sha256']:
        raise SystemExit('Frozen input changed: '+item['path'])
env=dict(os.environ)
env.update(plan['execution_environment_overrides'])
started=datetime.datetime.now(datetime.timezone.utc).isoformat()
clock=time.perf_counter()
try:
    run=subprocess.run(plan['command_argv'],cwd=plan['working_directory'],env=env,
                       capture_output=True,text=True,timeout=30)
    code,stdout,stderr=run.returncode,run.stdout,run.stderr
except subprocess.TimeoutExpired as error:
    code=-1
    stdout=error.stdout or ''
    stderr=error.stderr or ''
    if isinstance(stdout,bytes):stdout=stdout.decode(errors='replace')
    if isinstance(stderr,bytes):stderr=stderr.decode(errors='replace')
    stderr+='\nExecution timed out after 30 seconds.\n'
elapsed=time.perf_counter()-clock
(base/'outputs/stdout.log').write_text(stdout)
(base/'outputs/stderr.log').write_text(stderr)
result=json.loads(result_path.read_text()) if result_path.exists() else None
case_identity=[{'case':c['case'],'expected':c['expected'],'expected_type':type(c['expected']).__name__}
               for c in result['cases']] if result else []
identity_matches=case_identity==plan['case_names_expectations']
unchanged=all(sha(base/'inputs'/item['path'])==item['sha256'] for item in plan['files'])
passed=(code==0 and result is not None and result['case_count']==95
        and result['matched_expectations']==95 and identity_matches and unchanged
        and all(c['matched_expectation'] for c in result['cases']))
receipt={'schema':'hepta.wsp.original95-regression-execution.v1',
'upstream_commit':plan['upstream_commit'],'started_utc':started,
'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
'elapsed_wall_seconds':elapsed,'command_argv':plan['command_argv'],
'working_directory':plan['working_directory'],
'execution_environment_overrides':plan['execution_environment_overrides'],
'plan_sha256':sha(plan_path),'execution_script_sha256':sha(Path(__file__)),
'process_exit_code':code,'passed':passed,
'case_count':result['case_count'] if result else None,
'matched_expectations':result['matched_expectations'] if result else None,
'original_case_names_and_typed_expectations_match':identity_matches,
'frozen_inputs_unchanged_after_run':unchanged,
'failures':[c for c in result['cases'] if not c['matched_expectation']] if result else ['No result file'],
'actual_market_rows':result['actual_market_rows'] if result else None,
'outputs':{name:{'bytes':(base/'outputs'/name).stat().st_size,'sha256':sha(base/'outputs'/name)}
           for name in ['full95.current.results.json','stdout.log','stderr.log'] if (base/'outputs'/name).exists()},
'scope':'Current-source regression of the unchanged historical 95 synthetic controls. No model execution, training, actual market data, upstream edits or scientific performance inference.'}
receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ['passed','case_count','matched_expectations','process_exit_code','elapsed_wall_seconds','original_case_names_and_typed_expectations_match','frozen_inputs_unchanged_after_run','actual_market_rows','failures']},indent=2))
raise SystemExit(0 if passed else 1)
