"""Check already saved public JSON and source identities; execute no candidate."""
from pathlib import Path
import ast,hashlib,json,os
R=Path(__file__).resolve().parent
def load(n):return json.loads((R/n).read_bytes())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(n,b):
 p=R/n;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 return {'path':str(p),**pin(b)}
def unwrap(v):
 if v.get('status')=='fulfilled':v=v['value']
 if 'content' in v:v=json.loads(next(x['text'] for x in v['content'] if x.get('type')=='text'))
 return v
checks=[]
def check(name,value):
 assert value,name
 checks.append(name)

binding=load('originals/cpu/independent_readback/CPU_ACTUAL_BINDING.json')
request=load('originals/cpu/normal/independent_readback.REQUEST.original.json')
spec=json.loads(request['stdin']);normal_pins={}
for key,text in spec['cpu_normal'].items():
 b=text.encode();want=binding['normal'][key]
 check('bound_cpu_'+key+'_exact_string_identity',pin(b)=={k:want[k] for k in ('bytes','sha256')})
 published=load('originals/cpu/normal/cpu28.'+key.upper()+'.original.json')
 check('bound_cpu_'+key+'_semantic_match',unwrap(json.loads(b))==unwrap(published))
 normal_pins[key]=save('exact_bound_cpu_normals/'+key.upper()+'.original.json',b)
qualified=load('exact_result_originals/cpu_independent_readback.RESULT.json')
for label,n in [('CPU_binding','CPU_ACTUAL_BINDING.json'),('upstream','UPSTREAM_BINDING.json')]:
 b=(R/'originals/cpu/independent_readback'/n).read_bytes()
 check('independent_'+label+'_pin',pin(b)=={k:qualified[label][k] for k in ('bytes','sha256')})
check('original_cpu_source_manifest',binding['source_manifest_sha256']==qualified['complete_source_manifest_sha256']==spec['source_manifest_sha256']=='33608dc1bc5cae0536e9ba0129e28f5d71d14f4ce4bb983e63b3dddcbc064bca')
profile=load('originals/cpu/cpu28/CPU_PROFILE_RECEIPT.json')
encoder=load('originals/cpu/cpu28/CPU_ENCODER_RECEIPT.json')
result=load('originals/cpu/cpu28/RESULT.json');process=load('originals/cpu/cpu28/PROCESS.json')
check('receipts_success',profile['passed'] and encoder['passed'] and not profile['archive_finalization_errors'] and not encoder['archive_finalization_errors'])
check('science_archive_same',profile['scientific_archive']==encoder['archive']=={k:binding['scientific_archive'][k] for k in ('bytes','sha256')})
check('control_archive_same',profile['controls_archive']=={k:binding['controls_archive'][k] for k in ('bytes','sha256')})
check('process_before_archive_not_false_final_success',process['archive_success_claimed'] is False and profile['process']['archive_success_claimed'] is False)
for role in ('processor','model_forward','pooling'):
 expected={key:28 for key in ('attempted','returned','retained','recorded','durable')}
 check(role+'_all_five_counts',result['final']['calls'][role]==process['actual_calls'][role]==expected)
check('28_forwards_and_no_targets',result['final']['actual_foundation_forwards']==28 and result['final']['target_accesses']==result['new_target_reads']==0)
check('tower_counts',result['final']['towers']=={'language':28,'vision':14,'audio':7})

q=load('exact_result_originals/n7_qualification.RESULT.json');up=load('originals/cpu/independent_readback/UPSTREAM_BINDING.json')
check('same_plan',q['preparation_plan_identity']==result['preparation_plan_identity']=='fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8')
check('same_frozen_checkpoint',q['public_binding']['model_freeze_identity']==result['model_freeze_identity']=='a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
check('seven_rows',len(result['rows'])==len(up['staged_rows'])==len(q['public_binding']['rows'])==7)
identity_keys=('episode_id','participant_id','source_asset_identity','window_identity','public_producer_identity')
for i,(cpu,staged,public) in enumerate(zip(result['rows'],up['staged_rows'],q['public_binding']['rows'])):
 check('row_'+str(i)+'_identity',all(cpu[k]==staged[k]==public[k] for k in identity_keys))
 check('row_'+str(i)+'_observed_metadata',staged['observed']==public['observed'])
 for mode,name in enumerate(('text','image','audio','video')):
  original=cpu['embeddings'][name];target=public['embeddings'][mode]
  check('row_%d_%s_embedding_metadata'%(i,name),all(original[k]==target[k] for k in ('mode','input_sha256','raw_f32_sha256','unit_f32_sha256')) and {k:original['file'][k] for k in ('bytes','sha256')}=={k:target['file'][k] for k in ('bytes','sha256')} and target==staged['embeddings'][mode])
check('participants_are_two',sorted({x['participant_id'] for x in result['rows']})==['P17','P37'])

failed=load('originals/n7/failed_v2/EXECUTION.original.json')
receipt=load('originals/n7/failed_v2/OUTER_RECEIPT.original.json')
check('failed_G_before_child',failed['actual_child'] is None and failed['error']['type']=='ValueError' and failed['error']['message']=='Finite exact source closure')
check('failed_G_no_science_archive',receipt['science_archive'] is None and receipt['failed_science_prefix'] is None)
check('old_22_byte_archive_is_failed',receipt['archive']['archive_record']['bytes']==22 and receipt['archive']['preservation_passed'] is False)
check('qualification_no_science',q['model_encoder_codec_generate_score_target_calls']==0 and q['passed'] is True)
check('qualification_has_two_entries',len(q['actual_outer_and_child_entry_points'])==2)
for item,cap in zip(q['actual_outer_and_child_entry_points'],(64<<20,16<<20)):
 v=item['observed'];a=v['archive']
 check(item['label']+'_actual_entry_import_gate',v['passed'] and v['manifest_is_versioned_adapter'] and v['preserve_is_versioned_adapter'] and v['source_members']==233 and v['scientific_main_invoked'] is False)
 check(item['label']+'_saved_complete_archive',a['physical_cap_bytes']==cap and a['maximum_written_extent']==a['archive_record']['bytes']==8602 and a['preservation_passed'] and a['full_member_sha_and_eof_crc_checked'] and a['verification']['members']==2 and not a['errors'])
check('qualification_negative_cases',q['source_limit_257_rejected'] is True and q['archive_cap_negative_checks_passed'] is True)
mfraw=(R/'originals/n7/frozen_source/SOURCE_MANIFEST.json').read_bytes();mf=json.loads(mfraw)
exraw=(R/'originals/n7/execution/EXECUTOR_MANIFEST.json').read_bytes();ex=json.loads(exraw)
check('N7_manifest_actual_qualification',pin(mfraw)['sha256']==q['source_manifest_sha256'] and len(mf['files'])==233)
check('N7_executor_actual_qualification',pin(exraw)['sha256']==q['executor_manifest_sha256'])
source_read=[]
for base,mapping in [(R/'originals/n7/frozen_source',mf['files']),(R/'originals/n7/execution',ex['files'])]:
 for p in sorted(base.rglob('*')):
  if not p.is_file() or p.name in ('SOURCE_MANIFEST.json','EXECUTOR_MANIFEST.json'):continue
  n=p.relative_to(base).as_posix();b=p.read_bytes()
  check('local_source_identity_'+n,pin(b)==mapping[n])
  if n.endswith('.py'):ast.parse(b,filename=str(p))
  source_read.append({'relative_name':n,**pin(b),'AST_only_if_Python':n.endswith('.py')})
for label,file in [('build','BUILD_N7_IO_V3.py'),('qualification','QUALIFY_N7_IO_V3.py')]:
 actual=(R/'inline_sources'/('n7_'+label+'.original.py')).read_bytes();public=(R/'originals/n7/source'/file).read_bytes()
 check('actual_inline_'+label+'_source',actual==public)
 ast.parse(actual,filename=file)
check('root_saved_result_identity',pin((R/'originals/published_review/GATE_QUALIFICATION.original.json').read_bytes())==pin((R/'exact_result_originals/n7_qualification.RESULT.json').read_bytes()))
old=load('originals/own_held_source/SOURCE_MANIFEST.json')['files'];new=mf['files']
diff={'old_listed_members':len(old),'external_listed_members':len(new),
 'identical_common':[n for n in sorted(set(old)&set(new)) if old[n]==new[n]],
 'changed_common':[n for n in sorted(set(old)&set(new)) if old[n]!=new[n]],
 'external_added':sorted(set(new)-set(old)),'external_absent':sorted(set(old)-set(new)),
 'not_a_drop_in_manifest_substitution':True,'whole_external_233_file_archive_not_locally_read':True}
save('MANIFEST_SCOPE_COMPARISON.json',(json.dumps(diff,sort_keys=True,indent=2)+'\n').encode())
proof={'schema':'repo.audit.saved-cpu-n7-binding-consistency.v1','passed':True,'checks':checks,
 'check_count':len(checks),'exact_CPU_normal_raw_strings':normal_pins,
 'complete_CPU_admission_existing_remote_pin':qualified['CPU_full_independent_admission'],
 'complete_N7_upstream_admission_existing_remote_pin':q['upstream']['audit'],
 'source_readback_scope':source_read,'audit_new_CPU_scientific_calls':0,
 'new_candidate_or_admission_calls':0,'raw_arrays_payloads_and_archives_not_opened':True,
 'T_candidate_registration_flag_is_not_an_independent_test':True,
 'T_gate_requires_root_stage_authorization_and_original_G_R_success':True,
 'no_joint_Direct_registration_input_added_by_runtime_IO_v3':True}
save('METADATA_CONSISTENCY.json',(json.dumps(proof,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps({'passed':True,'checks':len(checks),'normal_strings_retained':len(normal_pins),'new_candidate_or_scientific_calls':0},sort_keys=True))
