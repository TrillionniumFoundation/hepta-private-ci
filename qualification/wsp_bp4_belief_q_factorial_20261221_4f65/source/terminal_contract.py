"""Reject partial, malformed and wrong-axis terminal claims."""
from contract import KEY, EXPECTED, STATUS, SCHEMA
def validate_terminals(entry,worker,protocol_pin):
 errors=[]
 def check(ok,message):
  if not ok:errors.append(message)
 if type(entry) is not dict or type(worker) is not dict:
  return dict(passed=False,errors=['entry and worker must be mappings'],unknown_partial_work=True)
 check(entry.get('schema')=='wsp.bp4-factorial.worker-entry.v1' and worker.get('schema')==SCHEMA,'entry/worker schemas')
 check(entry.get('scientific_key')==worker.get('scientific_key')==KEY,'both keys')
 check(entry.get('protocol')==worker.get('protocol')==protocol_pin,'both complete protocol pins')
 check(entry.get('status')=='WORKER_RETURNED' and entry.get('worker_invoked') is True
       and entry.get('scientific_completed') is True,'entry completed')
 check(worker.get('status')==STATUS and worker.get('scientific_completed') is True,'worker completed')
 check(type(worker.get('completed_worlds')) is int and worker['completed_worlds']==177,'all worlds completed')
 for name in ('errors','denied_events'):check(type(worker.get(name)) is list and worker[name]==[],'empty '+name)
 check(type(worker.get('partial_streams')) is dict and worker['partial_streams']=={},'no incomplete stream')
 counts=worker.get('counts')
 count_keys=set(EXPECTED)|{'selected_future_difference_edge_products'}
 if type(counts) is not dict:errors.append('counts mapping required')
 else:
  check(set(counts)==count_keys,'exact worker count keys')
  check(all(type(v) is int and v>=0 for v in counts.values()),'nonnegative integer counts')
  for key,value in EXPECTED.items():check(type(counts.get(key)) is int and counts[key]==value,'complete count '+key)
  v=counts.get('selected_future_difference_edge_products')
  check(type(v) is int and 0<=v<=1001736,'bounded complete edge work')
 entry_counts=entry.get('worker_counts')
 if type(entry_counts) is not dict:errors.append('entry counts mapping required')
 else:
  check(set(entry_counts)==count_keys,'exact entry count keys')
  check(all(type(v) is int and v>=0 for v in entry_counts.values()),'nonnegative integer entry counts')
  check(entry_counts==counts,'entry/worker count equality')
 for key in ('privileged_diagnostic_only','all_worlds_already_exposed',
             'all_six_policies_evaluated_under_both_fixed_laws','original_B49_endpoint_rejections_retained'):
  check(worker.get(key) is True,'scope '+key)
 for key in ('Fresh6_read','new_deployment_admission','deployable_neural_policy_claimed',
             'candidate_own_transition_law_claimed','automatic_retry'):
  check(worker.get(key) is False,'scope '+key)
 return dict(passed=not errors,errors=errors,unknown_partial_work=bool(errors))
