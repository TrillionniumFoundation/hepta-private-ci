from pathlib import Path
import json,hashlib,re,collections
W=Path('/workspace/scratch/29c21622cfa1');A=W/'repo_audit_encoder_v2r4b_actual_readonly';R=A/'originals';O=W/'root_encoder_v2r4b_actual';S=W/'repo_audit_encoder_recovery_v2r4b/source'
JOB='1a2b4e3cb43-d253-36c8a';COMMIT='201f25288362cef2a6ec49e26c77b6c68ea84289';MS='b4891e5ab4fb5e17437c80b4da0097908f69a894b4511614999b72b08fcbd3f1';IH='3cb32d95dc1cfbf26ff5300b2b4a333932d12dbba9ede08a95aad55314733659'
def obj(p):return json.loads(Path(p).read_bytes())
def read(n):return obj(R/n)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def parse_tool(v):return v.get('structuredContent') or json.loads('\n'.join(x['text'] for x in v['content'] if x['type']=='text'))
checks=[]
def ck(name,v):
 checks.append({'name':name,'passed':bool(v)})
 if not v:raise AssertionError(name)
status,logs=obj(A/'STATUS.original.json'),obj(A/'LOGS.original.json')
ck('normal_job',status['job_id']==logs['job_id']==JOB)
for k,v in {'state':'succeeded','exit_code':0,'output_complete':True,'output_durable':True,'terminal_publication_confirmed':True,'timed_out':False,'automatic_retry':False,'cancelled':False}.items():ck('normal_'+k,status[k]==v)
for stream,n in [('stdout',636),('stderr',2397)]:
 s=logs[stream];b=bytes.fromhex(s['bytes_hex']);ck(stream+'_bytes',b==s['text'].encode() and len(b)==n==s['next_offset']==s['size'] and s['offset']==0 and s['eof'] is True)
 ck(stream+'_durable',status['log_bytes'][stream]=={'seen':n,'stored':n} and status['log_synced'][stream] is True and status['log_truncated'][stream] is False and status['log_errors'][stream] is None)
 ck(stream+'_saved_original',b==(A/(stream+'.original.bin')).read_bytes())
mf=read('FULL_PREFIX_MANIFEST.json');members=mf['members'];ck('manifest297member_contract',len(members)==296 and mf['primary_error'] is None and mf['inventory_errors']==mf['finalization_errors']==[])
remote=parse_tool(obj(O/'REMOTE_EIGHT_CONTROLS.tool-result.json'))
for f in remote['files']:
 n=f['path'].split('/first_recovery_v2r4b/',1)[1];b=(R/n).read_bytes();ck('root_remote_original_'+n,f['eof'] is True and f['text'].encode()==b and pin(b)=={'bytes':f['size'],'sha256':f['sha256']})
controls={}
for p in sorted(R.rglob('*')):
 if not p.is_file():continue
 n=str(p.relative_to(R));identity=pin(p.read_bytes());controls[n]=identity
 if n in members:ck('complete_local_control_'+n,identity==members[n])
 else:ck('unlisted_receipt_or_manifest_'+n,n in ('RECEIPT.json','FULL_PREFIX_MANIFEST.json'))
ck('original26plus_source_manifest',len(controls)==27)
rec=read('RECEIPT.json');result=read('RESULT.json');body=read('ENCODER_RETURN.original.json');full=body['full_return'];pr=read('PROCESS.json')
ck('successful_controls',rec['status']==result['status']==pr['status']=='PASSED' and rec['primary_error'] is None and rec['finalization_errors']==pr['finalization_errors']==[] and pr['error'] is None and pr['pending'] is None)
ck('full_return_identity',result['result']==body and read('EMBEDDING_MANIFEST.json')['full_forward_result']==full)
ck('actual_identity',rec['actual_source_commit']==result['actual_source_commit']==COMMIT and rec['source_manifest_sha256']==result['source_manifest_sha256']==MS and rec['input_binding_sha256']==result['input_binding_sha256']==IH and rec['normal_job_before']==rec['normal_job_after']==result['normal_job']==JOB)
archive=rec['original_archive'];info=parse_tool(obj(O/'ARCHIVE_FILE_INFO.tool-result.json'));ck('whole_archive_independent_identity',archive['record']=={'bytes':104537823,'sha256':'a7b80f23991f7daf032378ccf1e0e262dcf83eef7a2faee0d370704f333b305f'}=={'bytes':info['size'],'sha256':info['sha256']})
ck('all_archive_members_by_original_producer',archive['all_member_SHA_CRC_EOF'] is True and archive['preservation_passed'] is True and archive['members']==297 and archive['errors']==[] and archive['private_target_payloads_in_archive'] is False)
ck('normal_stdout_receipt',json.loads(logs['stdout']['text'])['original_archive']==archive)
after=read('SOURCE_AFTER.json');ck('post_source_count',after['same'] is True and len(after['files'])==52)
for n,identity in after['files'].items():ck('source52_'+n,pin((S/n).read_bytes())==identity==members['source/'+n])
ck('manifest_current',pin((S/'SOURCE_MANIFEST.json').read_bytes())['sha256']==MS)
ck('input_after',read('INPUT_AFTER.json')=={'same':True,'files':{'inputs':pin((R/'INPUT_BINDING.original.json').read_bytes()),'publication':pin((R/'ROOT_ACTUAL_PUBLICATION.original.json').read_bytes())}})
pub=read('ROOT_ACTUAL_PUBLICATION.original.json');ck('published_authority',pub['execution_authorized'] is True and pub['all_source_bytes_verified'] is True and pub['actual_source_commit']==COMMIT and pub['input_binding_sha256']==IH)
for n,target in [('ROOT_ACTUAL_PUBLICATION.json','ROOT_ACTUAL_PUBLICATION.original.json'),('INPUT_BINDING.root.json','INPUT_BINDING.original.json')]:ck('launch_exact_'+n,(A/'launch/originals'/n).read_bytes()==(R/target).read_bytes())
launch=obj(A/'launch/originals/OPERATOR_START.original.json');request=obj(A/'launch/originals/OPERATOR_REQUEST.original.json');ck('original_actual_launch',launch['job']['id']==JOB and launch['reused'] is False and request['idempotency_key']==pub['normal_h_idempotency_key'] and request['timeout_seconds']==1470)
expected={'model_forward':34,'pooling':35,'processor':34};prefix=read('ENCODER_ACTUAL_PREFIX.json');calls=prefix['actual_new_calls']
ck('actual103calls',calls['local_requested_calls']==103 and calls['logical_last_id']==192 and calls['open_call'] is None and calls['attempted_without_return']==calls['requested_not_attempted_calls']==0 and calls['logging_errors']==[])
for role,n in expected.items():ck('counts_'+role,calls['counts'][role]==dict(attempted=n,returned=n,recorded=n,durable=n))
ck('exact103IDs',sorted(map(int,calls['completed_returns']))==list(range(90,193)))
saved=read('SAVED_RETURN_READBACK.json');ck('saved_readback_complete',saved['passed'] is True and saved['actual_new_stage_counts']==expected and saved['complete_raw_and_unit_pairs']==64 and saved['cross_producer_named_return_count']==257 and saved['model_replays_by_reader']==0)
ck('named118_139',len(saved['old_named_returns'])==118 and len(saved['new_named_returns'])==139 and len({x['name'] for x in saved['old_named_returns']+saved['new_named_returns']})==257)
new={x['name']:x for x in saved['new_named_returns']}
for key,row in calls['completed_returns'].items():
 i=int(key);role='pooling' if i==90 else ('processor','model_forward','pooling')[(i-91)%3];name=f'encoder_return_{i:06d}_{role}'
 ck('returned_'+key,row['logical_id']==i and row['local_id']==i-89 and row['role']==role and row['recorded'] is True and row['durable'] is True and row['capture']==name and all(row['frame'][k]==v for k,v in new[name]['frame'].items()))
ck('new_pair_and_summary_names',set(new)-{x['capture'] for x in calls['completed_returns'].values()}=={f'encoder_f32_return_{i:03d}' for i in range(29,64)}|{'encoder_final_assets_and_counts'})
ck('new_captures_events_frames',saved['new_complete_capture_count']==250 and saved['new_complete_event_count']==105 and saved['new_complete_frame_count']==355 and len(saved['new_auxiliary_captures'])==8)
close=read('GROUP_CLOSE_RETURN.original.json');ck('close_original_exact',(R/'GROUP_CLOSE_RETURN.original.json').read_bytes()==(R/'returns/GROUP_CLOSE.json').read_bytes())
ck('group_close',close['status']=='ACKNOWLEDGED_COMPLETE' and close['error'] is None and close['storage_failed'] is False and close['captures_recorded']==close['captures_durable']==250 and close['events_recorded']==close['events_durable']==105 and close['failed_frames_recorded']==close['failed_frames_durable']==0 and close['pending_capture_names']==[] and close['pending_content_records']==close['pending_array_cache_entries']==0)
fr=close['frontier'];ck('frontier_complete',fr['closed'] is True and fr['poisoned'] is False and fr['open_frame'] is None and fr['pending_complete_frames']==[] and fr['completed_frames']==fr['durable_frames']==355 and fr['groups_acknowledged']==45 and fr['append_bytes']==fr['durable_bytes']==100426478)
off,frame=8,1
for i,g in enumerate(close['groups'],1):
 ck('group_contiguous_'+str(i),g['group_sequence']==i and g['offset']==off and g['first_frame']==frame and g['last_frame']==frame+g['frame_count']-1 and g['frame_count']<=32 and g['bytes']<=8388608 and g['oversized_singleton'] is False)
 off+=g['bytes'];frame+=g['frame_count']
ck('group45_total',len(close['groups'])==45 and off==fr['durable_bytes'] and frame==356)
ck('frame_manifest',members['returns/RETURNS.frames']=={'bytes':100426478,'sha256':'e7cc2428cfc1c48ea7045fa36ea4505f4d3857cabbf653729fabcba1a29f54af'} and close['file']['sha256']==members['returns/RETURNS.frames']['sha256'])
prior=read('PRIOR_PREFIX_ACCEPTANCE.json');ck('old_failure_and_null_preserved',prior['original_status']==full['original_status']=='FAILED' and prior['original_success_relabelled'] is False and prior['old_thirtieth_hook_delta'] is None and full['tower_evidence']['old_thirtieth_hook_delta'] is None and saved['complete_dataset_hook_counts_fully_observed'] is False and saved['old_forward_hook_gap']==1)
ck('old_prefix_exact',prior['captures_expanded']==212 and prior['frame_count']==303 and prior['old_f32_pairs']==29 and prior['pending_pooling_model_call_id']==89 and prior['new_numerical_operations']==0 and prior['named_completed_returns']==saved['old_named_returns'] and prior['original_frames_before_scan']==prior['original_frames_after_scan']==prior['original_frames_after_expansion']==full['original_frames'])
ck('combined64counts',full['combined_actual_stage_counts']==dict(model_forward=64,pooling=64,processor=64) and full['new_actual_stage_counts']==expected and full['old_actual_stage_counts']==dict(model_forward=30,pooling=29,processor=30) and full['new_pooling_from_one_saved_forward']==1)
ck('observed_new_hooks',prefix['actual_new_hooks']=={'language':34,'vision':17,'audio':9}==full['tower_evidence']['new_actual_hook_counts'])
emb=read('EMBEDDING_MANIFEST.json');obs=read('OBSERVED_MANIFEST.json');selected=obj(S/'vendor_encoder_v3/SELECTED_METADATA.original.json')['selected'];ck('original16rows',len(emb['rows'])==len(obs['rows'])==len(selected)==16 and len(saved['pairs'])==64)
pairs={x['index']:x for x in saved['pairs']};ck('exact_pair_index_set',set(pairs)==set(range(64)))
public_bytes=0
for i,(er,ob,sl) in enumerate(zip(emb['rows'],obs['rows'],selected)):
 ck('cohort_identity_'+str(i),er['ordinal']==ob['ordinal']==i and er['episode_id']==ob['episode_id']==sl['episode_id'] and er['group_id']==ob['group_id']==sl['group_id'] and len(er['modalities'])==len(ob['inputs'])==4)
 for m,(mode,public) in enumerate(zip(er['modalities'],ob['inputs'])):
  k=4*i+m;f=mode['file'];p=pairs[k]
  ck('public_pair_'+str(k),mode['index']==k and mode['mode']==m and f['name']==p['name']==f'embeddings/{i:02d}_{m}.f32' and f['bytes']==p['bytes']==6144 and f['sha256']==p['sha256'] and members[f['name']]=={'bytes':6144,'sha256':f['sha256']} and mode['input_sha256']==public['sha256'] and members[public['name']]=={'bytes':public['bytes'],'sha256':public['sha256']})
  ck('pair_original_producer_'+str(k),mode['origin']['producer']==p['producer']==('original_failed_v3' if k<29 else 'new_prefix_recovery_v1'))
  public_bytes+=public['bytes']
ck('public64bytes',public_bytes==765543 and read('ALL_PUBLIC_INPUTS_READY.json')['cohort']=={'bytes':765543,'public_files':64,'target_reads':0})
model=read('MODEL_ADMISSION.json');assets=full['suffix']['assets_after'];ck('all15asset_after',len(assets)==len(model['assets'])==15 and {k:{'bytes':v['bytes'],'sha256':v['sha256']} for k,v in assets.items()}==model['assets'])
env=read('ENVIRONMENT_ADMISSION.json');ck('environment_profile',env['package_count']==39 and env['transformers_source_count']==10 and env['runtime_lock_sha256']==pin((S/'vendor_encoder_v3/RUNTIME_LOCK.original.json').read_bytes())['sha256'])
storage=read('STORAGE_QUALIFICATION_ADMISSION.json');ck('actual_pure10_unchanged',storage['passed'] is True and storage['normal']['job_id']=='1a2b4a130bf-d253-35e89' and storage['cases_replayed']==storage['new_model_calls']==0 and len(storage['case_names'])==10 and result['storage_qualification']==storage)
for n,v in storage['shared_modules'].items():ck('shared5_'+n,after['files'][n]==v)
ck('no_new_targets_training_downloads',result['target_reads']==saved['target_reads']==rec['target_reads']==model['model_downloads_in_encoder']==0 and result['model_parameters_trained'] is False)
usage=read('ACTUAL_RESOURCE_USAGE.json');phase=usage['phases']['one_pending_pool_and_fixed_34_forward_suffix'];ck('bounded_resources',phase['wall_seconds']<1200 and rec['actual_final_usage']['process_cpu_seconds']<1200 and rec['actual_final_usage']['max_rss_bytes_linux']<8589934592)
summary={'schema':'natural400.encoder-v2r4b.root-actual-review.v1','status':'ACCEPTED_FOR_FROZEN_GENERATION_V2_INPUT','source_commit':COMMIT,'source_manifest_sha256':MS,'normal_job':JOB,'normal_stdout_bytes':636,'normal_stderr_bytes':2397,'all_checks_passed':True,'checks':len(checks),'all27_local_originals_checked':True,'eight_original_controls_independently_read_from_host':True,'all52_source_after_bytes_exact':True,'new_stage_counts':expected,'combined_stage_counts':full['combined_actual_stage_counts'],'old_pairs':29,'complete_pairs':64,'named_returns':257,'captures':250,'events':105,'frames':355,'groups':45,'source_and_original_reader_full_typed_readback_accepted':True,'root_duplicate_full_frame_expansion':False,'archive':archive,'root_whole_archive_SHA_independent':True,'member_SHA_CRC_EOF_by_original_frozen_producer':True,'old_failed_status_and_null_hook_preserved':True,'target_reads':0,'model_parameters_trained':False,'science_phase_wall_seconds':phase['wall_seconds'],'science_phase_CPU_seconds':phase['process_cpu_seconds'],'new_model_invocation_wall_seconds':calls['timing']['invoke_model_forward']['wall_seconds'],'new_model_invocation_CPU_seconds':calls['timing']['invoke_model_forward']['process_cpu_seconds'],'process_wall_seconds':pr['wall_seconds'],'normal_total_seconds_not_used_as_model_time':True,'scope':'Completes original16 development contexts and64encodingpairs. Generation, hard quality and unseen benefit are separate.'}
for n,v in [('ROOT_CHECKS.json',checks),('ROOT_CONTROL_IDENTITIES.json',controls),('ROOT_REVIEW.json',summary)]: (O/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k not in ('archive',)},ensure_ascii=False))
