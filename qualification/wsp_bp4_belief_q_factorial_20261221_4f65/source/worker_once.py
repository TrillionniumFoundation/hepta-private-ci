"""One complete diagnostic factorial using saved BP4 outputs, never a new model."""
import time, traceback
from value_io import need, checked_file
from durability import DurableEvidence
from contract import KEY, SCHEMA, STATUS, EXPECTED, load_support
from case_work import evaluate_case
from factorial_summary import aggregate

def run(p,protocol_pin,guard,denied):
 cpu0=time.process_time();wall0=time.monotonic()
 out=DurableEvidence(p['scientific_output_root'],p['limits']['child_output_bytes'],p['limits']['file_bytes'])
 counts={key:0 for key in EXPECTED};counts['selected_future_difference_edge_products']=0
 reports=[];errors=[];partial={};inp=None;active=None;complete=False;summary=None
 def budget():
  need(time.process_time()<p['limits']['worker_process_cpu_stop_seconds'],'whole worker CPU bound')
  need(time.monotonic()-wall0<p['limits']['worker_wall_stop_seconds'],'whole worker wall bound')
 try:
  out.json('INTENT.json',dict(scientific_key=KEY,protocol=protocol_pin,
    maximum_new_policy_action_families=6,maximum_new_neural_models=0,
    privileged_oracle_diagnostic=True,new_deployment_admission=False,guard=guard))
  support,inp=load_support(p)
  for rec in support['cases']:
   budget();active=dict(ordinal=rec['ordinal'],case_id=rec['case_id'],phase='complete_case')
   name=rec['world']['name']
   need(all(inp.pins[name][k]==rec['world'][k] for k in ('name','bytes','sha256')),'world metadata identity')
   raw=inp.obj(name);counts['world_JSON_parses']+=1
   out.event(dict(kind='CASE_BEGIN',active=active,states=rec['states'],counts=counts))
   report=evaluate_case(rec,raw,out,counts,budget)
   out.json('cases/%03d_%s/CASE_SUMMARY.json'%(rec['ordinal'],rec['case_id']),report)
   reports.append(report);counts['worlds_completed']+=1
   out.event(dict(kind='CASE_COMPLETE',ordinal=rec['ordinal'],case_id=rec['case_id'],counts=counts))
  for key,expected in EXPECTED.items():need(counts[key]==expected,'complete frozen work count '+key)
  need(counts['selected_future_difference_edge_products']<=1001736,'bounded selected-edge decompositions')
  summary=aggregate(reports)
  out.json('ALL_CASE_COMPARISONS.json',reports)
  out.json('STRATIFIED_FACTORIAL_SUMMARY.json',summary)
  checked_file(protocol_pin)
  for item in p['source_pins'].values():checked_file(item)
  for item in p['all_input_pins']:checked_file(item)
  complete=True
 except BaseException as error:
  errors.append(dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
 finally:
  if inp is not None:inp.close()
  try:
   out.event(dict(kind='TERMINAL',scientific_completed=complete,counts=counts,
      completed_worlds=len(reports),active=active,errors=errors,denied_events=list(denied)))
   out.finish('EVENTS.jsonl')
  except BaseException as error:errors.append(dict(phase='terminal_event',error=repr(error)))
  partial.update(out.close_open())
 ok=complete and not errors and not denied and not partial
 result=dict(schema=SCHEMA,scientific_key=KEY,protocol=protocol_pin,
  status=STATUS if ok else 'FAILED_OR_INCOMPLETE_FACTORIAL',scientific_completed=ok,
  counts=counts,completed_worlds=len(reports),errors=errors,partial_streams=partial,
  denied_events=list(denied),active=active,privileged_diagnostic_only=True,
  all_worlds_already_exposed=True,Fresh6_read=False,new_deployment_admission=False,
  deployable_neural_policy_claimed=False,calibration_reference='Q of saved BP4 fixed policy',
  candidate_own_transition_law_claimed=False,all_six_policies_evaluated_under_both_fixed_laws=True,
  original_B49_endpoint_rejections_retained=True,automatic_retry=False,
  worker_cpu_increment_seconds=time.process_time()-cpu0,
  worker_process_cpu_total_seconds=time.process_time(),worker_wall_seconds=time.monotonic()-wall0,
  parent_wait4_cost_required=True)
 if summary is not None:result['stratified_summary']=summary
 out.json('RESULT.json',result)
 out.json('OUTPUT_MANIFEST.json',dict(files=list(out.records.values()),manifest_excludes_itself=True,
       total_recorded_bytes=out.total,partial_streams=partial))
 return result
