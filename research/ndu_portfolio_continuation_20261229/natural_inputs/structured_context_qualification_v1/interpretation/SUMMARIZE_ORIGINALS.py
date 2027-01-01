import hashlib,json,pathlib,sys,math
p=json.load(sys.stdin);root=pathlib.Path(p['root']);output=pathlib.Path(p['output'])
def identity(path):
 b=path.read_bytes();return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
originals=[];objects={}
for key,row in p['originals'].items():
 path=root/row['relative_path'];pin=identity(path)
 assert pin['bytes']==row['bytes'] and pin['sha256']==row['sha256'],key
 originals.append(pin);objects[key]=json.loads(path.read_bytes())
q=objects['qualification'];run=objects['run'];artifact=objects['artifact_review'];provider=objects['provider_resources']
assert run['source_before']==run['source_after'] and run['input_before']==run['input_after']==run['provided_input_after']
assert q['actual_meter']['counts']==q['expected_total_meter']==run['actual_meter']
def comparisons(value,path=''):
 rows=[]
 if isinstance(value,dict):
  if 'max_absolute_error' in value and 'passed' in value:rows.append({'path':path,**value})
  else:
   for k,v in value.items():rows.extend(comparisons(v,path+'/'+str(k)))
 elif isinstance(value,list):
  for i,v in enumerate(value):rows.extend(comparisons(v,path+'/'+str(i)))
 return rows
def stats(rows):
 return {'comparison_count':len(rows),'passed_count':sum(r['passed'] is True for r in rows),'failed_paths':[r['path'] for r in rows if r['passed'] is not True],'max_absolute_error':max((r['max_absolute_error'] for r in rows),default=None),'max_l2_difference':max((r.get('l2_difference',0) for r in rows),default=None)}
modalities={}
for kind in ('image','speech'):
 report=objects[kind];assert report==q['reports'][kind]
 prefixes=report['prefix_identity'];grad=report['gradient_identity'];theta=grad['theta'];fd=report['head_finite_differences'];lifecycle=report['continuation_and_reset']
 prefix_rows=comparisons(prefixes['prefixes']);theta_rows=comparisons(theta.get('tensors',theta))
 modalities[kind]={
  'passed':report['passed'],'functional_identity_passed':report['functional_identity_passed'],'head_signal_and_fd_passed':report['head_signal_and_fd_passed'],'fixed_meter_passed':report['fixed_meter_passed'],
  'sample':report['sample'],'initialization':report['initialization'],'head_parameters':report['head_parameters'],'head_trainable_parameters':report['head_trainable_parameters'],
  'zero_head_prefix_identity':{'head_exact_zero':prefixes['head_exact_zero'],'context_exact_zero':prefixes['context_exact_zero'],'embedding':prefixes['embedding'],'last_valid_events':prefixes['last_valid_events'],'prefix_count':len(prefixes['prefixes']),'all_prefix_flags_passed':all(x['passed'] for x in prefixes['prefixes']),'comparisons':stats(prefix_rows),'passed':prefixes['passed']},
  'gradient_identity':{k:v for k,v in grad.items() if k!='theta'},
  'original_theta_gradient_identity':{'passed':theta['passed'],'groups':theta['groups'],'comparison_summary':stats(theta_rows),'comparisons':theta_rows},
  'head_finite_differences':fd,'continuation_and_reset':lifecycle,'focused_rejections':report['focused_rejections'],'auxiliary':report['auxiliary'],'physical_meter':report['physical_meter'],
  'configuration_unchanged':report['configuration_unchanged'],'pre_restore_parameter_values_flags_grads_rng_equal':report['pre_restore_parameter_values_flags_grads_rng_equal'],'exact_original_values_flags_grads_rng_restored':report['exact_original_values_flags_grads_rng_restored'],'restore_does_not_reset_parameter_version_counters':report['restore_does_not_reset_parameter_version_counters'],'scalar_root_calls':report['scalar_root_calls'],'optimization_updates':report['optimization_updates'],'scope':report['scope']}
private=q['private_files'];assert len(private)==16
safe_resources={'schema':'hepta.structured-context-public-resource-observation.v1','original_private_provider_resource_identity':identity(root/p['originals']['provider_resources']['relative_path']),'actual_rlimits':provider['actual_rlimits'],'affinity':provider['affinity'],'cgroup_enforced':provider['cgroup_enforced'],'aggregate_memory_enforcement_established':False,'nice':provider['nice'],'profile':provider['profile'],'python':provider['python'],'python_executable':provider['python_executable'],'source_imports_before_limits':provider['source_imports_before_limits'],'scientific_environment':objects['environment'],'driver_resources':run['resources'],'identity_endpoint_kernel_session_and_lease_values_omitted':True}
summary={'schema':'hepta.structured-context-original-result-summary.v1','status':'READ_ONLY_PROJECTION_OF_SINGLE_COMPLETED_QUALIFICATION','originals':originals,'scientific_passed':q['passed'],'qualification_status':q['status'],'functional_identity_passed':q['functional_identity_passed'],'head_signal_and_fd_passed':q['head_signal_and_fd_passed'],'complete_fixed_work':q['complete_fixed_work'],'actual_counts':q['actual_meter']['counts'],'root_model_forward_entries':q['actual_meter']['counts']['model_forward_entries'],'root_forward_is_model_entry_not_NDU_scalar_root':True,'structured_streams':sum(m['auxiliary']['streams'] for m in modalities.values()),'actual_backward':q['actual_backward'],'backward_count':len(q['actual_backward']),'fd_endpoints':sum(m['auxiliary']['fd_endpoints'] for m in modalities.values()),'fd_pairs':sum(m['auxiliary']['fd_pairs'] for m in modalities.values()),'weak_fd_pairs':sum(m['head_finite_differences']['weak_pairs'] for m in modalities.values()),'actual_advance_input_checks':len(q['actual_meter']['actual_advance_inputs']),'all_actual_advance_inputs_equal_E_t_plus_C':all(r['actual_equals_encoder_event_plus_context'] for r in q['actual_meter']['actual_advance_inputs']),'hook_row_count':q['actual_meter']['rows'],'modalities':modalities,'private_tensor_count':len(private),'private_tensor_total_original_bytes':sum(r['bytes'] for r in private.values()),'private_tensor_max_original_file_bytes':max(r['bytes'] for r in private.values()),'private_tensor_identities':private,'retention':{k:artifact[k] for k in ('passed','provider_artifact_count','user_artifact_count','reserved_artifact_count','user_actual_bytes_including_manifest','reserved_actual_bytes','inclusive_actual_bytes','max_file_bytes','originals_before_after_identical','recovery_sources_before_after_identical','tensors_deserialized','scientific_calls')},'private_logical_archive':next(x['report']['exact_accepted_stream_identity'] for x in artifact['recovery'] if x['group']=='private'),'public_logical_archive':next(x['report']['exact_accepted_stream_identity'] for x in artifact['recovery'] if x['group']=='public'),'supervision':objects['supervision'],'run_gates':{k:run[k] for k in ('passed','scientific_passed','execution_complete','functional_identity_passed','head_signal_and_fd_passed','actual_caps_satisfied','inputs_unchanged','sources_unchanged','whole_tree_quiescent') if k in run},'timing':{'qualification_elapsed_seconds':q['elapsed_seconds'],'driver_seconds_before_receipt':run['driver_seconds_before_receipt'],'host_phases':run['host_phases'],'qualification_peak_process_rss_bytes':q['peak_process_rss_bytes'],'provider_execute_phase_seconds':p['execute_phase_seconds'],'provider_collect_phase_seconds':p['collect_phase_seconds']},'lifecycle':objects['safe_lifecycle'],'final_source_input_environment_unchanged':q['final_source_input_environment_unchanged'],'global_rng_unchanged':q['global_rng_unchanged'],'training_updates':q['training_updates'],'scalar_root_calls':q['scalar_root_calls'],'native_calls':q['native_calls'],'new_scientific_executions_by_this_reader':0,'no_generalization_semantic_alignment_owner_or_production_restore_claim':q['no_generalization_semantic_alignment_owner_or_production_restore_claim'],'finite_difference_signal_floor_is_diagnostic_not_proved_IEEE_enclosure':True,'aggregate_memory_not_proved':True}
output.mkdir(mode=0o700,exist_ok=False)
def save(name,obj):
 path=output/name;b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
 with path.open('xb') as f:f.write(b)
 return identity(path)
code=output/'SUMMARIZE_ORIGINALS.py';code.write_text(p['source_text'])
rp=save('PUBLIC_RESOURCE_OBSERVATION_V1.json',safe_resources);summary['safe_resource_observation']=rp;summary['reader_source']=identity(code)
sp=save('RESULT_SUMMARY_V1.json',summary)
for old in originals:assert identity(pathlib.Path(old['path']))==old
print(json.dumps({'summary':sp,'safe_resources':rp,'reader_source':identity(code),'scientific_passed':q['passed'],'root_model_forwards':summary['root_model_forward_entries'],'streams':summary['structured_streams'],'backward_count':summary['backward_count'],'fd_endpoints':summary['fd_endpoints'],'fd_pairs':summary['fd_pairs'],'weak_fd_pairs':summary['weak_fd_pairs'],'private_tensor_total_original_bytes':summary['private_tensor_total_original_bytes'],'source_and_originals_unchanged':True}))
