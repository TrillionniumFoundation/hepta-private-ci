"""Actual 7x(24 joint +16 Direct) complete target-free hard output tables."""
from pathlib import Path
import gc
from new7_common import *
import modal_finite_table as table
import mm4_direct
from pe_public import load_row

def run(freeze,admitted,models,reg,*,output,sha,guard):
 out=Path(output);out.mkdir(mode=0o700,exist_ok=False);phases=out/'phases';phases.mkdir()
 price=fee_policy(freeze);inputs={};predictions={};opened=rec=None
 try:
  for i,e in enumerate(EPISODES):
   guard()
   opened,rec=phase(phases,'new7_public_%02d'%i,cost(decode=4),17,sha)
   public=load_row(admitted,i,recorder=rec)
   pref=opened.close(rec,expected_named=17);opened=rec=None
   p=public['packet'];k=len(modal_actuators.selected_positions(p,0,0))
   if p.identity!=reg['cohort_weights'][i]['observation_identity']:raise ValueError('Original G observation binding')
   if tuple(len(modal_actuators.selected_positions(p,m,0)) for m in (1,2,3))!=(768,8000,6144):
    raise ValueError('Exact numeric missing geometry')
   inputs[e]={'phase':pref,'observation_identity':p.identity,'window_identity':public['window_identity'],
    'participant_id':PARTICIPANTS[i],'alpha':reg['cohort_weights'][i]}
   predictions[e]={};upper=work('joint',k)
   for name in CANDIDATES:
    guard();expected=work(name,k);count=named(name);pid='new7_%02d_%s'%(i,name)
    if any(expected[x]>upper[x] for x in expected):raise ValueError('Same allowed upper work ceiling')
    opened,rec=phase(phases,pid,expected,count,sha,upper=upper)
    rec.snapshot('new7.predeclared_candidate_row',{'candidate':name,'checkpoint':reg['candidates'][name],
     'packet_identity':p.identity,'declared_actual_work':expected,'shared_upper_work':upper,
     'expected_named':count,'training_updates':0,'target_reads':0})
    if name=='joint':
     row=table.generate_row(models['base'],models['owners'][name],models['critics'][name],
      public['embedding'],p,models['kernel'],inverse_temperature=4.,recorder=rec)
    else:row=mm4_direct.generate_row(models['base'],models['owners'][name],public['embedding'],p,recorder=rec)
    if (tuple(row['emitted'])!=keys(name) or tuple(row['frames'])!=keys(name)
        or row['metadata']['target_reads']!=0 or row['identity']!=digest(row['metadata'])
        or len(rec.rows)!=count or rec.reserved!=expected or rec.returned_work!=expected or rec.failed):
     raise ValueError('Full original table and exact successful work matrix')
    receipt=rec.snapshot('new7.complete_candidate_row',row)
    words=policy_words(row,name)
    rec.snapshot('new7.fixed_input_only_policy_and_event_law',words)
    fees=mm4_fees.record(p,mm4_fees.per_row(p,price),price)
    if project(fees)!=reg['per_row_fees'][i]:raise ValueError('Pre-G frozen exact fee words')
    rec.snapshot('new7.frozen_fee_contract',fees)
    ref=opened.close(rec,expected_named=count)
    predictions[e][name]={'phase':ref,'row_identity':row['identity'],'row_receipt':receipt,
     'metadata':row['metadata'],'policy_words':words,'fees':project(fees),
     'declared_actual_work':expected,'shared_upper_work':upper,
     'actual_npz':reg['candidates'][name]['npz'],'primary_static_mask':15 if name=='direct' else None}
    opened=rec=None;del row;gc.collect()
   del public
  owners_after(models,reg)
  if len({x['observation_identity'] for x in inputs.values()})!=7:raise ValueError('Seven distinct admitted rows')
  total=sum(x['phase']['counts']['named_calls'] for x in inputs.values())+sum(x['phase']['counts']['named_calls'] for r in predictions.values() for x in r.values())
  if total!=5271:raise ValueError('Exact7x(17+514+222) named calls')
  closure={'schema':'ndu.new7.actual-complete-generation-seal.v1','source_manifest_sha256':sha,
   'registration_identity':digest(reg),'episodes':EPISODES,'participants':PARTICIPANTS,
   'cohort_weights':reg['cohort_weights'],'inputs':inputs,'predictions':predictions,
   'bundles':280,'payloads':1120,'phases':21,'named_calls':5271,
   'new_physical_ticks':896,'new_actor_calls':56,'new_kernel_calls':56,
   'new_foundation_encoder_calls':0,'new_native_C0_calls':0,
   'training_reselection_DP_LP_VJP_FD':0,'scientific_private_target_reads':0,
   'all16_static_are_diagnostics_Direct_primary_static15':True,
   'joint_policy_and_event_law_fixed_before_target':True,'sampled_deployment_not_claimed':True}
  result={'schema':'ndu.new7.target-free-generation-return.v1','passed':True,
   'closure':closure,'closure_identity':digest(closure),'original_input_plan_identity':reg['preparation_plan_identity'],
   'original_model_freeze_identity':freeze['identity'],'actual_candidates':reg['candidates'],
   'independent_whole_payload_readback_still_required':True,'T_access_permitted':False}
  save(out/'GENERATION_RETURN.json',result)
  return result
 except BaseException as exc:
  if opened is not None:
   opened.note_failure(exc)
   try:opened.close(rec,expected_named=rec.max_calls)
   except BaseException as err:exc.add_note('Close failed: '+repr(err))
  save(out/'FAILED_PREFIX.json',{'error':(type(exc).__name__,str(exc)),'inputs':inputs,'predictions':predictions,
   'scientific_target_reads':0,'automatic_retry':False})
  raise
