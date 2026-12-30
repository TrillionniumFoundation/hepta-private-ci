import hashlib,json,pathlib,shutil,stat,sys,zipfile
BASE=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
BUILD=BASE/'execution/durable_state_transport_v1'
OUT=BASE/'execution/durable_state_colab_actual_v1';OUT.mkdir(exist_ok=False)
PUB=OUT/'public_review';PUB.mkdir()
PRIV=OUT/'private_artifacts';PRIV.mkdir(mode=0o700)
def identity(data):return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def load(path):return json.loads(path.read_bytes())
def put(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as stream:stream.write(data)
def write(path,value):put(path,(json.dumps(value,indent=2,sort_keys=True)+'\n').encode())
request='ndu-ca8ebade3ce1-durable-20261229-v1'
plan=load(BUILD/'routing/plan_sunfo_v1/stdout.json')['result']
executed=load(BUILD/'routing/execute_sunfo_v1/stdout.json')['result']
collected=load(BUILD/'routing/collect_sunfo_v1/stdout.json')['result']
assert all(x['request_id']==request for x in [plan,executed,collected])
assert executed['outcome']['compute_succeeded'] is True
assert plan['intent']['source_sha256']=='3952df304d489cd852eb740f81b868628a3cdd3137d232c6709d7182e52c8d69'
assert plan['intent']['colab_resource_profile']=='public-ml-600s-work1g-art32m-v1'
archive_refs={}
for row in collected['outputs']['files']:
 raw=pathlib.Path(row['path']).read_bytes();assert identity(raw)=={'bytes':row['bytes'],'sha256':row['sha256']}
 name=row['name'];dest=(PRIV if name=='durable_private_fixtures.zip' else OUT/'artifacts')/name
 put(dest,raw)
 if name=='durable_private_fixtures.zip':dest.chmod(0o600)
 archive_refs[name]={'retained_path':str(dest),**identity(raw)}
public_zip=OUT/'artifacts/durable_public_results.zip'
source_root=BASE/'durable_state_v1/source'
expected={'RUN_RECEIPT.json','logs/science.stderr.log','logs/science.stdout.log','results/CASES.partial.jsonl','results/QUALIFICATION.json'}
expected.update('source/durable_state_v1/'+x for x in ['DURABLE_PROTOCOL_ZH.md','SOURCE_FREEZE.json','SOURCE_REVIEW.json','__init__.py','budget_types.py','durable_owner.py','qualification_helpers.py','qualify_durable.py','shared_budget.py'])
members={}
with zipfile.ZipFile(public_zip) as z:
 assert z.testzip() is None
 assert len(z.infolist())==len(expected) and set(z.namelist())==expected
 for item in z.infolist():
  rel=pathlib.PurePosixPath(item.filename)
  assert not rel.is_absolute() and '..' not in rel.parts
  assert not stat.S_ISLNK(item.external_attr>>16)
  raw=z.read(item);members[item.filename]=identity(raw);put(PUB/rel,raw)
  if item.filename.startswith('source/'):
   assert raw==(source_root/str(rel.relative_to('source'))).read_bytes()
with zipfile.ZipFile(PRIV/'durable_private_fixtures.zip') as z:
 assert z.testzip() is None
 private_members=len(z.infolist())
freeze=load(PUB/'source/durable_state_v1/SOURCE_FREEZE.json')
assert members['source/durable_state_v1/SOURCE_FREEZE.json']['sha256']=='0c42ccc620e3146ee9ae16e51ce0b7dd426ec458c906d4888ac08d2cf57e7d2c'
for name,ident in freeze['files'].items():assert members['source/durable_state_v1/'+name]==ident
q=load(PUB/'results/QUALIFICATION.json');run=load(PUB/'RUN_RECEIPT.json')
partial=[json.loads(line) for line in (PUB/'results/CASES.partial.jsonl').read_text().splitlines()]
assert q['passed'] is True and q['case_count']==17 and len(q['cases'])==17
assert all(case['passed'] is True for case in q['cases'])
assert len(partial)==17 and [x['name'] for x in partial]==[x['name'] for x in q['cases']]
assert all(x['passed'] is True for x in partial)
assert q['actual_neural_model_calls']==0 and q['training_steps']==0
assert q['crash_children']==3 and q['fresh_recovery_children']==1 and q['concurrent_children']==8
assert q['source_bytes_unchanged'] is True
assert run['execution_passed'] is True and run['scientific_exit_code']==0 and run['timed_out'] is False
assert run['rlimit_as']==[268435456,268435456] and len(run['cpu_affinity'])==1
assert run['source_bundle_sha256']==plan['intent']['source_sha256'] and run['source_bytes_unchanged'] is True
for phase in ['plan_sunfo_v1','execute_sunfo_v1','collect_sunfo_v1']:
 for name in ['INVOCATION.json','RECEIPT.json','stdout.json','stderr.log','CLI_RUNNER.py']:
  put(OUT/'routing'/phase/name,(BUILD/'routing'/phase/name).read_bytes())
for key,row in collected['outputs']['logs'].items():
 raw=pathlib.Path(row['path']).read_bytes();assert identity(raw)=={'bytes':row['bytes'],'sha256':row['sha256']}
 put(PUB/'provider_logs'/(key+'.log'),raw)
summary={'schema':'hepta.durable-state.colab-artifact-review.v1','all_passed':True,'request_id':request,'provider':'colab','account':'sunfo','scientific_case_count':17,'all_case_passed':True,'actual_neural_model_calls':0,'training_steps':0,'crash_children':3,'fresh_recovery_children':1,'concurrent_children':8,'scientific_seconds':run['scientific_seconds'],'transport_elapsed_before_archive_seconds':run['elapsed_before_archiving_seconds'],'resources':{'cpu_affinity':run['cpu_affinity'],'per_process_rlimit_as':run['rlimit_as'],'child_peak_rss_kib':run['child_peak_rss_kib'],'provider_contract':plan['intent']['colab_resource_contract'],'aggregate_cgroup_claimed':False},'source_files_exact':9,'public_zip_members':len(members),'private_fixture_members_crc_checked':private_members,'private_fixture_bytes_extracted':False,'archives':archive_refs,'qualification':members['results/QUALIFICATION.json'],'run_receipt':members['RUN_RECEIPT.json'],'source_freeze':members['source/durable_state_v1/SOURCE_FREEZE.json'],'case_names':[x['name'] for x in q['cases']],'initial_collection_state':collected['state'],'initial_release_blocker':collected.get('release_blocker'),'scope':'Opaque synthetic state / SQLite / outbox / child-process failure qualification; no neural model, training, power-failure, or physical external delivery guarantee.'}
write(OUT/'ARTIFACT_REVIEW.json',summary);write(OUT/'PUBLIC_MEMBER_IDENTITIES.json',members)
put(OUT/'ARTIFACT_REVIEWER.py',sys.orig_argv[sys.orig_argv.index('-c')+1].encode())
print(json.dumps({'review_root':str(OUT),'review_identity':identity((OUT/'ARTIFACT_REVIEW.json').read_bytes()),'qualification':summary['qualification'],'run_receipt':summary['run_receipt'],'all_passed':True,'case_count':17,'science_seconds':run['scientific_seconds'],'initial_collection_state':collected['state']}))
