"""Pure strict terminal admission, including malformed/partial JSON handling."""
from contract import KEY, EXPECTED, WATCH_EXPECTED
def validate_terminals(entry,worker,protocol_pin):
 errors=[]
 def check(ok,message):
  if not ok:errors.append(message)
 if type(entry) is not dict or type(worker) is not dict:
  return {"passed":False,"errors":["entry and worker terminals must both be mappings"],"unknown_partial_work":True}
 check(entry.get("schema")=="wsp.b49-fixed177.worker-entry.v1","entry schema")
 check(entry.get("scientific_key")==worker.get("scientific_key")==KEY,"both original keys")
 check(entry.get("protocol")==worker.get("protocol")==protocol_pin,"both complete protocol pins")
 check(entry.get("status")=="WORKER_RETURNED" and entry.get("worker_invoked") is True
       and entry.get("scientific_completed") is True,"successful entry terminal")
 check(worker.get("schema")=="wsp.existing-b49-three-arm.fixed177.actual-value.v1","worker schema")
 check(worker.get("status")=="COMPLETE_EXISTING_THREE_ARM_FIXED177_COMPARISON"
       and worker.get("scientific_completed") is True,"successful worker terminal")
 check(type(worker.get("completed_worlds")) is int and worker["completed_worlds"]==177,"all177 completed")
 for name in ("errors","denied_events"):check(type(worker.get(name)) is list and worker[name]==[],"empty "+name)
 check(type(worker.get("partial_streams")) is dict and worker["partial_streams"]=={},"no partial stream")
 counts=worker.get("counts")
 if type(counts) is not dict:errors.append("counts must be a mapping")
 else:
  check(all(type(v) is int and v>=0 for v in counts.values()),"all counts nonnegative exact integers")
  for key,value in EXPECTED.items():check(type(counts.get(key)) is int and counts[key]==value,"exact count "+key)
 check(type(entry.get("worker_counts")) is dict and entry["worker_counts"]==counts,"entry/worker count equality")
 watch=worker.get("baseline_observer_counts")
 check(type(watch) is dict and watch==WATCH_EXPECTED and all(type(v) is int for v in watch.values()),"exact baseline observation counts")
 check(worker.get("new_deployment_admission") is False and worker.get("historical_B49_rejections_retained") is True,
       "original protection and diagnostic-only status")
 check(worker.get("all_worlds_already_exposed") is True and worker.get("Fresh6_read") is False,"original exposure scope")
 check(worker.get("evaluation_law_claimed_candidate_own") is False and worker.get("automatic_retry") is False,"original fixed-law / no retry scope")
 return {"passed":not errors,"errors":errors,"unknown_partial_work":bool(errors)}
