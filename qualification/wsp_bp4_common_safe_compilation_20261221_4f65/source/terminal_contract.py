"""Exact typed counts and complete outputs; empty protected sets are data."""
from contract import KEY,STATUS,SCHEMA,EXPECTED
def validate_terminals(entry,worker,pin):
 errors=[]
 def check(ok,text):
  if not ok:errors.append(text)
 if type(entry) is not dict or type(worker) is not dict:return dict(passed=False,errors=['two terminal mappings required'],unknown_partial_work=True)
 check(entry.get('schema')=='wsp.bp4-common-safe.worker-entry.v1' and worker.get('schema')==SCHEMA,'schemas')
 check(entry.get('scientific_key')==worker.get('scientific_key')==KEY,'keys')
 check(entry.get('protocol')==worker.get('protocol')==pin,'whole protocol pins')
 check(entry.get('status')=='WORKER_RETURNED' and entry.get('worker_invoked') is True and entry.get('scientific_completed') is True,'entry completion')
 check(worker.get('status')==STATUS and worker.get('scientific_completed') is True,'worker completion')
 check(type(worker.get('completed_worlds')) is int and worker['completed_worlds']==177,'complete worlds')
 for c in (worker.get('counts'),entry.get('worker_counts')):
  if type(c) is not dict:errors.append('integer counts mapping required');continue
  check(set(c)==set(EXPECTED),'exact count names')
  check(all(type(v) is int and v>=0 for v in c.values()) and c==EXPECTED,'exact ordinary integer counts')
 for k in ('errors','denied_events'):check(type(worker.get(k)) is list and worker[k]==[],'empty '+k)
 check(type(worker.get('partial_streams')) is dict and worker['partial_streams']=={},'complete streams')
 for k in ('saved_advantage_compilation_only','source_required_allowed_retained','all_worlds_already_exposed','original_B49_endpoint_rejections_retained'):check(worker.get(k) is True,'scope '+k)
 for k in ('policy_value_improvement_claimed','shared_linear_head_feasibility_claimed','Fresh6_read','new_deployment_admission','automatic_retry'):check(worker.get(k) is False,'scope '+k)
 m=worker.get('metadata_read_counts')
 check(type(m) is dict and set(m)=={'original_required_archive_members_hashed','original_required_rows_parsed'} and all(type(v) is int for v in m.values()) and m=={'original_required_archive_members_hashed':12,'original_required_rows_parsed':76984},'complete typed protection metadata')
 s=worker.get('summary')
 if type(s) is not dict:errors.append('complete group summary required')
 else:
  n=s.get('groups');valid_n=type(n) is int and 1<=n<=76984
  check(valid_n and type(s.get('states')) is int and s['states']==76984,'complete group cover')
  for family in ('plain','protected'):
   h=s.get(family+'_size_histogram');valid_h=type(h) is dict and set(h)==set(map(str,range(7))) and all(type(v) is int and 0<=v<=76984 for v in h.values())
   check(valid_h and valid_n and sum(h.values())==n,'complete typed '+family+' histogram')
   if valid_h and family=='plain':check(h['0']==0,'baseline guarantees plain nonempty')
  bounds={'empty_protected_groups':n if valid_n else -1,'baseline_not_protected_groups':n if valid_n else -1,
   'empty_protected_member_states':76984,'baseline_not_protected_member_states':76984,
   'root_actions_legal':1062,'root_actions_common_strict':1062,
   'root_actions_common_strict_and_group_plain':1062,'root_actions_common_strict_and_group_protected':1062,
   'roots_with_common_strict_protected_action':177}
  valid_metrics=all(type(s.get(k)) is int and 0<=s[k]<=cap for k,cap in bounds.items())
  check(valid_metrics,'typed category bounds for summary counts')
  if valid_metrics:
   check(s['root_actions_common_strict_and_group_protected']<=s['root_actions_common_strict_and_group_plain']<=s['root_actions_common_strict']<=s['root_actions_legal'],'root action subset order')
   check(s['root_actions_legal']>=177 and s['root_actions_common_strict']<=s['root_actions_legal']-177,'each root has a legal zero-advantage baseline')
   check(s['empty_protected_groups']<=s['baseline_not_protected_groups'] and s['empty_protected_member_states']<=s['baseline_not_protected_member_states'],'empty protected is a baseline-excluded subset')
   for prefix in ('empty_protected','baseline_not_protected'):
    g=s[prefix+'_groups'];rows=s[prefix+'_member_states']
    check(valid_n and g<=rows<=76984-(n-g) and (g==0)==(rows==0),'nonempty member groups '+prefix)
   roots=s['roots_with_common_strict_protected_action'];targets=s['root_actions_common_strict_and_group_protected']
   check(roots<=targets<=5*roots,'root and positive action multiplicities')
  if type(s.get('protected_size_histogram')) is dict:check(s['protected_size_histogram'].get('0')==s.get('empty_protected_groups'),'empty protected histogram agreement')
 return dict(passed=not errors,errors=errors,unknown_partial_work=bool(errors))
