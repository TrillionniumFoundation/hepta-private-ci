from pathlib import Path
import json,hashlib,zipfile
r=Path('/workspace/scratch/bd719729a748/recovery_2243/saved_numeric_audit_v5')
zpath=r/'SAVED_NUMERIC_AUDIT_V5_EVIDENCE.zip'
sha=lambda b:hashlib.sha256(b).hexdigest()
rawzip=zpath.read_bytes()
assert len(rawzip)==6018759 and sha(rawzip)=='7f47d249975ab4e3c8dd8b043dc7fa8fb4298e205cbfedac9c0b561bb00c81f3'
z=zipfile.ZipFile(zpath);names=z.namelist()
assert len(names)==len(set(names))==1647
data={name:z.read(name) for name in names}
assert all(not Path(name).is_absolute() and '..' not in Path(name).parts for name in names)
freeze=json.loads(data['metadata/AUDIT_FREEZE.json'])
review=json.loads(data['metadata/INDEPENDENT_SOURCE_REVIEW.json'])
assert sha(data['metadata/AUDIT_FREEZE.json'])=='3947da6722acbf65733c8dfa67eb088590f3b39448e948511452df292c5c74d0'
assert sha(data['metadata/INDEPENDENT_SOURCE_REVIEW.json'])=='623607fd98391979f01aa6c9026f52b12edd5aa983e69b8a44c230a0165a24dc'
manraw=data['actual/ARTIFACT_MANIFEST.json'];manifest=json.loads(manraw)
expected={'actual/ARTIFACT_MANIFEST.json','metadata/AUDIT_FREEZE.json','metadata/INDEPENDENT_SOURCE_REVIEW.json'}
for d in manifest['files']:
 name='actual/'+d['path'];b=data[name]
 assert len(b)==d['bytes'] and sha(b)==d['sha256']
 expected.add(name)
for i,d in enumerate(freeze['bound_files']):
 name='bound_inputs/'+format(i,'04d')+'/'+Path(d['path']).name;b=data[name]
 assert len(b)==d['bytes'] and sha(b)==d['sha256']
 expected.add(name)
assert expected==set(names)
legacy=json.loads(data['actual/ORIGINAL_RULES_NEW_EXECUTION_REPORT.json'])
result_path=next('bound_inputs/'+format(i,'04d')+'/RESULTS.json' for i,d in enumerate(freeze['bound_files']) if d['path']==freeze['panel_root']+'/RESULTS.json')
result=json.loads(data[result_path])
lengths=[64,64,64,128,64,96]
scenarios=['static_iid','markov_iid','forced_iid','static_long_shift','markov_high_hazard','double_switch']
def rat(d):
 n=int(d['numerator'],16);q=int(d['denominator'],16)
 assert q>0 and n>=0
 return n,q
def le(a,b):return a[0]*b[1]<=b[0]*a[1]
threshold=(1e-12).as_integer_ratio();prevq=(0,1);prevread=(0,1)
for i in range(768):
 g,j=divmod(i,128);seed=2026123100+100000*g+j
 before_events=256*sum(lengths[:g])+2*j*lengths[g]
 after_events=before_events+2*lengths[g]
 p=json.loads(data['actual/verified_pairs/PAIR_'+format(i,'04d')+'.json'])
 intent=json.loads(data['actual/pair_intents/PAIR_'+format(i,'04d')+'.json'])
 assert p['execution_id']==freeze['execution_id']==intent['execution_id']
 assert p['freeze_sha256']==review['freeze_sha256']==intent['freeze_sha256']
 assert p['source_result_sha256']=='85124da93e9c8bfd39df765a8d5e6a2bc37c8f5afc273e5a060f5aa38b576b70'
 assert p['source_episodes_gzip_sha256']=='0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44'
 assert (p['pair_index'],p['scenario_index'],p['pair'],p['seed'],p['row_ids'],p['complete_rows'])==(i,g,j,seed,[2*seed,2*seed+1],2*(i+1))
 assert (intent['pair_index'],intent['scenario_index'],intent['pair'],intent['seed'],intent['first_row_id'])==(i,g,j,seed,2*seed)
 assert p['family_statistics_pending'] is True
 for counters,hist,events in ((p['actual_reference_counters'],2*(i+1),after_events),(intent['reference_counters_before'],2*i,before_events)):
  assert (counters['reference_histories_completed'],counters['reference_event_updates'],counters['reference_hypothesis_updates'],counters['deterministic_generator_replays'])==(hist,events,12*events,hist)
 assert (p['actual_readout_attempts'],p['actual_readout_enclosures_completed'])==(32*(i+1),32*(i+1))
 assert (intent['readout_attempts_before'],intent['readout_completed_before'])==(32*i,32*i)
 q=rat(p['cumulative_maximum_q_error_exact_hex'])
 read=rat(p['cumulative_observed_maximum_readout_bound_exact_hex'])
 assert le(prevq,q) and le(q,threshold) and le(prevread,read)
 assert p['ideal_q_decision_ambiguous']=={'hcsn':0,'ewma':0}
 assert p['exact_bank_vs_float_decision_changes']==0
 prevq=q;prevread=read
assert prevq==rat(legacy['maximum_q_error_exact_hex'])
assert le(prevread,legacy['maximum_readout_error_upper'].as_integer_ratio())
families=[]
for g in range(6):
 name='actual/verified_families/FAMILY_'+str(g)+'.json';v=json.loads(data[name])
 events=256*sum(lengths[:g+1]);hist=256*(g+1)
 assert v['execution_id']==freeze['execution_id'] and v['freeze_sha256']==review['freeze_sha256']
 assert (v['scenario_index'],v['completed_families'],v['completed_mechanical_rows'],v['completed_bootstrap_replays'],v['actual_readout_enclosures_completed'])==(g,g+1,hist,g+1,16*hist)
 c=v['actual_reference_counters']
 assert (c['reference_histories_completed'],c['reference_event_updates'],c['reference_hypothesis_updates'],c['deterministic_generator_replays'])==(hist,events,12*events,hist)
 assert v['last_pair_certificate_sha256']==sha(data['actual/verified_pairs/PAIR_'+format((g+1)*128-1,'04d')+'.json'])
 want={s:{rep:result['task_admission'][rep]['changes'][s] for rep in ('hcsn','ewma')} for s in scenarios[:g+1]}
 assert v['verified_summary_changes']==want
 families.append({'path':name,'bytes':len(data[name]),'sha256':sha(data[name])})
out={'schema':'hepta.v5-full-archive-independent-metadata-check.v1','zip_bytes':len(rawzip),'zip_sha256':sha(rawzip),'member_count':len(names),'all_members_read_crc_checked':True,'all_member_paths_safe_unique':True,'manifest_raw':manraw.decode(),'manifest_bytes':len(manraw),'manifest_sha256':sha(manraw),'all_manifest_actual_members_byte_sha_match':True,'manifest_actual_file_count':len(manifest['files']),'all_92_bound_inputs_byte_sha_match':True,'exact_member_inventory_match':True,'pair_intents_read':768,'pair_certificates_read':768,'family_certificates_read':6,'all_pair_identity_counters_q_readout_monotonicity_and_limits_pass':True,'all_family_counters_summary_values_and_last_pair_hashes_pass':True,'final_pair_raw':data['actual/verified_pairs/PAIR_0767.json'].decode(),'final_pair_bytes':len(data['actual/verified_pairs/PAIR_0767.json']),'final_pair_sha256':sha(data['actual/verified_pairs/PAIR_0767.json']),'families':families,'new_reference_calls':0,'new_readout_calls':0,'new_bootstrap_replays':0,'new_model_calls':0,'new_training_steps':0}
print(json.dumps(out,ensure_ascii=False))
