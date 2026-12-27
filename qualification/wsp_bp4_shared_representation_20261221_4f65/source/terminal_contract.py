"""Typed complete evidence is required for a saved-representation conclusion."""
from contract import KEY,STATUS,SCHEMA,EXPECTED
def validate_terminals(entry,worker,pin):
 errors=[]
 def check(ok,text):
  if not ok:errors.append(text)
 if type(entry) is not dict or type(worker) is not dict:
  return dict(passed=False,errors=['two terminal mappings required'],unknown_partial_work=True)
 check(entry.get('schema')=='wsp.bp4-representation.worker-entry.v1' and worker.get('schema')==SCHEMA,'schemas')
 check(entry.get('scientific_key')==worker.get('scientific_key')==KEY,'keys')
 check(entry.get('protocol')==worker.get('protocol')==pin,'complete protocol pins')
 check(entry.get('status')=='WORKER_RETURNED' and entry.get('worker_invoked') is True
  and entry.get('scientific_completed') is True,'entry completion')
 check(worker.get('status')==STATUS and worker.get('scientific_completed') is True,'worker completion')
 check(type(worker.get('completed_worlds')) is int and worker['completed_worlds']==177,'complete worlds')
 for counts in (worker.get('counts'),entry.get('worker_counts')):
  if type(counts) is not dict:errors.append('integer counts mapping required');continue
  check(set(counts)==set(EXPECTED),'exact count keys')
  check(all(type(v) is int and v>=0 for v in counts.values()),'nonnegative ordinary integer counts')
  check(counts==EXPECTED,'complete expected work')
 for k in ('errors','denied_events'):check(type(worker.get(k)) is list and worker[k]==[],'empty '+k)
 check(type(worker.get('partial_streams')) is dict and worker['partial_streams']=={},'complete streams')
 for k in ('necessary_error_bound_only','all_worlds_already_exposed','original_B49_endpoint_rejections_retained'):
  check(worker.get(k) is True,'scope '+k)
 for k in ('policy_value_improvement_claimed','shared_linear_head_feasibility_claimed','Fresh6_read','new_deployment_admission','automatic_retry'):
  check(worker.get(k) is False,'scope '+k)
 return dict(passed=not errors,errors=errors,unknown_partial_work=bool(errors))
