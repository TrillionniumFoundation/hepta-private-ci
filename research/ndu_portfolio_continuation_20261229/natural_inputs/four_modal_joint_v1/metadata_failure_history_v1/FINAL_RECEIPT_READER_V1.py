import hashlib,json,pathlib,sys
P=json.load(sys.stdin);C=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229");R=C/"execution/four_functional_joint_route_v1";D=C/"execution/four_functional_joint_actual_colab_v1";T=R/"tool_receipts";T.mkdir(exist_ok=False)
def ident(p):
 b=p.read_bytes();return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def dump(p,v):
 with p.open("x") as f:json.dump(v,f,indent=2,allow_nan=False);f.write("\n")
for phase,records in P["phases"].items():
 assert records["status"]["state"]=="succeeded" and records["status"]["exit_code"]==0
 dump(T/(phase+"_START.json"),records["start"]);dump(T/(phase+"_STATUS.json"),records["status"])
 for k in ("script","tool_stdout","tool_stderr"):
  name=phase+"_"+k+(".py" if k=="script" else ".log")
  with (T/name).open("x") as f:f.write(records[k])
p=json.loads((R/"collect.stdout.json").read_bytes());r=p["result"]
review=json.loads((D/"ARTIFACT_REVIEW.json").read_bytes());run=json.loads((D/"public_review/RUN_RECEIPT.json").read_bytes());q=json.loads((D/"public_review/results/QUALIFICATION.json").read_bytes())
assert p["ok"] and r["state"]=="COLLECTED" and review["passed"] and q["passed"] and run["scientific_passed"]
release=r["receipts"]["release"];observation=r["receipts"]["observation"]
assert release["phase"]=="released" and release["owned_kernel"] is True and release["owned_runtime"] is True
assert release["release_submit_attempts"]==1 and release["kernel_submit_attempts"]==1 and release["key"]==r["provision_key"]
assert all(release[k]==observation[k] for k in ("endpoint","kernel_id","session_id"))
assert r["effects"]["release"]["status"]=="confirmed"
dump(D/"OWN_LEASE_RELEASE_RECEIPT.json",{"schema":"hepta.own-lease-release-verification.v1","request_id":r["request_id"],"adapter_job_id":r["adapter_job_id"],"collect_identity":ident(R/"collect.stdout.json"),"official_release":release,"observation_identity_fields":{k:observation[k] for k in ("endpoint","kernel_id","session_id")},"release_effect":r["effects"]["release"],"passed":True})
summary={"schema":"hepta.four-functional-joint-final-execution.v1","passed":True,"lifecycle_complete":True,"request_id":r["request_id"],"provider":r["provider"],"account":r["account"],"adapter_job_id":r["adapter_job_id"],"state":"COLLECTED","own_lease_release_phase":"released","kernel_submit_attempts_at_release":1,"release_submit_attempts":1,"scientific_seconds":run["scientific_seconds"],"actual_affinity":run["affinity"],"per_process_rlimit_as":run["inherited_per_process_rlimit_as"],"aggregate_memory_observation":run["whole_tree_memory_enforcement"],"source_before_count":len(run["source_before"]),"input_count":len(run["input_before"]),"artifact_review":{"path":str(D/"ARTIFACT_REVIEW.json"),**ident(D/"ARTIFACT_REVIEW.json")},"qualification":{"path":str(D/"public_review/results/QUALIFICATION.json"),**ident(D/"public_review/results/QUALIFICATION.json")},"run_receipt":{"path":str(D/"public_review/RUN_RECEIPT.json"),**ident(D/"public_review/RUN_RECEIPT.json")},"release_receipt":{"path":str(D/"OWN_LEASE_RELEASE_RECEIPT.json"),**ident(D/"OWN_LEASE_RELEASE_RECEIPT.json")},"phases":{name:{"result":ident(R/(name+".result.json")),"stdout":ident(R/(name+".stdout.json")),"stderr":ident(R/(name+".stderr.log"))} for name in ("plan","execute","collect")},"scientific_scalar_fields":{k:q.get(k) for k in ("passed","rejection_count","full_physical_paths","combined_physical_work","native_invocations","training_updates","model_payloads_bitwise_equal","normal_resume_tensor_equality","external_delivery_acknowledged","ndu_optimality_claim","common_semantic_context_claim")},"source_unchanged":True,"science_reexecuted":False,"private_payload_published":False}
dump(D/"FINAL_EXECUTION_RECEIPT.json",summary)
print(json.dumps({"final_receipt":{"path":str(D/"FINAL_EXECUTION_RECEIPT.json"),**ident(D/"FINAL_EXECUTION_RECEIPT.json")},"release_receipt":summary["release_receipt"],"lifecycle_complete":True,"science":summary["scientific_scalar_fields"],"scientific_seconds":run["scientific_seconds"]},allow_nan=False))
