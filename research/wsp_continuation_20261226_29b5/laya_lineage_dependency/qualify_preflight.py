"""Fixed metadata/actual-small-parameter controls; no model inference."""
from pathlib import Path
import argparse,copy,hashlib,json,sys,time,traceback
import lineage_dependency_preflight as core
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
 start=time.process_time();wall=time.monotonic();rp=Path(a.request);r=core.decode(rp.read_bytes());root=rp.parent;out=Path(a.output);out.mkdir(exist_ok=False)
 def save(n,o):
  raw=(json.dumps(o,sort_keys=True,indent=2)+'\n').encode();(out/n).write_bytes(raw);return pin(raw)
 data={};rows=[];failure=None;episode=None;dependencies={}
 try:
  for n,it in r['files'].items():
   data[n]=(root/n).read_bytes();core.need(pin(data[n])==it,'FROZEN_FILE '+n)
  job,child,parent=(data['received/'+n] for n in ('CURRENT_JOB.private.json','CURRENT_CANDIDATE.private.json','PARENT_MANIFEST.private.json'))
  episode=core.audit_episode(job,child,parent);save('KNOWN_EXPOSURE.private.json',episode)
  core.need(episode['current_episode_metadata_consistent'] is True and episode['complete_exposure_ledger_proved'] is False and episode['heldout_pair_admission'] is False,'AUTHENTIC_INCOMPLETE')
  rows.append({'case':'actual_episode_consistent_but_incomplete','passed':True,'actual_input':True})
  def modified_child(mutator):
   c=core.decode(child);mutator(c);c['candidate_id']=core.digest({k:v for k,v in c.items() if k!='candidate_id'});return core.canonical(c)
  changed_job=core.decode(job);changed_job['parent_id']='0'*64
  negatives=[('wrong_parent',core.canonical(changed_job),child,'PARENT_ROLE_BINDING'),
   ('missing_saved_price_receipt',job,modified_child(lambda c:c['final_price_raw_forward_receipts'].pop()),'PRICE_FORWARD_IDS'),
   ('changed_epoch_order',job,modified_child(lambda c:c['steps'][16].update(training_row_ids=c['steps'][1]['training_row_ids'])),'PRICE_REPEAT_ORDER')]
  for label,j,c,want in negatives:
   try:core.audit_episode(j,c,parent)
   except ValueError as exc:core.need(str(exc)==want,'EXPECTED_REJECTION '+label);rows.append({'case':label,'passed':True,'actual_input':False,'rejection':str(exc)})
   else:raise ValueError('MUTATION_ACCEPTED '+label)
  claimed=core.decode(job);claimed['claimed_complete_exposure_coverage']=True;claimed['claimed_holdout_passed']=True
  ignored=core.audit_episode(core.canonical(claimed),child,parent);core.need(ignored['complete_exposure_ledger_proved'] is False and ignored['heldout_pair_admission'] is False,'SELF_ASSERTION_NOT_EVIDENCE')
  rows.append({'case':'extra_self_assertion_does_not_complete_exposure','passed':True,'actual_input':False})
  before=core.tensor_identities(data['parameter_inputs/CURRENT_CANDIDATE.safetensors']);after=core.tensor_identities(data['parameter_inputs/SCORER_PARENT_ACT_CURRENT.diagnostic.safetensors'])
  act=[n for n in before if n.startswith('model.act_head.')];core.need(all(before[n]==after[n] for n in act),'ACT_TWO_TENSORS_IDENTICAL')
  for stage in core.STAGE_DEPENDENCIES:dependencies[stage]=core.cache_parameter_preflight(stage,before,after)
  core.need(dependencies['scorer.1_input']['adapter_prefix_compatible'] is True,'FROZEN_UPSTREAM_PARAM_CONTROL')
  core.need(len(dependencies['scorer.3_input']['changed_upstream_adapter_tensors'])==2,'SCORER3_DEPENDENCY')
  core.need(len(dependencies['act_head.2_input']['changed_upstream_adapter_tensors'])==4,'PRICE_ACT_DEPENDENCY')
  core.need(all(d['actual_cache_reuse_admitted'] is False for d in dependencies.values()),'MISSING_ACTIVATION_NOT_ADMITTED')
  rows.append({'case':'identical_ACT_tensors_do_not_permit_stale_ACT_hidden','passed':True,'actual_input':True,'changed_PRICE_upstream_tensors':4})
  same=core.cache_parameter_preflight('act_head.2_input',before,before)
  core.need(same['adapter_prefix_compatible'] is True and same['actual_cache_reuse_admitted'] is False,'SAME_WEIGHT_NO_CAPTURE')
  rows.append({'case':'same_weights_do_not_manufacture_activation_artifact','passed':True,'actual_input':True})
  core.need('torch' not in sys.modules and 'numpy' not in sys.modules,'NO_MODEL_RUNTIME_IMPORT')
  for n,it in r['files'].items():core.need(pin((root/n).read_bytes())==it,'INPUT_UNCHANGED '+n)
 except BaseException as e:
  failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()};save('FAILURE.private.json',failure)
 report={'schema':'hepta.laya.lineage-dependency-qualification.v1','completed':failure is None and len(rows)==7,'request':pin(rp.read_bytes()),'cases':rows,'parameter_dependency_results':dependencies,'PRICE_known_unique_ids':None if episode is None else episode['PRICE_unique_ids'],'PRICE_presentations':None if episode is None else episode['PRICE_presentations'],'ACT_known_unique_ids':None if episode is None else episode['ACT_unique_ids'],'ACT_presentations':None if episode is None else episode['ACT_presentations'],'complete_exposure_ledger_proved':False,'actual_hidden_capture_available':False,'unseen_paired_quality_evaluation_admitted':False,'new_model_calls':0,'new_GPU_calls':0,'new_native_calls':0,'new_dataset_or_world_samples':0,'checkpoint_writes':0,'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall,'failure':failure}
 save('RESULT.public.json',report);print(json.dumps({'completed':report['completed'],'cases':len(rows),'CPU_seconds':report['CPU_seconds'],'result':pin((out/'RESULT.public.json').read_bytes())}))
 if failure is not None:raise SystemExit(1)
if __name__=='__main__':main()
