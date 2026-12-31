"""One frozen cold-table qualification; no scientific retry."""
import hashlib,json,subprocess,sys,time,traceback
from pathlib import Path
def identity(path):
 digest=hashlib.sha256()
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''):digest.update(block)
 return dict(bytes=path.stat().st_size,sha256=digest.hexdigest())
def write_json(path,value):
 with path.open('x') as stream:
  json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
directory=Path(__file__).resolve().parent
assert len(sys.argv)==3 and sys.argv[1]=='--runner-freeze-sha256'
freeze_path=directory/'RUNNER_FREEZE_V2.json'
assert identity(freeze_path)['sha256']==sys.argv[2]
freeze=json.loads(freeze_path.read_text())
expected={row['path']:{key:row[key] for key in ('bytes','sha256')} for row in freeze['files']}
assert len(expected)==len(freeze['files'])
before={name:identity(Path(name)) for name in expected};assert before==expected
spec=json.loads((directory/'RUN_CONFIG_V1.json').read_text())
out=Path(spec['base'])/spec['gate_directory'];out.mkdir(mode=0o700,exist_ok=False)
started=time.monotonic()
record=dict(schema='hepta.cold-table-scientific-pipeline.v1',passed=False,science_started=False,
 automatic_scientific_retries=0,runner_freeze=dict(path=str(freeze_path),**identity(freeze_path)),
 configured_resources=dict(scientific_tree_seconds=240,cpu_affinity_count=1,address_space_bytes=536870912,
 requested_H_memory_max=536870912,requested_H_cpu_quota_percent=100,H_outer_seconds=330),
 errors=[],artifact_collection_permitted=False)
write_json(out/'RUN_CONFIG_V1.json',spec)
write_json(out/'RUNNER_FREEZE_V1.json',freeze)
try:
 helper_started=time.monotonic()
 with (out/'supervisor.stdout.log').open('xb') as helper_stdout,(out/'supervisor.stderr.log').open('xb') as helper_stderr:
  record['science_started']=None
  record['science_launch_state']='UNKNOWN_AFTER_HELPER_LAUNCH_ATTEMPT'
  process=subprocess.run(['/usr/bin/python3','-I','-S',str(directory/'RUN_STAGE.py')],
   input=json.dumps(spec).encode(),stdout=helper_stdout,stderr=helper_stderr,timeout=285)
 record.update(helper_exit_code=process.returncode,supervision_and_identity_seconds=time.monotonic()-helper_started)
 receipt=out/(spec['name']+'.receipt.json')
 if receipt.is_file():
  result=json.loads(receipt.read_text());cleanup=result['owned_group_cleanup']
  record['stage_receipt']=dict(path=str(receipt),**identity(receipt))
  record['science_started']=True
  record['science_launch_state']='CONFIRMED_BY_STAGE_RECEIPT'
  record['cleanup']=cleanup
  clean=(cleanup.get('echild') is True and cleanup.get('live_descendants_after')==[]
   and cleanup.get('performed_before_artifact_reads') is True)
  record['artifact_collection_permitted']=clean
  if clean:
   qualification=out/'qualification_v1/QUALIFICATION.json'
   if qualification.is_file():
    q=json.loads(qualification.read_text())
    keys=('passed','execution_complete','native_launches_attempted','valid_cases','malformed_cases',
     'exact_policies','decimal_policies','wall_seconds','native_wall_seconds','host_phases',
     'source_and_binary_unchanged','prior_inputs_unchanged','sealed_raw_unchanged')
    summary={key:q.get(key) for key in keys}
    record['qualification']=dict(path=str(qualification),**identity(qualification),summary=summary)
    counts=[q.get(key) for key in ('native_launches_attempted','valid_cases','malformed_cases',
     'exact_policies','decimal_policies')]
    record['passed']=(process.returncode==0 and result['exit_code']==0 and not result['timed_out']
     and not result['source_changed'] and not result['prior_input_changed']
     and q.get('passed') is True and q.get('execution_complete') is True and counts==[72,48,24,85,106])
   after={name:identity(Path(name)) for name in expected}
   record['transport_unchanged']=after==before
   record['passed']=record['passed'] and after==before
   rows=[]
   for path in sorted(out.rglob('*')):
    if path.is_symlink():raise ValueError('symlink in scientific results')
    if path.is_file():rows.append(dict(path=str(path.relative_to(out)),**identity(path)))
   write_json(out/'ARTIFACT_MANIFEST.json',dict(schema='hepta.cold-table-original-artifacts.v1',
    files=rows,scientific_reruns=0,owned_tree_quiescent_before_reads=True))
   record['artifact_manifest']=dict(path=str(out/'ARTIFACT_MANIFEST.json'),**identity(out/'ARTIFACT_MANIFEST.json'))
except BaseException as error:
 record.update(passed=False)
 record['errors'].append(dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
finally:
 record['complete_pipeline_seconds_before_receipt']=time.monotonic()-started
 write_json(out/'FINAL_SCIENCE_RECEIPT.json',record)
print(json.dumps(dict(passed=record['passed'],receipt=str(out/'FINAL_SCIENCE_RECEIPT.json'),
 receipt_identity=identity(out/'FINAL_SCIENCE_RECEIPT.json'),
 qualification=record.get('qualification'))),flush=True)
raise SystemExit(0 if record['passed'] else 1)
