"""A single bounded saved-data range analysis with complete member mappings."""
import time,traceback
from fractions import Fraction as F
from value_io import need,checked_file
from durability import DurableEvidence
from contract import KEY,STATUS,SCHEMA,EXPECTED,load_support
from ranges import PartitionPair,LAWS,ACTIONS,export_partition
from case_rows import consume
def run(p,pin,guard,denied):
 cpu0=time.process_time();wall0=time.monotonic()
 out=DurableEvidence(p['scientific_output_root'],p['limits']['child_output_bytes'],p['limits']['file_bytes'])
 counts={k:0 for k in EXPECTED};errors=[];partial={};inp=None;active=None;complete=False;summary=None
 def budget():
  need(time.process_time()<p['limits']['worker_process_cpu_stop_seconds'],'whole worker CPU bound')
  need(time.monotonic()-wall0<p['limits']['worker_wall_stop_seconds'],'whole worker wall bound')
 try:
  out.json('INTENT.json',dict(scientific_key=KEY,protocol=pin,guard=guard,
   no_new_model_or_value_functions=True,necessary_error_bounds_only=True))
  support,inp=load_support(p);pair=PartitionPair()
  for rec in support['cases']:
   budget();active=dict(ordinal=rec['ordinal'],case_id=rec['case_id'],phase='saved_rows')
   name=rec['world']['name']
   need(all(inp.pins[name][k]==rec['world'][k] for k in ('name','bytes','sha256')),'same frozen world')
   raw=inp.obj(name);counts['world_JSON_parses']+=1
   out.event(dict(kind='CASE_BEGIN',active=active,states=rec['states'],counts=counts))
   consume(rec,raw,pair,out,counts,budget);counts['worlds_completed']+=1
   out.event(dict(kind='CASE_COMPLETE',active=active,counts=counts,
    H_groups=len(pair.h_groups),H_tick_groups=len(pair.tick_groups)))
  for key,value in EXPECTED.items():need(counts[key]==value,'complete frozen work count '+key)
  refinement_checks=pair.check_refinement()
  summary={}
  for name,groups in [('H48_exact_words',pair.h_groups),('H48_exact_words_and_tick',pair.tick_groups)]:
   budget();out.event(dict(kind='EXPORT_BEGIN',partition=name,groups=len(groups)))
   summary[name]=export_partition(name,groups,out,budget)
   out.event(dict(kind='EXPORT_COMPLETE',partition=name))
  for law in LAWS:
   for action in ACTIONS:
    a=summary['H48_exact_words']['per_law'][law][str(action)]
    b=summary['H48_exact_words_and_tick']['per_law'][law][str(action)]
    need(F(b['maximum_target_range_exact'])<=F(a['maximum_target_range_exact']),'refinement maximum cannot increase')
  for action in ACTIONS:
   a=summary['H48_exact_words']['joint_two_law'][str(action)]
   b=summary['H48_exact_words_and_tick']['joint_two_law'][str(action)]
   need(F(b['maximum_target_range_exact'])<=F(a['maximum_target_range_exact']),'joint refinement maximum cannot increase')
  summary['refinement_range_checks']=refinement_checks
  summary['witness_columns']=['case_ordinal','state_index','tick','reference_law']
  summary['case_metadata']=[{k:r[k] for k in ('ordinal','case_id','source_group_key','states','root')} for r in support['cases']]
  out.json('REPRESENTATION_RANGE_SUMMARY.json',summary)
  checked_file(pin)
  for item in p['source_pins'].values():checked_file(item)
  for item in p['all_input_pins']:checked_file(item)
  complete=True
 except BaseException as error:
  errors.append(dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
 finally:
  if inp is not None:inp.close()
  try:
   out.event(dict(kind='TERMINAL',scientific_completed=complete,counts=counts,active=active,errors=errors,denied_events=list(denied)))
   out.finish('EVENTS.jsonl')
  except BaseException as error:errors.append(dict(phase='terminal_event',error=repr(error)))
  partial.update(out.close_open())
 ok=complete and not errors and not denied and not partial
 result=dict(schema=SCHEMA,scientific_key=KEY,protocol=pin,
  status=STATUS if ok else 'FAILED_OR_INCOMPLETE_REPRESENTATION',scientific_completed=ok,
  counts=counts,completed_worlds=counts['worlds_completed'],errors=errors,partial_streams=partial,
  denied_events=list(denied),active=active,necessary_error_bound_only=True,
  policy_value_improvement_claimed=False,shared_linear_head_feasibility_claimed=False,
  all_worlds_already_exposed=True,Fresh6_read=False,new_deployment_admission=False,
  original_B49_endpoint_rejections_retained=True,automatic_retry=False,
  worker_cpu_increment_seconds=time.process_time()-cpu0,worker_process_cpu_total_seconds=time.process_time(),
  worker_wall_seconds=time.monotonic()-wall0,parent_wait4_cost_required=True)
 if summary is not None:result['summary']=summary
 out.json('RESULT.json',result)
 out.json('OUTPUT_MANIFEST.json',dict(files=list(out.records.values()),manifest_excludes_itself=True,
  total_recorded_bytes=out.total,partial_streams=partial))
 return result
