"""One compiler over saved advantages; no model or new value calls."""
import time,traceback
from value_io import need,checked_file
from durability import DurableEvidence
from contract import KEY,STATUS,SCHEMA,EXPECTED,load_support,load_required_rows
from safe_groups import Groups
from consume_case import consume
from export_groups import export
def run(p,pin,guard,denied):
 cpu0=time.process_time();wall0=time.monotonic()
 out=DurableEvidence(p['scientific_output_root'],p['limits']['child_output_bytes'],p['limits']['file_bytes'])
 counts={k:0 for k in EXPECTED};errors=[];partial={};inp=None;active=None;complete=False;summary=None;metadata={}
 def budget():
  need(time.process_time()<p['limits']['worker_process_cpu_stop_seconds'],'whole worker CPU bound')
  need(time.monotonic()-wall0<p['limits']['worker_wall_stop_seconds'],'whole worker wall bound')
 try:
  out.json('INTENT.json',dict(scientific_key=KEY,protocol=pin,guard=guard,saved_advantages_only=True,original_required_allowed_retained=True,new_weight_candidate=False))
  support,inp=load_support(p);required=load_required_rows(support)
  metadata=dict(original_required_archive_members_hashed=len(support['required_archive_manifest']),original_required_rows_parsed=len(required))
  groups=Groups();roots=[];offset=0
  for rec in support['cases']:
   budget();active=dict(ordinal=rec['ordinal'],case_id=rec['case_id'],phase='saved_rows')
   name=rec['world']['name']
   need(all(inp.pins[name][k]==rec['world'][k] for k in ('name','bytes','sha256')),'same world bytes')
   world=inp.obj(name);counts['world_JSON_parses']+=1
   out.event(dict(kind='CASE_BEGIN',active=active,states=rec['states'],counts=counts))
   roots.append(consume(rec,world,required,offset,groups,out,counts,budget))
   offset+=rec['states'];counts['worlds_completed']+=1
   out.event(dict(kind='CASE_COMPLETE',active=active,counts=counts,groups=len(groups.groups)))
  need(offset==76984 and len(roots)==177,'all original rows and roots')
  summary=export(groups,roots,out,counts,budget)
  for key,value in EXPECTED.items():need(counts[key]==value,'complete frozen work count '+key)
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
 result=dict(schema=SCHEMA,scientific_key=KEY,protocol=pin,status=STATUS if ok else 'FAILED_OR_INCOMPLETE_COMMON_SAFE',scientific_completed=ok,
  counts=counts,metadata_read_counts=metadata,completed_worlds=counts['worlds_completed'],errors=errors,partial_streams=partial,
  denied_events=list(denied),active=active,saved_advantage_compilation_only=True,source_required_allowed_retained=True,
  policy_value_improvement_claimed=False,shared_linear_head_feasibility_claimed=False,
  all_worlds_already_exposed=True,Fresh6_read=False,new_deployment_admission=False,
  original_B49_endpoint_rejections_retained=True,automatic_retry=False,
  worker_cpu_increment_seconds=time.process_time()-cpu0,worker_process_cpu_total_seconds=time.process_time(),
  worker_wall_seconds=time.monotonic()-wall0,parent_wait4_cost_required=True)
 if summary is not None:result['summary']=summary
 out.json('RESULT.json',result)
 out.json('OUTPUT_MANIFEST.json',dict(files=list(out.records.values()),manifest_excludes_itself=True,total_recorded_bytes=out.total,partial_streams=partial))
 return result
