"""Reconstruct retained read results only. Never import or rerun a test."""
from pathlib import Path,PurePosixPath
import base64,hashlib,json,os,zipfile

ROOT=Path(__file__).resolve().parent
EVIDENCE=ROOT/'functional_evidence'
BATCHES=EVIDENCE/'observation_batches'
REMOTE='/home/qian-qi/.hepta-colab-functional-wsp601614-20261220-v2/execution/'
OUT=EVIDENCE/'execution'
OUT.mkdir(mode=0o700)

def sha(data):return hashlib.sha256(data).hexdigest()
def load(path):return json.loads(path.read_bytes())
def value(raw):
 if raw.get('status')=='fulfilled':raw=raw['value']
 assert not raw.get('isError',False)
 return raw.get('structuredContent') or json.loads(next(c['text'] for c in raw['content'] if c['type']=='text'))
def write(path,body):
 path.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
 with path.open('xb') as stream:stream.write(body)
 assert path.read_bytes()==body
def save(path,data):write(path,(json.dumps(data,sort_keys=True,indent=2)+'\n').encode())

observed={}
def retain(remote,body,size,digest,version,source):
 assert remote.startswith(REMOTE)
 name=remote[len(REMOTE):];parts=name.split('/')
 assert name and all(x not in ('','.','..') for x in parts) and not PurePosixPath(name).is_absolute()
 assert '\\' not in name and '\x00' not in name and name not in observed
 assert len(body)==size and sha(body)==digest
 write(OUT/name,body)
 observed[name]={'path':name,'bytes':size,'sha256':digest,'remote_path':remote,
                 'remote_version':version,'observation_file':source.name,
                 'observation_sha256':sha(source.read_bytes())}

for source in [BATCHES/'CORE_1.json',BATCHES/'CORE_2.json',BATCHES/'CORE_3.json',*sorted(BATCHES.glob('fixture_text_*.json'))]:
 data=value(load(source));assert data['truncated'] is False
 for item in data['files']:
  assert item['eof'] is True
  retain(item['path'],item['text'].encode(),item['size'],item['sha256'],item['version'],source)
for source in sorted(BATCHES.glob('fixture_binary_*.json')):
 raw=load(source);data=value(raw['result'])
 body=base64.b64decode(data['data_base64'],validate=True)
 assert data['offset']==0 and data['eof'] is True and data['next_offset']==data['size']==len(body)
 assert data['path']==raw['file']['path']
 retain(data['path'],body,data['size'],data['chunk_sha256'],data['version'],source)
listing=load(BATCHES/'H_EXECUTION_LISTING.json')['value']['content'][0]['text']
expected={line.split('\t')[0] for line in listing.strip().split('\n')}
assert len(observed)==100 and set(observed)==expected

terminal=value(load(BATCHES/'H_PROCESS_TERMINAL.json'))
assert terminal['job_id']=='1a29460dc3f-d253-168' and terminal['state']=='succeeded'
assert terminal['exit_code']==0 and terminal['timed_out'] is False and terminal['automatic_retry'] is False
assert terminal['output_complete'] and terminal['output_durable']
streams=value(load(BATCHES/'H_PROCESS_STREAMS.json'))
for name in ['stdout','stderr']:
 row=streams[name];body=bytes.fromhex(row['bytes_hex'])
 assert row['offset']==0 and row['eof'] and row['next_offset']==row['size']==len(body)
 assert body==row['text'].encode()
 assert terminal['log_bytes'][name]['stored']==len(body) and terminal['log_truncated'][name] is False
 write(EVIDENCE/('controller_'+name+'.bin'),body)
receipt=load(OUT/'CONTINUATION_RECEIPT.json')
assert json.loads(streams['stdout']['text'])==receipt
assert receipt['all_six_qualified'] and receipt['children_launched']==2 and receipt['remaining_groups_not_launched']==[]
assert receipt['previous_two_tests_reexecuted']==receipt['scientific_executions']==receipt['live_SDK_account_registry_operations']==0
protocol=load(ROOT/'payload/source/continuation/PROTOCOL_FROZEN.json')
pins=load(ROOT/'payload/source/continuation/FROZEN_INPUTS.json')
assert receipt['python_binary_sha256']==protocol['resolved_interpreter']['sha256']
cases=[]
for group in ['group_a','group_b']:
 g=OUT/group;result=load(g/'TEST_RESULT.json');profile=load(g/'CHILD_PROFILE.json')
 group_receipt=load(g/'EXECUTION_RECEIPT.json')
 assert group_receipt==next(x for x in receipt['children'] if x['group']==group)
 assert group_receipt['child_returncode']==0 and group_receipt['timeout'] is False and group_receipt['launch_error'] is None
 assert group_receipt['source_pins_unchanged_after'] and group_receipt['qualified']
 for row in group_receipt['streams']:
  body=(g/row['name']).read_bytes();assert len(body)==row['bytes'] and sha(body)==row['sha256']
 assert json.loads((g/'stdout.bin').read_bytes())==result
 assert result['qualified'] and result['tests_run']==3 and result['errors']==result['failures']==result['skipped']==0
 assert result['loaded_forbidden_modules_after']==[] and result['source_pins_rechecked_after']
 assert not result['production_registry_installed'] and not result['HOME_changed']
 assert result['final_fixture']['complete_fixture_matches_initial_baseline']
 assert profile['source_pins']==pins and profile['isolated']==profile['no_site']==1
 assert profile['limits']=={'AS':[268435456,268435456],'CORE':[0,0],'CPU':[5,6],'FSIZE':[4194304,4194304],'NOFILE':[64,64]}
 assert profile['nice']>=15 and len(profile['affinity'])==1 and profile['python'].startswith('3.14.4 ')
 evidence=load(g/'ENTRY_OBSERVATIONS.json');assert len(evidence)==3
 for ordinal,name in enumerate(protocol['groups'][group],1):
  started=load(g/'cases'/('%02d_STARTED.json'%ordinal));done=load(g/'cases'/('%02d_COMPLETED.json'%ordinal))
  assert started['method']==done['method']==name and started['group']==done['group']==group
  assert done['outcome']=='OK' and done['source_test_body_unchanged'] is True
  assert started['original_test_source_sha256']==protocol['original_test_source_sha256']
  assert started['previous_run_status']==('STARTED_UNKNOWN' if group=='group_a' and ordinal==1 else 'NOT_STARTED')
  assert len(done['evidence'])==1 and done['evidence'][0] in evidence
  cases.append({'group':group,'ordinal':ordinal,'method':name,'outcome':'OK',
   'started':observed[group+'/cases/%02d_STARTED.json'%ordinal],
   'completed':observed[group+'/cases/%02d_COMPLETED.json'%ordinal],
   'CPU_seconds':done['CPU_seconds'],'wall_seconds':done['wall_seconds'],
   'previous_invocation_status':started['previous_run_status']})
 fixture=Path(result['final_fixture']['fixture_root']).relative_to(Path(REMOTE))
 for release,local in [('base','base_job_source'),('control','control_source')]:
  actual=OUT/fixture/'releases'/release
  original=ROOT/'payload/source/original'/local
  assert {p.name for p in actual.iterdir()}=={p.name for p in original.glob('*.py')}
  for source in original.glob('*.py'):assert (actual/source.name).read_bytes()==source.read_bytes()
assert len(cases)==6 and len({x['method'] for x in cases})==6
assert not {x['method'] for x in cases}&set(protocol['prior_completed_excluded'])

check={'schema':'wsp-rog-six-original-evidence-independent-byte-check-v2',
 'status':'SIX_ORIGINAL_CASES_QUALIFIED','verification_scope':'retained-original-byte-reconstruction-and-field-comparison; no test-body execution',
 'job_id':'1a29460dc3f-d253-168','execution_regular_files_recovered':len(observed),
 'execution_bytes_recovered':sum(x['bytes'] for x in observed.values()),
 'all_native_read_size_sha_checked':True,'all_six_started_completed_pairs_checked':True,
 'all_46_fixture_source_files_equal_originals':True,'original_test_source_sha256':protocol['original_test_source_sha256'],
 'old_two_completed_cases_reexecuted':0,'old15_and7_reexecuted':0,
 'old_failures_and_bootstrap_unknown_preserved':True,'registry_installed':False,
 'actual_python':receipt['python'],'actual_binary_sha256':receipt['python_binary_sha256'],
 'aggregate_child_CPU_seconds':receipt['aggregate_child_CPU_seconds'],
 'aggregate_Popen_wall_seconds':receipt['aggregate_Popen_wall_seconds'],
 'controller_CPU_seconds_after_limits':receipt['controller_CPU_seconds_after_limits'],
 'cases':cases,'files':[observed[k] for k in sorted(observed)],
 'scientific_executions':0,'functional_test_reexecutions_by_verifier':0}
save(EVIDENCE/'VERIFICATION_RESULT.json',check)
print(json.dumps({k:check[k] for k in ['status','execution_regular_files_recovered','execution_bytes_recovered','all_six_started_completed_pairs_checked','aggregate_child_CPU_seconds','aggregate_Popen_wall_seconds']},sort_keys=True))
