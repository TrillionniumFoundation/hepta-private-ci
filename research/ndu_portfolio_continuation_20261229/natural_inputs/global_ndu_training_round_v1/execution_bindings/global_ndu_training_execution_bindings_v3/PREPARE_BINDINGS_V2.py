import hashlib,json,os,sys
from pathlib import Path
p=json.load(sys.stdin);C=Path(p["C"]);E=C/"execution/torch214_migration_colab_v1";O=C/"global_ndu_training_execution_bindings_v3";O.mkdir(mode=0o700)
def ident(path):
 b=path.read_bytes();return {"path":str(path),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def save(path,value):
 b=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 with path.open("xb") as f:os.chmod(path,0o600);f.write(b)
 return ident(path)
with (O/"PREPARE_BINDINGS_V2.py").open("x") as f:os.chmod(O/"PREPARE_BINDINGS_V2.py",0o600);f.write(p["script"])
route_files=["plan.stdout","plan.result.json","qiqian_readiness.stdout","sunfo_readiness.stdout","kaggle_readiness.stdout","tomas_inventory.stdout","active_owner_readonly_v1/OWNER_REVIEW_V1.json","route_sunfo_v2/ROUTE_REVISION_V2.json","route_sunfo_v2/plan.stdout","route_sunfo_v2/plan.result.json"]
route={"schema":"hepta.torch214-migration-routing-review.v1","scientific_executions":0,"allocation_execute_collect_performed":False,"existing_runtime_bound_or_released":False,"source_sha256":"a76037f0b5e082621f3fd42784ec3a9b9ccd729440cb281662a95a0388c7c9a8","run_sha256":"c7d8e09479d73e27198e35df8fe89125b8ee5cf30f8c9169d4bd5b45d6e3a857","tomas":"Normal plan refused: EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING; active runtime ownership not established; matching historical job unknown.","qiqian":"Readonly active1, EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING.","sunfo":"Readonly ready/active0, subsequent normal plan refused ACCOUNT_OR_REQUEST_BUSY.","kaggle":"All three configured candidates HTTP_ERROR.","originals":[ident(E/f) for f in route_files],"original_provider_records_remain_private":True,"next_action":"Migration remains unexecuted. Root separately authorized preparation only of an explicit Torch2.9.1 ROG training RUN; no migration success or training execution inferred."}
route_path=E/"ROUTING_REVIEW_V1.json"
if route_path.exists():
 assert json.loads(route_path.read_bytes())==route
 route_id=ident(route_path)
else:route_id=save(route_path,route)
source=C/"global_ndu_training_round_source_v2/SOURCE_FREEZE_V2.json";locations=C/"global_ndu_training_round_source_v2/SOURCE_LOCATIONS_V2.json"
source_id=ident(source);loc_id=ident(locations)
assert source_id["sha256"]=="d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee"
assert loc_id["sha256"]=="8a9881844d1495ebb4a8d44b432d0f96219d6f5ee5e95d7f270c38d6062bf99a"
assert len(json.loads(source.read_bytes())["files"])==33
proofs=[
 ("persistent_context_qualification",C/"execution/persistent_context_actual_rog_v1/public_review/results/QUALIFICATION.json"),
 ("persistent_context_transport",C/"execution/persistent_context_actual_rog_v1/public_review/RUN_RECEIPT.json"),
 ("persistent_context_independent_review",C/"general_solver_reviews_v1/persistent_context_public_v1/results/REVIEW.json"),
 ("global_law_qualification",C/"execution/global_law_gradient_actual_rog_v1/public_review/results/QUALIFICATION.json"),
 ("global_law_transport",C/"execution/global_law_gradient_actual_rog_v1/public_review/RUN_RECEIPT.json"),
 ("global_law_independent_review",C/"natural_inputs/global_law_gradient_actual_review_v1/INDEPENDENT_REVIEW_V1.json"),
 ("training_source_review_v1",C/"natural_inputs/global_ndu_training_source_review_v1/INDEPENDENT_REVIEW_V1.json"),
 ("training_source_revision_v2",C/"global_ndu_training_round_source_v2/SOURCE_REVISION_V2.json"),
 ("current_migration_routing",E/"ROUTING_REVIEW_V1.json"),
 ("formal_artifact_contract",C/"formal_colab_artifact_contract_review_v1/REVIEW.json")]
evidence=[dict(name=name,**ident(path)) for name,path in proofs]
assert {r["name"]:r for r in evidence}["persistent_context_independent_review"]["sha256"]=="e253593e9bce19537653b3f55868d2e7207dc506aa9d0182d99220d16b6cf2f1"
assert {r["name"]:r for r in evidence}["training_source_review_v1"]["sha256"]=="62e7b4213abbddf174a15d3a314c143362ab51369703cfea7b7f337e079ae75a"
bundle=C/"execution/global_ndu_training_bundle_rog_v2";actual=C/"execution/global_ndu_training_actual_rog_v1"
assert not bundle.exists() and not actual.exists()
binding={"schema":"hepta.global-ndu-training-pre-execution-bindings.v2","bundle_directory":str(bundle),"proposed_execution_directory":str(actual),"request_id":"ndu-global-ndu-training-ca8ebade3ce1-v2","expected_environment":{"torch":"2.9.1+cpu","python":"3.12.3","cuda":None},"rog_python_executable":p["python"],"science_freeze":source_id,"science_locations":loc_id,"scientific_source_count":33,"prerequisite_evidence":evidence,"execution_route":"rog"}
bid=save(O/"PRE_EXECUTION_BINDINGS_V2.json",binding)
save(O/"PREPARE_RECEIPT_V2.json",{"schema":"hepta.training-explicit-rog-binding-preparation.v2","bindings":bid,"routing":route_id,"source_count":33,"prerequisite_count":len(evidence),"expected_environment":binding["expected_environment"],"environment_read_only_imports":0,"scientific_calls":0,"source_input_bytes_unchanged":True,"root_authorized_packaging_only":True,"future_training_requires_final_run_review":True})
save(O/"PREPARATION_REVISION_V3.json",{"schema":"hepta.training-binding-preparation-revision.v3","prior_preparer":ident(C/"global_ndu_training_execution_bindings_v2/PREPARE_BINDINGS_V2.py"),"prior_job_id":"1a2c52be705-49c7-1cf7d","prior_state":"failed","prior_exit_code":1,"reason":"The metadata preparer assumed an unprovided persistent-context ENTRY_RECEIPT path. Remove only that nonexistent optional citation. Actual persistent C qualification, transport receipt and independent review remain required; science source/input/environment binding unchanged.","scientific_calls_in_prior_attempt":0,"originals_preserved":True})
print(json.dumps({"bindings":bid,"routing":route_id,"source_count":33,"prerequisite_count":len(evidence),"scientific_calls":0},sort_keys=True))
