import hashlib,json,os,pathlib,stat,sys,zipfile
p=json.load(sys.stdin);os.umask(0o077)
stage=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
transport=stage/'execution/joint_state_public_transport_v2'
out=stage/'execution/joint_state_colab_actual_v2';out.mkdir(exist_ok=False)
review=out/'public_review';review.mkdir()
artifacts=out/'artifacts';artifacts.mkdir()
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as f:f.write(raw)
 return dict(path=str(path),**ident(raw))
def js(path,value):return write(path,(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
def load(path):return json.loads(path.read_bytes())
checks=[]
def check(name,condition):checks.append({'check':name,'passed':bool(condition)})
plan_raw=(transport/'routing/plan_tomas_v1/stdout.json').read_bytes()
execute_raw=(transport/'routing/execute_tomas_v1/stdout.json').read_bytes()
collect_raw=(transport/'routing/collect_tomas_v1/stdout.json').read_bytes()
plan=json.loads(plan_raw)['result'];execute=json.loads(execute_raw)['result'];collect=json.loads(collect_raw)['result']
expected_request='ndu-ca8ebade3ce1-joint-state-20261229-v2'
owner='hc-cd869c9345ee342b1fb63f9ea503e3e861aa6c59'
for name,r in [('plan',plan),('execute',execute),('collect',collect)]:
 assert r['request_id']==expected_request and r['account']=='tomas' and r['provider']=='colab',name
 assert r['provider_request_id']==owner and r['provision_key']==owner,name
 assert r['intent']['source_sha256']=='09f88dd186ea33ee20fde9cc7e346536efed6423c24bf7b6f54ebd92594552ed',name
check('collected',collect['state']=='COLLECTED')
check('owned_release_confirmed',collect['effects']['release']['status']=='confirmed' and collect['receipts']['release']['phase']=='released' and collect['receipts']['release']['key']==owner)
check('single_owned_allocation_kernel_execution_release',collect['receipts']['release']['runtime_submit_attempts']==1 and collect['receipts']['release']['kernel_submit_attempts']==1 and collect['receipts']['release']['release_submit_attempts']==1 and collect['receipts']['run']['submit_attempts']==1)
check('provider_stopped',collect['receipts']['observation']['cloud_execution_stopped'] is True)
assert collect['outputs']['missing_expected_artifacts']==[]
files=collect['outputs']['files'];assert {f['name'] for f in files}=={'bundle_receipt.json','joint_private_fixtures.zip','joint_public_results.zip'}
archive_ids={}
for row in files:
 raw=pathlib.Path(row['path']).read_bytes();actual=ident(raw)
 assert actual=={'bytes':row['bytes'],'sha256':row['sha256']},row['name']
 assert actual=={'bytes':collect['artifact_manifest'][row['name']]['size'],'sha256':collect['artifact_manifest'][row['name']]['sha256']},row['name']
 archive_ids[row['name']]=write(artifacts/row['name'],raw)
 assert len(raw)<=4*1024*1024
for name,row in collect['outputs']['logs'].items():
 assert row['complete'] is True
 raw=pathlib.Path(row['path']).read_bytes();assert ident(raw)=={'bytes':row['bytes'],'sha256':row['sha256']}
 write(review/'provider_logs'/(name+'.log'),raw)
bundle=load(artifacts/'bundle_receipt.json')
for name in ('joint_public_results.zip','joint_private_fixtures.zip'):
 assert {k:archive_ids[name][k] for k in ('bytes','sha256')}=={k:bundle['artifacts'][name][k] for k in ('bytes','sha256')}
assert bundle['artifacts']['joint_public_results.zip']['is_private'] is False and bundle['artifacts']['joint_private_fixtures.zip']['is_private'] is True
packet=load(transport/'PACKET.json');expected={r['path']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in packet['files']}
assert len(expected)==16
extras={'RUN_RECEIPT.json','SUPERVISOR_COMMAND.json','SUPERVISOR_RECEIPT.json','transport/TRANSPORT_DRIVER.py','results/QUALIFICATION.json','results/CASES.partial.jsonl','results/RESOURCE_LIMITS.json','logs/science.stdout.log','logs/science.stderr.log'}
allowed={'sources/'+n for n in expected}|extras
members={}
with zipfile.ZipFile(artifacts/'joint_public_results.zip') as z:
 assert z.testzip() is None
 names=z.namelist();assert len(names)==len(set(names)) and set(names)==allowed
 for i in z.infolist():
  rp=pathlib.PurePosixPath(i.filename);assert not rp.is_absolute() and '..' not in rp.parts and not i.is_dir()
  assert not stat.S_ISLNK(i.external_attr>>16)
  raw=z.read(i);members[i.filename]=write(review/i.filename,raw)
with zipfile.ZipFile(artifacts/'joint_private_fixtures.zip') as z:
 assert z.testzip() is None
 private_member_count=len(z.infolist())
for name,identity in expected.items():
 raw=(review/'sources'/name).read_bytes();assert ident(raw)==identity,name
assert ident((review/'transport/TRANSPORT_DRIVER.py').read_bytes())==ident((transport/'TRANSPORT_DRIVER.py').read_bytes())
freeze=load(review/'sources/joint_state_v1/SOURCE_FREEZE.json')
assert hashlib.sha256((review/'sources/joint_state_v1/SOURCE_FREEZE.json').read_bytes()).hexdigest()=='55affc12d9187ca9fd7dcf50fd244a17bf364b8d7ab267b76ecb4aa33a463978'
q=load(review/'results/QUALIFICATION.json');run=load(review/'RUN_RECEIPT.json');sup=load(review/'SUPERVISOR_RECEIPT.json');limits=load(review/'results/RESOURCE_LIMITS.json')
normal=['joint_success','second_member_budget','total_operation_limit','unavailable_second_action','complete_set_identity','aggregate_storage_netting','storage_rollback','stale_epoch','corrupt_later_member','frozen_membership','old_interfaces','failed_batch_retains_charges','close_requires_stopped','stopped_restore_and_close','wrong_later_binding','replay_and_acknowledge']
case_names=normal+['after_admit','mid_commit','after_commit','four_concurrent_rounds']
check('20_fixed_order_cases',q['case_count']==q['expected_cases']==20 and [r['case'] for r in q['cases']]==case_names)
check('all_20_scientific_records_pass',q['passed'] is True and all(r['passed'] for r in q['cases']))
partial=[json.loads(s) for s in (review/'results/CASES.partial.jsonl').read_text().splitlines()]
check('durable_partial_rows_equal_final',partial==q['cases'])
check('14_scientific_source_before_after_freeze',q['source_unchanged'] is True and q['source_before']==q['source_after']==freeze['files'])
check('16_transport_inputs_before_after',run['source_unchanged'] is True and run['source_before']==run['source_after']==expected)
check('transport_pass_and_exit0',run['passed'] is True and run['qualification_passed'] is True and run['scientific_exit_code']==0 and run['scientific_timeout'] is False)
check('process_tree_quiescent_before_artifacts',run['complete_tree_quiescent'] is True and run['artifacts_collected_after_confirmed_process_tree_quiescence'] is True and sup['complete_tree_quiescent'] is True and sup['passed'] is True)
check('one_affinity_as256m_actual',len(limits['cpu_affinity'])==1 and limits['rlimit_as']==[268435456,268435456] and q['resources']==limits and run['affinity']==limits['cpu_affinity'] and run['per_process_rlimit_as']==limits['rlimit_as'])
check('resource_deadlines',limits['main_internal_deadline_seconds']==50 and limits['child_wait_seconds']==10 and load(review/'SUPERVISOR_COMMAND.json')['deadline_seconds']==60)
check('no_model_native_training',q['model_calls']==q['native_calls']==q['training_updates']==run['model_calls']==run['training_updates']==0)
check('synthetic_process_not_powerloss_distributed',q['synthetic_state_fixtures'] is True and q['actual_process_crashes'] is True and q['power_loss_test'] is False and q['distributed_transaction'] is False)
crashes={}
for row,code in zip(q['cases'][16:19],[65,67,69]):
 d=row['details'];check(row['case']+'_actual_exit',d['child']['exit_code']==code)
 crashes[row['case']]={'pid':d['child']['pid'],'exit_code':d['child']['exit_code']}
mid=q['cases'][17]['details']['intermediate_visibility']
check('midtransaction_separate_reader_observes_old_pair',mid['reader_saw_both_old_snapshots'] is True and mid['first_write']['uncommitted_members_written']==1)
recovery=q['cases'][18]['details']['recovery']
check('new_pid_restore_with_no_manual_restore_reads',recovery['passed'] is True and recovery['pid']!=crashes['after_commit']['pid'] and recovery['manual_snapshot_restore_reads']==0 and recovery['post_restore_summary_reads_database_snapshots'] is True)
rounds=q['cases'][19]['details']['rounds']
check('four_pairs_race',len(rounds)==4 and q['cases'][19]['details']['actual_processes']==8)
for i,r in enumerate(rounds):
 check('race_'+str(i),r['round']==i and len(r['children'])==len(r['results'])==2 and all(c['exit_code']==0 for c in r['children']) and sum(x['won'] for x in r['results'])==sum(x['simulated_steps'] for x in r['results'])==1 and all(x['model_calls']==0 for x in r['results']))
check('artifact_bundle_reports_same_success',bundle['scientific_passed'] is True and bundle['complete_tree_quiescent'] is True)
tool_receipts={}
for name,raw in p['tool_receipts'].items():
 tool_receipts[name]=js(out/'tool_receipts'/name,raw)
phase_receipts={}
for phase in ('plan_tomas_v1','execute_tomas_v1','collect_tomas_v1'):
 for name in ('INVOCATION.json','CLI_RUNNER.py','stdout.json','stderr.log','RECEIPT.json'):
  raw=(transport/'routing'/phase/name).read_bytes()
  phase_receipts[phase+'/'+name]=write(out/'routing'/phase/name,raw)
write(out/'ARTIFACT_REVIEWER.py',sys.orig_argv[sys.orig_argv.index('-c')+1].encode())
report={'schema':'hepta.joint-owner-colab-artifact-review.v1','all_passed':all(c['passed'] for c in checks),'checks':checks,'request_id':expected_request,'adapter_job_id':collect['adapter_job_id'],'provider':'colab','account':'tomas','state':collect['state'],'lifecycle_complete':collect['receipts']['release']['phase']=='released','owner':owner,'artifacts':archive_ids,'public_member_count':len(members),'private_member_count':private_member_count,'private_fixtures_extracted':False,'source_inputs_verified':16,'scientific_case_count':q['case_count'],'scientific_elapsed_seconds':q['elapsed_seconds'],'supervised_scientific_seconds':run['scientific_seconds'],'transport_elapsed_through_archive_seconds':bundle['elapsed_until_final_receipt_seconds'],'max_rss_kib_scope':'qualification process only','max_rss_kib':q['max_rss_kib'],'resources':limits,'python':run['python'],'crash_exit_codes':crashes,'resume_pid':recovery['pid'],'race_rounds':len(rounds),'scientific_qualification':members['results/QUALIFICATION.json'],'run_receipt':members['RUN_RECEIPT.json'],'supervisor_receipt':members['SUPERVISOR_RECEIPT.json'],'phase_receipts':phase_receipts,'tool_receipts':tool_receipts,'no_scientific_rerun':True,'scope':'synthetic state fixtures and real OS exits; no HCSN tensor execution, power-loss test, distributed transaction, or semantic quality claim'}
report_id=js(out/'ARTIFACT_REVIEW.json',report)
final={'schema':'hepta.joint-owner-colab-final-execution.v1','request_id':expected_request,'source_sha256':collect['intent']['source_sha256'],'scientific_freeze_sha256':packet['scientific_freeze_sha256'],'resource_contract':collect['intent']['colab_resource_contract'],'provider_state':collect['state'],'owned_release_receipt':collect['receipts']['release'],'science_passed':report['all_passed'],'lifecycle_complete':report['lifecycle_complete'],'artifact_review':report_id,'artifacts':archive_ids,'source_and_result_identity_preserved':True,'provider_result_files_are_original':True}
final_id=js(out/'FINAL_EXECUTION_RECEIPT.json',final)
print(json.dumps({'all_passed':report['all_passed'],'root':str(out),'public_review':str(review),'artifact_review':report_id,'final_execution_receipt':final_id,'scientific_qualification':report['scientific_qualification'],'run_receipt':report['run_receipt'],'case_count':q['case_count'],'scientific_seconds':q['elapsed_seconds'],'supervised_seconds':run['scientific_seconds'],'driver_through_archives_seconds':bundle['elapsed_until_final_receipt_seconds'],'python':run['python'],'limits':limits,'crash_exit_codes':crashes,'resume_pid':recovery['pid'],'race_rounds':len(rounds),'lifecycle_complete':report['lifecycle_complete'],'checks':len(checks),'failures':[x for x in checks if not x['passed']]}),flush=True)
raise SystemExit(0 if report['all_passed'] else 1)
