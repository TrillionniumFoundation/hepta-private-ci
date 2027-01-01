"""Audit historical metadata and cache prerequisites without model imports.

Known row IDs cannot prove exposure completeness; compatible weights do not
create observed activations. This module never admits unseen quality evidence.
"""
import hashlib,json,math,struct
def need(v,c):
 if not v:raise ValueError(c)
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(o):return sha(canonical(o))
def unique_object(pairs):
 out={}
 for k,v in pairs:need(k not in out,'DUPLICATE_JSON_KEY');out[k]=v
 return out
def decode(b):
 def bad(x):raise ValueError('NONFINITE_JSON_'+x)
 return json.loads(b,object_pairs_hook=unique_object,parse_constant=bad)
def ids(v):
 need(type(v) is list and v and all(type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x) for x in v),'IDENTITY_FORMAT')
 need(len(v)==len(set(v)),'DUPLICATE_IDENTITY');return v
def audit_episode(job_raw,child_raw,parent_raw):
 job,child,parent=map(decode,(job_raw,child_raw,parent_raw))
 for o in (child,parent):need(o['candidate_id']==digest({k:v for k,v in o.items() if k!='candidate_id'}),'CANONICAL_CANDIDATE_ID')
 need(child['parent_id']==job['parent_id']==parent['candidate_id'],'PARENT_ROLE_BINDING')
 need(job['parent_manifest_sha256']==child['training_lineage']['parent_manifest_sha256']==sha(parent_raw),'PARENT_MANIFEST_BYTES')
 need(child['base_id']==parent['base_id'] and child['base_revision']==parent['base_revision'],'BASE_BINDING')
 need(child['objective']==job['objective'] and child['dataset_file_sha256']==job['dataset_sha256'],'JOB_INPUT_BINDING')
 reserved=ids(job['training_row_ids']);need(len(reserved)==32 and job['data_fingerprint']==digest(reserved),'FIXED_PRICE_IDS')
 got=child['row_accounting'];steps=child['steps'];order=[];applied=[];rolled=[]
 need(got['schema']=='heptatrader.laya-gradient-row-accounting.v2' and len(steps)==64,'FIXED_PRICE_RECEIPT')
 for i,s in enumerate(steps):
  keys=ids(s['training_row_ids']);need(len(keys)==s['training_examples']==2 and type(s['applied']) is bool,'PRICE_BATCH')
  need(s['epoch']==i//16+1 and s['batch_in_epoch']==i%16+1,'PRICE_SCHEDULE')
  if i<16:order.extend(keys)
  else:need(keys==steps[i%16]['training_row_ids'],'PRICE_REPEAT_ORDER')
  (applied if s['applied'] else rolled).extend(keys)
 need(len(set(order))==32 and set(order)==set(reserved),'PRICE_ATTEMPT_SET')
 expected={'reserved_row_ids':reserved,'gradient_attempted_row_ids':order,'applied_row_ids':[k for k in reserved if k in set(applied)],'rolled_back_row_ids':[k for k in reserved if k in set(rolled)],'reserved_count':32,'gradient_attempted_count':32,'measurement_count':32,'applied_count':len(set(applied)),'rolled_back_count':len(set(rolled)),'epochs':4,'gradient_attempted_presentations':128,'applied_presentations':len(applied),'rolled_back_presentations':len(rolled),'attempted_steps':64,'applied_steps':sum(s['applied'] for s in steps),'rolled_back_steps':sum(not s['applied'] for s in steps),'unique_applied_and_rolled_back_sets_may_overlap':True,'repeated_presentations_are_new_independent_rows':False}
 for k,v in expected.items():need(got[k]==v,'PRICE_ACCOUNTING_'+k)
 need(set(ids(got['measurement_row_ids']))==set(reserved),'MEASUREMENT_IDS')
 ep=child['training_episode'];need(ep['episode_id']==digest({k:v for k,v in ep.items() if k!='episode_id'}),'EPISODE_ID')
 need(ep['batch_row_ids']==[s['training_row_ids'] for s in steps[:16]],'EPISODE_BATCHES')
 need(ep['training_row_ids_digest']==child['price_baselines']['training_row_ids_digest']==child['price_calibration']['training_row_ids_digest']==digest(sorted(reserved)),'CALIBRATION_SAME_ROWS')
 receipts=[child[k] for k in ('parent_price_forward_receipts','initial_child_price_forward_receipts','final_price_raw_forward_receipts')]
 for rows in receipts:need(len(rows)==32 and set(ids([r['training_row_id'] for r in rows]))==set(reserved),'PRICE_FORWARD_IDS')
 known=[]
 for p,z,c in zip(*receipts):
  need(p['training_row_id']==z['training_row_id']==c['training_row_id'],'PRICE_RECEIPT_ORDER')
  need(p['price_input_id']==z['price_input_id']==c['price_input_id'],'PRICE_INPUT_ID')
  need(p['price_input_profile']==z['price_input_profile']==c['price_input_profile']=='LEGACY_RAW_CAUSAL_QUOTES_V1','PRICE_PROFILE')
  need(p['raw_probs']==z['raw_probs'],'ZERO_STEP_PRICE_WORDS')
  known.append({'namespace':'PRICE_TRAINING_ROW','row_id':c['training_row_id'],'price_input_id':c['price_input_id'],'anchor_ms':c['anchor_ms'],'outcome_available_at_ms':c['outcome_available_at_ms'],'provenance_sha256':sha(child_raw),'roles':['gradient_attempt','measurement','calibration']})
 phase=child['action_phase'];steps=phase['steps'];actids=ids(phase['unique_row_ids']);first=[]
 need(len(actids)==40 and len(steps)==80,'FIXED_ACT_IDS')
 for i,s in enumerate(steps):
  keys=ids(s['closed_action_row_ids']);need(len(keys)==2 and type(s['applied']) is bool,'ACT_BATCH')
  need(s['epoch']==i//20+1 and s['batch_in_epoch']==i%20+1,'ACT_SCHEDULE')
  if i<20:first.extend(keys)
  else:need(keys==steps[i%20]['closed_action_row_ids'],'ACT_REPEAT_ORDER')
 need(len(set(first))==40 and set(first)==set(actids),'ACT_ATTEMPT_SET')
 need(phase['gradient_presentations']==160 and phase['attempted_steps']==80 and phase['applied_steps']==sum(s['applied'] for s in steps) and phase['rolled_back_steps']==sum(not s['applied'] for s in steps),'ACT_COUNTS')
 need(phase['source_id']==child['closed_action_source_id']==job['closed_action_source_id']==child['action_training_profile']['closed_action_source_id'],'ACT_SOURCE_BINDING')
 need(child['closed_action_source_sha256']==job['closed_action_source_sha256'],'ACT_SOURCE_HASH')
 known.extend({'namespace':'CLOSED_ACT_ROW','row_id':k,'provenance_sha256':sha(child_raw),'roles':['ACT_gradient_attempt','ACT_temperature_population']} for k in actids)
 gaps=['BOUND_DATASET_ROWS_AND_SOURCE_EVENT_INTERVAL_IDENTITIES','CLOSED_ACT_SOURCE_ORIGINAL_ROW_INPUT_IDENTITIES','PARENT_AND_ANCESTOR_PRESENTATION_AND_MEASUREMENT_IDENTITIES','REJECTED_FITS_AND_PREVIOUS_SELECTION_EXPOSURE_CLOSURE','ACTUAL_ALL_FIT_AND_CALIBRATION_COMPLETION_RECEIPT','CURRENT_GENERATION_UNSEEN_PAIRED_FULL_PREDICTIONS']
 return {'schema':'hepta.laya.known-exposure-preflight.v1','current_episode_metadata_consistent':True,'PRICE_unique_ids':32,'PRICE_presentations':128,'ACT_unique_ids':40,'ACT_presentations':160,'different_namespaces_not_claimed_72_distinct_inputs':True,'known_rows':known,'candidate_id':child['candidate_id'],'parent_id':parent['candidate_id'],'unresolved_parent_ancestor_id':parent['parent_id'],'parent_recorded_optimizer_unique_rows':parent['measurement']['optimizer_rows_unique'],'parent_recorded_scored_rows':parent['measurement']['scored_rows'],'eligible_pool_reported_rows':child['eligible_pool_statistics']['rows'],'complete_exposure_ledger_proved':False,'heldout_pair_admission':False,'blocking_missing_evidence':gaps,'model_quality_proved':False}

EXPECTED_TENSORS={'model.act_head.2.A':[1,64],'model.act_head.2.B':[2,1],
 'model.scorer.1.A':[2,768],'model.scorer.1.B':[4,2],
 'model.scorer.3.A':[1,768],'model.scorer.3.B':[1,1]}
STAGE_DEPENDENCIES={
 'scorer.1_input':(),
 'scorer.3_input':('model.scorer.1.A','model.scorer.1.B'),
 'act_head.2_input':('model.scorer.1.A','model.scorer.1.B','model.scorer.3.A','model.scorer.3.B')}

def tensor_identities(raw):
 need(len(raw)>=8,'SAFETENSOR_PREFIX');n=struct.unpack('<Q',raw[:8])[0]
 need(0<n<=len(raw)-8,'HEADER_BOUND');h=decode(raw[8:8+n]);payload=raw[8+n:]
 need(set(h)==set(EXPECTED_TENSORS),'SIX_TENSOR_LAYOUT');cursor=0;out={}
 for name in sorted(h,key=lambda k:h[k]['data_offsets'][0]):
  item=h[name];lo,hi=item['data_offsets']
  need(item['dtype']=='F32' and item['shape']==EXPECTED_TENSORS[name],'ACTUAL_TENSOR_SHAPE')
  need(type(lo) is int and type(hi) is int and lo==cursor and hi-lo==4*math.prod(item['shape']) and hi<=len(payload),'CONTIGUOUS_EXTENT')
  raw_words=payload[lo:hi];need(all(math.isfinite(x[0]) for x in struct.iter_unpack('<f',raw_words)),'FINITE_ADAPTER_WORDS')
  out[name]={'bytes':len(raw_words),'sha256':sha(raw_words),'dtype':'F32','shape':item['shape']};cursor=hi
 need(cursor==len(payload)==9516,'EXACT_PAYLOAD');return out

def cache_parameter_preflight(stage,before,after):
 need(stage in STAGE_DEPENDENCIES and set(before)==set(after)==set(EXPECTED_TENSORS),'FIXED_DEPENDENCY_GRAPH')
 changed=[k for k in STAGE_DEPENDENCIES[stage] if before[k]!=after[k]]
 return {'stage':stage,'changed_upstream_adapter_tensors':changed,
  'adapter_prefix_compatible':not changed,'actual_cache_reuse_admitted':False,
  'additional_required_evidence':['ACTUAL_CAPTURED_INPUT_BYTES','EXACT_FULL_TOKENIZED_INPUT_AND_MASK',
   'FROZEN_BASE_AND_ORIGINAL_SOURCE','MATCHED_BACKEND_DTYPE_GRAD_AND_BATCH_MODE'],
  'quality_proved':False}
