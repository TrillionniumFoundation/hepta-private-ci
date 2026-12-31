"""Replay historical real-Laya receipts and adapters; never execute a model."""
import argparse,collections,gzip,hashlib,json,math,os,platform,struct,sys,time
from fractions import Fraction
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
sys.dont_write_bytecode=True
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':sha(b)}
def readj(p):return json.loads(p.read_bytes())
def emit(p,value):
 raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 return {'bytes':len(raw),'sha256':sha(raw)}
def tensor_file(path,expected):
 raw=path.read_bytes();need(sha(raw)==expected,'adapter SHA')
 size=struct.unpack('<Q',raw[:8])[0];need(0<size<4096,'small safetensors header')
 header=json.loads(raw[8:8+size]);data=raw[8+size:];out={};spans=[]
 for name,desc in header.items():
  if name=='__metadata__':continue
  need(desc['dtype']=='F32' and len(desc['shape'])==2,'exact F32 matrix adapters')
  n=math.prod(desc['shape']);start,end=desc['data_offsets']
  need(end-start==4*n and 0<=start<=end<=len(data),'adapter extent')
  values=struct.unpack('<'+'f'*n,data[start:end]);need(all(map(math.isfinite,values)),'finite adapter')
  out[name]={'shape':desc['shape'],'values':values,'bytes':data[start:end]};spans.append((start,end))
 need(sorted(spans)[0][0]==0 and sorted(spans)[-1][1]==len(data),'complete tensor payload')
 need(all(a[1]==b[0] for a,b in zip(sorted(spans),sorted(spans)[1:])),'no tensor overlap or hole')
 return out
def effective(tensors,prefix):
 a=tensors[prefix+'.A'];b=tensors[prefix+'.B'];rank,cols=a['shape'];rows,rank2=b['shape'];need(rank==rank2,'LoRA rank')
 av=list(map(Fraction.from_float,a['values']));bv=list(map(Fraction.from_float,b['values']))
 return [[sum((bv[i*rank+k]*av[k*cols+j] for k in range(rank)),Fraction()) for j in range(cols)] for i in range(rows)]
def vector_stats(values):
 squared=sum((v*v for v in values),Fraction());maximum=max(map(abs,values),default=Fraction())
 return {'coordinates':len(values),'nonzero_exact':sum(v!=0 for v in values),
   'squared_norm_exact':{'numerator':str(squared.numerator),'denominator':str(squared.denominator)},
   'Frobenius_norm':math.sqrt(float(squared)),'max_abs':float(maximum)}
def adapter_comparison(parent,child):
 result={}
 for prefix in ('model.scorer.1','model.scorer.3','model.act_head.2'):
  cv=[x for row in effective(child,prefix) for x in row]
  present=prefix+'.A' in parent
  pv=[x for row in effective(parent,prefix) for x in row] if present else [Fraction()]*len(cv)
  need(len(pv)==len(cv),'parent candidate shape')
  dv=[c-p for p,c in zip(pv,cv)]
  factors={}
  for letter in ('A','B'):
   name=prefix+'.'+letter
   if present:
    pb,cb=parent[name]['bytes'],child[name]['bytes'];need(len(pb)==len(cb),'factor shape')
    factors[letter]=sum(pb[i:i+4]!=cb[i:i+4] for i in range(0,len(pb),4))
   else:factors[letter]=None if letter=='A' else sum(v!=0 for v in child[name]['values'])
  result[prefix]={'parent_adapter_present':present,'parent_cumulative_ideal_BA':vector_stats(pv),
     'candidate_cumulative_ideal_BA':vector_stats(cv),'this_job_ideal_BA_delta':vector_stats(dv),
     'factor_changed_word_counts':factors,'missing_parent_baseline':'ZERO_B_EFFECT_ONLY_A_INITIALIZATION_NOT_RECONSTRUCTED' if not present else None}
 return result
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
 start,cpu=time.monotonic(),time.process_time();root=args.root.resolve();out=args.out
 need(not out.exists(),'fresh replay output');out.mkdir(mode=0o700)
 c=readj(root/'CANDIDATE.private.json');parent=readj(root/'PARENT.private.json');job=readj(root/'JOB.private.json');e=readj(root/'PINNED_ROWS.private.json')
 need(pin(root/'CANDIDATE.private.json')['sha256']=='4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9','actual candidate')
 need(pin(root/'PARENT.private.json')['sha256']==job['parent_manifest_sha256'],'actual parent')
 need(pin(root/'JOB.private.json')['sha256']==e['job']['sha256'],'bound job')
 sourcepins={}
 for path in sorted((root/'historical_source').glob('*.py')):
  if path.name=='__init__.py':need(path.read_bytes()==b'','empty capsule package');continue
  sourcepins[path.name]=pin(path);need(sourcepins[path.name]['sha256']==job['runtime_sha256']['learn/laya_cell/'+path.name],'historical source binding '+path.name)
 sys.path.insert(0,str(root))
 from historical_source.integrity import digest
 from historical_source.resident_row_accounting import row_id
 from historical_source import resident_price_calibration_v3 as calibration
 from historical_source import resident_parent_calibration as comparator
 from historical_source import resident_price_baselines as baselines
 import numpy as np
 need(digest({k:v for k,v in c.items() if k!='candidate_id'})==c['candidate_id'],'candidate semantic identity')
 need(digest({k:v for k,v in parent.items() if k!='candidate_id'})==parent['candidate_id']==c['parent_id'],'parent semantic identity')
 rows=e['price_rows'];ids=[row_id(r) for r in rows];need(len(ids)==len(set(ids))==32 and set(ids)==set(job['training_row_ids']),'same32 rows')
 families=[c[k] for k in ('parent_price_forward_receipts','initial_child_price_forward_receipts','final_price_raw_forward_receipts')]
 for receipts in families:
  need([r['training_row_id'] for r in receipts]==ids,'exact original receipt order')
  need(all(r['price_input_id']==digest(row['state']) and r['price_input_profile']=='LEGACY_RAW_CAUSAL_QUOTES_V1' for r,row in zip(receipts,rows)),'same raw input binding')
 parent_raw,initial_raw,child_raw=[[r['raw_probs'] for r in family] for family in families]
 need(parent_raw==initial_raw,'zero step same input and parent output exact')
 target=[r['target_class'] for r in rows];base=c['price_baselines'];baselines.validate(base)
 protocol={'schema':'hepta.wsp.real-laya-readonly-replay-protocol.v1','same_seen_TRAIN_rows':32,
   'fits':'two frozen official FLOAT64 closed-form Brier fits; no hyperparameter search',
   'job_historical_release':Path(job['runtime_directory']).name,'source_pins':sourcepins,
   'candidate':pin(root/'CANDIDATE.private.json'),'parent':pin(root/'PARENT.private.json'),
   'rows':pin(root/'PINNED_ROWS.private.json'),'new_model_forwards':0,'new_training_steps':0,
   'new_independent_rows':0,'new_holdout':False,'production_writes':0,
   'LoRA_math_scope':'exact rational products of stored F32 factors; not a claim of bitwise GPU materialized-head equivalence'}
 emit(out/'PROTOCOL.public.json',protocol)
 before=time.process_time()
 fitted_child=calibration.fit(rows,child_raw,cutoff_ms=job['window']['training_end_ms'],parent_id=job['parent_id'],
                            adapter_sha256=c['adapter_sha256'],price_baselines=base)
 child_fit_cpu=time.process_time()-before
 need(fitted_child==c['price_calibration'] and digest(fitted_child)==digest(c['price_calibration']),'full child profile exact replay')
 before=time.process_time()
 fitted_comparator=comparator.freeze(job,rows,families[0],parent,base)
 parent_fit_cpu=time.process_time()-before
 need(fitted_comparator==c['parent_calibration_comparator'] and digest(fitted_comparator)==digest(c['parent_calibration_comparator']),'full parent comparator exact replay')
 fitted_parent=fitted_comparator['calibration']
 measured=calibration.training_measurement(fitted_child,child_raw,rows)
 need(measured==c['price_calibration_training_measurement'],'entire recorded calibration training measurement replay')
 prob={'raw_parent':parent_raw,'raw_initial_child':initial_raw,'raw_child':child_raw,
       'calibrated_parent':[calibration.apply(fitted_parent,r) for r in parent_raw],
       'calibrated_child':[calibration.apply(fitted_child,r) for r in child_raw],
       'train_prior':[fitted_child['train_prior_probs'][:] for _ in rows],'uniform':[[1/7]*7 for _ in rows]}
 scores={name:[baselines.probability_metrics(r,y) for r,y in zip(values,target)] for name,values in prob.items()}
 metrics={name:{'mean_brier':sum(x['brier'] for x in v)/32,'mean_nll':sum(x['nll'] for x in v)/32,'hits':sum(x['hit'] for x in v)} for name,v in scores.items()}
 pairs={}
 for a,b in (('raw_child','raw_parent'),('calibrated_child','calibrated_parent'),('calibrated_child','train_prior'),('calibrated_parent','train_prior')):
  diff=[x['brier']-y['brier'] for x,y in zip(scores[a],scores[b])]
  pairs[a+'_minus_'+b]={'mean_brier_difference':sum(diff)/32,'brier_improved_rows':sum(x<0 for x in diff),
      'brier_worsened_rows':sum(x>0 for x in diff),'brier_equal_rows':sum(x==0 for x in diff),
      'mean_nll_difference':metrics[a]['mean_nll']-metrics[b]['mean_nll'],'hit_difference':metrics[a]['hits']-metrics[b]['hits']}
 price_steps=c['steps'];act_steps=c['action_phase']['steps']
 need(len(price_steps)==64 and all(s['applied'] for s in price_steps),'64 applied PRICE steps')
 need(len(act_steps)==80 and all(s['applied'] for s in act_steps),'80 applied ACT steps')
 price_count=collections.Counter(i for s in price_steps for i in s['training_row_ids'])
 act_count=collections.Counter(i for s in act_steps for i in s['closed_action_row_ids'])
 need(set(price_count)==set(ids) and set(price_count.values())=={4},'32 PRICE rows repeated four times')
 action_rows=e['action_rows'];act_ids=[r['row_id'] for r in action_rows]
 need(len(set(act_ids))==40 and set(act_count)==set(act_ids) and set(act_count.values())=={4},'40 ACT rows repeated four times')
 need(not set(ids)&set(act_ids),'PRICE and ACT identities disjoint')
 need(all(type(r['parent_correct']) is bool and r['parent_correct']==(max(range(7),key=lambda k:r['frozen_parent_probs'][k])==r['target_class']) for r in action_rows),'saved original parent correctness labels')
 epoch_loss=[]
 for epoch in range(1,5):
  selected=[s for s in act_steps if s['epoch']==epoch];need(len(selected)==20,'ACT epoch batch count')
  epoch_loss.append({'epoch':epoch,'steps':20,'mean_online_preupdate_loss':sum(s['action_loss'] for s in selected)/20,
    'not_frozen_epoch_endpoint_reevaluation':True})
 parent_tensors=tensor_file(root/'PARENT_ADAPTER.private.safetensors',parent['adapter_sha256'])
 child_tensors=tensor_file(root/'CANDIDATE_ADAPTER.private.safetensors',c['adapter_sha256'])
 need(sum(len(t['values']) for t in child_tensors.values())==2379,'real candidate factor count')
 factor_result=adapter_comparison(parent_tensors,child_tensors)
 normalized_parent=np.asarray([calibration._probabilities(x) for x in parent_raw],dtype=np.float64)
 normalized_child=np.asarray([calibration._probabilities(x) for x in child_raw],dtype=np.float64)
 delta=normalized_child-normalized_parent;mean_delta=delta.mean(axis=0);centered_delta=delta-mean_delta
 total_energy=float((delta*delta).sum());marginal_energy=float(32*(mean_delta*mean_delta).sum());conditional_energy=float((centered_delta*centered_delta).sum())
 need(abs(total_energy-marginal_energy-conditional_energy)<1e-14,'mean conditional orthogonal decomposition')
 formula={}
 for label,profile in (('parent',fitted_parent),('child',fitted_child)):
  a,b,w=profile['quadratic_numerator'],profile['quadratic_denominator'],profile['model_weight']
  predicted=metrics['train_prior']['mean_brier']-(2*w*a-w*w*b)/32
  actual=metrics['calibrated_'+label]['mean_brier']
  need(abs(predicted-actual)<2e-15,'closed-form objective numerical identity')
  means=np.asarray(prob['calibrated_'+label]).mean(axis=0)
  formula[label]={'weight':w,'weight_max':profile['model_weight_max'],'quadratic_numerator':a,'quadratic_denominator':b,
   'Brier_from_quadratic':predicted,'Brier_actual_apply':actual,'absolute_identity_error':abs(predicted-actual),
   'max_training_mean_minus_prior':float(np.max(np.abs(means-np.asarray(profile['train_prior_probs']))))}
 private={'schema':'hepta.wsp.real-laya-row-replay.private.v1','training_row_ids':ids,'target_classes':target,'probabilities':prob,'scores':scores}
 private_pin=emit(out/'PAIRED_ROWS.private.json',private)
 need('torch' not in sys.modules,'no model framework imported')
 for name,identity in sourcepins.items():need(pin(root/'historical_source'/name)==identity,'source unchanged during replay')
 def ny(ms):return datetime.fromtimestamp(ms/1000,ZoneInfo('America/New_York')).isoformat()
 raw_gain=metrics['raw_parent']['mean_brier']-metrics['raw_child']['mean_brier']
 calibrated_gain=metrics['calibrated_parent']['mean_brier']-metrics['calibrated_child']['mean_brier']
 result={'schema':'hepta.wsp.real-laya-readonly-replay-result.v1','passed':True,
  'candidate_manifest':pin(root/'CANDIDATE.private.json'),'candidate_id':c['candidate_id'],'job_container_id':'c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286',
  'parent_id':parent['candidate_id'],'parent_manifest':pin(root/'PARENT.private.json'),
  'candidate_created_New_York':ny(c['created_at_ms']),'training_cutoff_New_York':ny(c['trained_until_ms']),
  'PRICE_anchor_first_New_York':ny(min(r['anchor_ms'] for r in rows)),'PRICE_anchor_last_New_York':ny(max(r['anchor_ms'] for r in rows)),
  'ACT_anchor_first_New_York':ny(min(r['anchor_ms'] for r in action_rows)),'ACT_anchor_last_New_York':ny(max(r['anchor_ms'] for r in action_rows)),
  'actual_row_binding':e['row_summary'],'exact_replay':{'child_full_calibration_profile':True,'parent_full_comparator':True,'recorded_child_training_measurement':True,
    'zero_step_parent_initial_child_raw_probabilities':True,'same_input_profiles':True,'same_unique_rows_and_calibration_budget':True},
  'metrics_on_same_32_seen_TRAIN_rows':metrics,'paired_comparisons':pairs,'closed_form_identities':formula,
  'raw_Brier_training_improvement':raw_gain,'matched_calibration_Brier_training_improvement':calibrated_gain,
  'calibrated_to_raw_improvement_ratio':calibrated_gain/raw_gain if raw_gain else None,
  'probability_update_decomposition':{'squared_Frobenius_total':total_energy,'mean_component':marginal_energy,'centered_component':conditional_energy,
      'mean_component_fraction':marginal_energy/total_energy if total_energy else None,'scope':'normalized saved output probabilities; not hidden states or weight attribution'},
  'PRICE_accounting':{'unique_rows':32,'presentations':sum(price_count.values()),'optimizer_steps':64,'epochs':4,'per_row_presentations':4,
    'frozen_endpoint_curve':c['learning_curve']['checkpoints'],'teacher_rows':sum(s['teacher_rows'] for s in price_steps)},
  'ACT_accounting':{'unique_rows':40,'presentations':sum(act_count.values()),'optimizer_steps':80,'epochs':4,'per_row_presentations':4,
    'correct':20,'wrong':20,'recorded_temperature':c['action_training_profile']['action_temperature_training_only'],
    'online_loss_by_epoch':epoch_loss,'final_per_row_action_logits_persisted':False,
    'reported_execution':c['action_phase_diagnostics']['measured_execution']},
  'weight_scope':{'dtype':'F32','stored_trainable_factors':2379,'reported_changed_factors':c['changed_parameters'],
    'reported_effective_changed_coordinates':c['effective_changed_coordinates'],'per_layer_exact_ideal_factor_products':factor_result,
    'ideal_BA_not_bitwise_GPU_forward_or_quantized_native_weight':True,'last_PRICE_effective_norm_receipt':price_steps[-1]['norm'],
    'last_ACT_effective_norm_receipt':act_steps[-1]['norm'],'parent_scorer_adapter_already_nonzero':any(factor_result[k]['parent_cumulative_ideal_BA']['nonzero_exact']>0 for k in ('model.scorer.1','model.scorer.3')),
    'missing_parent_ACT_A_update_count_not_claimed':True},
  'lineage':{'artifact_generation':c['generation'],'mode':c['training_lineage']['mode'],
    'completed_jobs_are_cumulative_updates':c['training_lineage']['completed_jobs_are_cumulative_updates'],
    'optimizer_reset_each_job':c['training_lineage']['optimizer_reset_each_job'],'optimizer_reset_between_epochs':False,
    'optimizer_state_restored':False,'meaning':'this job starts from configured inherited parent; generation is not a count of chained successful weight updates'},
  'cache_evidence':{'artifact_files':e['candidate_artifact_files'],'gpu_tmp_entries':e['gpu_tmp_entries'],
    'no_activation_artifact_in_examined_locations':True,'historical_PRICE_cache':'job-memory captured scorer input; scorer still recomputed; released before ACT',
    'historical_ACT_cache':'job-memory full ACT input conditioned on final PRICE; 20 encoder calls for 80 head calls',
    'search_scope':e['cache_search_scope'],'saved_7_class_probabilities_are_not_hidden_features':True},
  'cost':{'official_child_closed_form_fit_CPU_seconds':child_fit_cpu,'official_parent_comparator_fit_CPU_seconds':parent_fit_cpu,
    'replay_main_CPU_seconds':time.process_time()-cpu,'replay_main_wall_seconds':time.monotonic()-start,
    'historical_full_training_job_wall_seconds':c['wall_seconds'],'historical_training_and_measurement_wall_seconds':c['training_diagnostics']['continuous_episode']['training_and_measurement_seconds'],
    'historical_ACT_wall_seconds':c['action_phase_diagnostics']['measured_execution']['wall_seconds'],
    'scope_warning':'CPU replay of already-saved receipts is not a speed comparison with a full GPU PRICE+ACT training and measurement job'},
  'runtime':{'python':platform.python_version(),'numpy':np.__version__,'torch_imported':False},
  'paired_private_artifact':private_pin,'new_model_forwards':0,'new_training_steps':0,'new_independent_rows':0,'held_out':False,
  'new_weight_edits':0,'production_writes':0,'financial_return_or_future_quality_proven':False}
 result_pin=emit(out/'RESULT.public.json',result)
 print(json.dumps({'passed':True,'result':result_pin,'metrics':metrics,'matched_calibration_Brier_training_improvement':calibrated_gain,
  'row_counts':e['row_summary'],'cost':result['cost']},sort_keys=True),flush=True)
if __name__=='__main__':main()
