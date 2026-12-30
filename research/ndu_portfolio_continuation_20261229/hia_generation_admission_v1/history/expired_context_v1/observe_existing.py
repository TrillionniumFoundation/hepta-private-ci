import hashlib,json,os,sys
from pathlib import Path
c=json.load(sys.stdin);os.umask(0o077)
def read(r):
 p=Path(r["path"]);b=p.read_bytes();assert len(b)==r["bytes"] and hashlib.sha256(b).hexdigest()==r["sha256"],str(p);return b
before=[read(r) for r in c["inputs"]]
summary,worker,context,manifest=[json.loads(x) for x in before]
assert worker["response"]["error"]==summary["evaluation_error"]
assert worker["response"]["status"]=="rejected"
content=manifest["result"]["content"].encode();context_body=json.loads(content)
assert hashlib.sha256(content).hexdigest()==context["result"]["context"]["sha256"]==summary["context"]["sha256"]
assert context_body["budget"]==summary["budget"] and context_body["budget"]["max_total_wall_ms"]==300000
record={"schema":"hepta.hia-existing-budget-rejection-observation.v1","passed":True,"read_only":True,"new_api_calls":0,"new_native_evaluations":0,"originals":c["inputs"],"context":summary["context"],"context_sampled_at":summary["context_sampled_at"],"retained_context_budget":context_body["budget"],"context_is_execution_authority":context_body["context_is_execution_authority"],"resource_reservation_held":context_body["resource_reservation_held"],"evaluation_status":worker["response"]["status"],"original_error":worker["response"]["error"],"observed_case_count":summary["evaluation_cases_observed"],"observed_native_invocation_count":summary["evaluation_native_invocation_count"],"measurement_receipt":summary["evaluation_measurement_receipt"],"api_call_start_end":None,"timing_scope":summary["timing_scope"],"reason_for_no_elapsed_estimate":"Only context sampled_at and issued observation identities are retained; no original independently instrumented call start/end pair. Do not reconstruct timestamps from identifiers.","formal_retry_action_is_not_authorization":True,"context_unchanged":True}
assert [read(r) for r in c["inputs"]]==before
out=Path(c["output"]);out.mkdir()
b=(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
with (out/"BUDGET_ERROR_PUBLIC_V1.json").open("xb") as f:f.write(b)
with (out/"observe_existing.py").open("x") as f:f.write(c["source"])
print(json.dumps({"passed":True,"path":str(out/"BUDGET_ERROR_PUBLIC_V1.json"),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"new_api_calls":0,"new_native_evaluations":0,"original_error":record["original_error"],"native_invocations":None}))
