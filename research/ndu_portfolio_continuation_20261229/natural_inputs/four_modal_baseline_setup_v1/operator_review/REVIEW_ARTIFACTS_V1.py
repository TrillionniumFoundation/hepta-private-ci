import base64,hashlib,json,os,pathlib,stat,sys,zipfile,zlib
payload=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
A=C/'execution/four_modal_baseline_setup_actual_rog_v1';W=A/'four_modal_baseline_setup_work'
B=C/'execution/four_modal_baseline_setup_bundle_v1';os.umask(0o077)
def idb(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def fid(p):return {'path':str(p),**idb(p.read_bytes())}
def write(p,b):
 p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,o):write(p,(json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())
write(A/'REVIEW_ARTIFACTS_V1.py',payload['review_source'].encode())
assert payload['status']['state']=='succeeded' and payload['status']['exit_code']==0 and payload['status']['output_complete']
assert payload['start']['job']['id']=='1a2c39fde97-49c7-1a083'
records=A/'operator_records_v1';records.mkdir(mode=0o700)
for n,k in [('AUTHORITATIVE_START.json','start'),('AUTHORITATIVE_STATUS.json','status')]:js(records/n,payload[k])
write(records/'process.stdout.log',payload['stdout'].encode());write(records/'process.stderr.log',payload['stderr'].encode())
assert idb((B/'source.py').read_bytes())=={'bytes':333796,'sha256':'794eaa7884704808ad3febea7fd38ca21969837fec37dad68c6bdd6670c6233c'}
packet=json.loads((B/'PACKET.json').read_bytes());runfreeze=json.loads((B/'RUN_FREEZE_V1.json').read_bytes())
assert idb((B/'RUN_FREEZE_V1.json').read_bytes())=={'bytes':24925,'sha256':'e80ec26df574301c196108ba65b146e6bc44fdd0b4a856dd43c4fbdcdcbaa3b1'}
run=json.loads((W/'RUN_RECEIPT.json').read_bytes());outer=json.loads((W/'artifacts/four_modal_baseline_setup_artifact_manifest.json').read_bytes())
assert outer['passed'] and run['scientific_exit_code']==0 and not run['scientific_timeout']
assert run['process_tree_quiescent_before_artifact_io'] and run['supervision']['complete_tree_quiescent']
assert run['sources_unchanged'] and run['inputs_unchanged'] and run['prerequisites_unchanged']
assert run['inherited_per_process_rlimit_as']==[2147483648,2147483648] and len(run['affinity']) in (1,2)
for k in ['whole_tree_memory_enforcement','whole_tree_memory_after']:
 assert run[k]['memory_max_bytes']==2147483648 and run[k]['driver_present_in_cgroup']
assert len(packet['sources'])==96 and len(packet['private_inputs'])==15 and len(packet['prerequisite_inputs'])==14
review=A/'public_review';review.mkdir(mode=0o700)
archives=[];expected_sources={}
for name,row in packet['sources'].items():
 raw=zlib.decompress(base64.b85decode(row['compressed_b85']));assert idb(raw)==row['identity']
 assert (W/'science_repo'/name).read_bytes()==raw
 expected_sources['sources/'+name]=row['identity']
expected=set(expected_sources)|{'logs/'+x for x in ['qualify.stdout.log','qualify.stderr.log','supervisor.stdout.log','supervisor.stderr.log']}|{'SUPERVISOR_COMMAND.json','SUPERVISOR_RECEIPT.json','TREE_MEMORY_ENFORCEMENT.json','RUN_RECEIPT.json'}
expected|={'results/'+x for x in packet['public_result_paths'] if (W/'results'/x).is_file()}
for group in outer['groups']:
 orig=group['original_private_archive'];p=W/'private_archives'/orig['file']
 assert idb(p.read_bytes())=={k:orig[k] for k in ['bytes','sha256']}
 partbytes=[]
 for part in group['parts']:
  b=(W/'artifacts'/part['file']).read_bytes();assert idb(b)=={k:part[k] for k in ['bytes','sha256']};partbytes.append(b)
 assert b''.join(partbytes)==p.read_bytes()
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  names=z.namelist();assert len(names)==len(set(names))
  for info in z.infolist():
   path=pathlib.PurePosixPath(info.filename);assert not path.is_absolute() and '..' not in path.parts and not info.is_dir()
   assert stat.S_IFMT(info.external_attr>>16)!=stat.S_IFLNK
  if group['visibility']=='public':
   assert set(names)==expected,(set(names)-expected,expected-set(names))
   for name in names:
    suffix=pathlib.Path(name).suffix.lower()
    assert suffix in {'.py','.json','.jsonl','.log','.tsv','.md','.patch','.txt','.diff'},name
    b=z.read(name);assert not b.startswith(b'\x7fELF')
    if name in expected_sources:assert idb(b)==expected_sources[name]
    origin=(W/'science_repo'/name[len('sources/'):]) if name.startswith('sources/') else W/name
    assert origin.read_bytes()==b,name
    write(review/name,b)
  else:
   assert group['visibility']=='private'
  archives.append({'group':group['group'],'visibility':group['visibility'],'archive':fid(p),'members':len(names),'crc_passed':True,'all_parts_exact':True,'member_names':names})
inputchecks={}
for name,row in packet['private_inputs'].items():
 original=B/'private_inputs'/name;staged=W/'private_inputs'/row['group']/name
 assert idb(original.read_bytes())==row['identity'] and original.read_bytes()==staged.read_bytes()
 inputchecks[name]={'identity':row['identity'],'original_and_staged_equal':True}
prereqchecks={}
for name,row in packet['prerequisite_inputs'].items():
 original=B/'private_inputs'/row['basename'];staged=W/'prerequisites'/name
 assert idb(original.read_bytes())==row['identity'] and original.read_bytes()==staged.read_bytes()
 prereqchecks[name]={'identity':row['identity'],'original_and_staged_equal':True}
q=json.loads((review/'results/QUALIFICATION.json').read_bytes())
assert q['schema']=='hepta.four-baseline-complete-setup-evaluation.v1'
assert q['passed'] and q['execution_complete'] and q['original_A_rerun'] is False
assert q['new_actual_baseline_paths']==26 and q['policies']==27 and len(q['child_processes'])==26
assert all(row['returncode']==0 and not row['timed_out'] for row in q['child_processes'])
assert q['native_deployment_calls']==0 and q['offline_native_calls']==3 and q['training_updates']==0
assert q['prefix_checks']['all_passed'] and q['values']['passed']
assert q['values']['policy_count']==27 and q['values']['decimal_lookup_count']==999
assert q['source_freeze_sha256']==packet['source_freeze_identity']['sha256']
assert q['actual_inputs_sha256']==packet['execution_dependency_manifest_identity']['sha256']
fields=['passed','execution_complete','original_A_rerun','new_actual_baseline_paths','policies','native_deployment_calls','offline_native_calls','training_updates','source_freeze_sha256','actual_inputs_sha256']
summary={k:q[k] for k in fields}
summary['prefix_checks_scalar_fields']={k:v for k,v in q['prefix_checks'].items() if not isinstance(v,(dict,list))}
summary['value_audit_scalar_fields']={k:v for k,v in q['values'].items() if not isinstance(v,(dict,list))}
observation=B/'private_inputs/prereq_a_environment'
invocation=json.loads((B/'ROG_INVOCATION_V1.json').read_bytes())
rog={'schema':'hepta.four-baseline-rog-execution-receipt.v1','job_id':payload['status']['job_id'],'idempotency_key':invocation['idempotency_key'],'authoritative_state':payload['status']['state'],'authoritative_exit_code':payload['status']['exit_code'],'source':fid(B/'source.py'),'run_freeze':fid(B/'RUN_FREEZE_V1.json'),'invocation':fid(B/'ROG_INVOCATION_V1.json'),'requested_resources':{k:invocation[k] for k in ['cpu_quota_percent','memory_max_bytes','timeout_seconds','nice']},'actual_before':run['whole_tree_memory_enforcement'],'actual_after':run['whole_tree_memory_after'],'actual_affinity':run['affinity'],'actual_per_process_as':run['inherited_per_process_rlimit_as'],'scientific_seconds':run['scientific_seconds'],'transport_seconds':outer['total_transport_seconds'],'creation_to_terminal_record_seconds':(payload['status']['at_unix_ms']-payload['start']['job']['created_unix_ms'])/1000,'creation_to_terminal_is_not_an_independent_scientific_benchmark':True,'tree_quiescent_before_artifact_review':True,'raw_tool_records_directory_private':str(records),'original_A_separate_pre_execution_framework_observation':fid(observation),'cloud_allocation':False,'cloud_collect_or_release_claimed':False}
js(review/'ROG_RUN_RECEIPT.json',rog)
audit={'schema':'hepta.four-baseline-artifact-review.v1','all_passed':True,'scope':'transport, complete original archives, exact sources/inputs and core report flags; independent scientific interpretation remains a separate review','archives':archives,'public_members_extracted':len(expected),'exact_packet_sources':len(expected_sources),'private_input_checks':inputchecks,'actual_prerequisite_checks':prereqchecks,'source_packet':fid(B/'PACKET.json'),'source_freeze':packet['source_freeze_identity'],'execution_dependency_manifest':packet['execution_dependency_manifest_identity'],'qualification':fid(review/'results/QUALIFICATION.json'),'original_run_receipt':fid(review/'RUN_RECEIPT.json'),'original_artifact_manifest':fid(W/'artifacts/four_modal_baseline_setup_artifact_manifest.json'),'summary':summary,'old_A_tail_coverage_not_reclassified':True,'superiority_is_not_an_audit_pass_gate':True,'private_payload_bytes_exported':False,'private_archive_deserialization':False,'model_calls_during_review':0,'native_calls_during_review':0,'scientific_reexecution':False}
js(review/'ARTIFACT_REVIEW.json',audit)
summaryout={'schema':'hepta.four-baseline-actual-summary.v1','job_id':payload['status']['job_id'],'authoritative_exit_code':payload['status']['exit_code'],'core':summary,'public_review':str(review),'qualification':fid(review/'results/QUALIFICATION.json'),'run_receipt':fid(review/'RUN_RECEIPT.json'),'rog_receipt':fid(review/'ROG_RUN_RECEIPT.json'),'artifact_review':fid(review/'ARTIFACT_REVIEW.json'),'packet_members':len(expected_sources),'model_private_inputs':len(inputchecks),'actual_prerequisites':len(prereqchecks),'public_archive_members':len(expected),'private_group_members':{a['group']:a['members'] for a in archives if a['visibility']=='private'},'scientific_seconds':run['scientific_seconds'],'transport_seconds':outer['total_transport_seconds'],'qualification_top_level_types':{k:type(v).__name__ for k,v in q.items()},'no_scientific_reexecution':True}
js(A/'ACTUAL_SUMMARY_V1.json',summaryout);print(json.dumps(summaryout,sort_keys=True))
