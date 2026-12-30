import hashlib,json,pathlib,subprocess,datetime
out=pathlib.Path("/workspace/scratch/c072924da547/research/runtime_wsp_delivery/native_quality_route_audit")
repo=pathlib.Path("/workspace/scratch/c072924da547/runtime-wsp")
cp=pathlib.Path("/workspace/scratch/c072924da547/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_cached_price")
raw=json.loads((out/"catalogue_read.json").read_bytes())
read=json.loads(raw["content"][0]["text"])
payload=read["stdout"]["text"].encode()
if payload!=bytes.fromhex(read["stdout"]["bytes_hex"]) or not read["stdout"]["eof"]:
 raise RuntimeError("catalogue observation byte mismatch")
with (out/"retained_catalogue_subset.json").open("xb") as f:f.write(payload)
catalogue=json.loads(payload)
schema=catalogue["guarded_linear"]["weight_guarded_linear_patch"]["inputSchema"]
pin="2d6af0fc259986e2a048c1fc783b800fe987805f"
current_local="356a09e9cd78cda3365fdec9902c8ec9ca59299f"
current_remote="0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3"
sources=[]
for p in ["src/mcp/weight_guard.rs","src/mcp/weight_guard_journal.rs","src/mcp/weight_forward.rs","src/mcp/weight_artifact.rs","src/mcp/weight_tensor.rs","src/mcp/weight.rs","src/mcp/weight_native.rs"]:
 row={"path":p}
 for key,rev in [("installed_source",pin),("current_ci_equal_tree_local_source",current_local)]:
  b=subprocess.check_output(["git","show",rev+":"+p],cwd=repo,timeout=30)
  row[key]={"commit":rev,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
 row["bytes_equal"]=row["installed_source"]["sha256"]==row["current_ci_equal_tree_local_source"]["sha256"]
 sources.append(row)
rbytes=(cp/"RESULT.public.json").read_bytes();pbytes=(cp/"PROTOCOL.declared.public.json").read_bytes()
r=json.loads(rbytes);p=json.loads(pbytes)
if hashlib.sha256(rbytes).hexdigest()!="a14301db83cce150c6323f3914e4ce878fd3f4670e5b1ed54cd6fb77205bed66":raise RuntimeError("frozen result mismatch")
if hashlib.sha256(pbytes).hexdigest()!="eec65634fc6bc990adc9665b59657fea9e3503e44328688d43bc13d9b7b3d758":raise RuntimeError("frozen protocol mismatch")
candidate=next(x for x in r["candidate_records"] if x["candidate_sha256"]=="39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68")
summary={
 "schema":"hepta.wsp.external-quality-route-read-only-audit.v1",
 "observed_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "result":"BLOCKED_EXISTING_NATIVE_GATE_DOES_NOT_ACCEPT_EXTERNAL_MODEL_EVALUATION",
 "performed":"Only read fixed source blobs, preexisting Torch result/protocol, and the retained source-pinned tools/list capture",
 "retained_catalogue":{"bytes":catalogue["bytes"],"sha256":catalogue["sha256"],"tool_count":catalogue["tool_count"],"weight_tools":catalogue["weight_tools"],"new_read_job_id":"1a2c532c8e7-49c7-1d033","read_job_exit_code":0},
 "installed_runtime":{"source_commit":pin,"binary_sha256":"ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664","current_ci_source_not_executed":current_remote},
 "source_bindings":sources,
 "actual_native_gate":{
  "api":"weight_guarded_linear_patch",
  "source_path":"src/mcp/weight_guard.rs",
  "route_path":"src/mcp/server.rs",
  "journal_path":"src/mcp/weight_guard_journal.rs",
  "allowed_top_level_fields":sorted(schema["properties"]),
  "required_fields":schema["required"],
  "additional_properties":schema["additionalProperties"],
  "objective_kinds":[q["properties"]["kind"]["const"] for q in schema["$defs"]["Objective"]["oneOf"]],
  "computes_predictions_in_Rust":True,
  "prediction_operation":"one F32 tensor, X times W transpose plus one shared explicit bias; 1..64 rows",
  "accepts_external_predictions":False,
  "accepts_external_metrics_or_receipt_digest":False,
  "accepts_preexisting_artifact_id_as_evaluation_input":False,
  "acceptance":"finite nonnegative minimum_gain; internally computed gain must be strictly greater; constraints all pass",
  "failure_path":"Rust automatically calls weight_artifact::restore_with_state on internally created/reused candidate; verifies restored full parent SHA and repeated native linear predictions",
  "source_and_request_binding":"Exact source SHA and old element bytes; canonical whole request; named-source fingerprint journal. This does not authenticate arbitrary external Torch execution."
 },
 "frozen_Torch_evidence":{
  "result_path":str(cp/"RESULT.public.json"),"result_sha256":hashlib.sha256(rbytes).hexdigest(),
  "protocol_path":str(cp/"PROTOCOL.declared.public.json"),"protocol_sha256":hashlib.sha256(pbytes).hexdigest(),
  "driver_sha256":p["source_sha256"],"pins":p["pins"],
  "candidate_sha256":candidate["candidate_sha256"],
  "parent_metrics":r["baseline"]["parent"]["raw_metrics_torch_full_cached_PRICE"],
  "child_metrics":r["baseline"]["child"]["raw_metrics_torch_full_cached_PRICE"],
  "candidate_metrics":candidate["raw_metrics_torch_full_cached_PRICE"],
  "child_logits_sha256":r["baseline"]["child"]["logits_sha256"],
  "candidate_logits_sha256":candidate["logits_sha256"],
  "graph_scope":"cached post-LayerNorm h1 -> actual RowLoRA W1 -> GELU -> RowLoRA A3/B3 -> PRICE logits and mask",
  "row_count":32,"all_rows_previously_TRAIN_measurement_calibration_selection_exposed":True,
  "new_observations":r["new_observations"],"full_encoder_forwards":r["full_encoder_forwards"],"ACT_forwards":r["ACT_forwards"],"NDU_or_return_evaluated":r["NDU_or_return_evaluated"],
  "qualification_status_is_not_classification_improvement":True
 },
 "binding_gap":[
  "The actual candidate changes model.scorer.3.A, a rank-one factor with shape [1,768]; the existing guard sees this one tensor, not W1/GELU/base W3/B3/scales/PRICE masks and seven-way classification.",
  "ActionValue selects output columns within each row. One-column A3 output is not the existing PRICE classification graph.",
  "No existing request member accepts or validates the frozen Torch result, its row/label/mask identities, graph identity, logits digest, or full-model candidate-to-evaluation lineage.",
  "Passing Torch output values as synthetic inputs/labels would create a different linear surrogate. A request hash would bind those supplied numbers but would not prove that the native gate evaluated the given checkpoint's actual graph.",
  "A Python decision followed by artifact_restore would be external orchestration, not the requested existing Rust quality gate."
 ],
 "minimum_new_contract_if_future_implementation_is_authorized":[
  "A native, explicitly versioned immutable evaluation-receipt admission route with closed schema and no arbitrary callbacks.",
  "Bind parent/candidate complete checkpoint SHA, exact native artifact ID, immutable evaluation bundle bytes, execution source, base/tokenizer/data/row order/labels/masks/dtype and metric semantics.",
  "Authenticate the trusted original execution lineage; matching a caller-supplied hash alone cannot establish which model produced logits.",
  "Recompute declared metrics and strict acceptance from authenticated raw outputs in Rust, with missing/mismatched/nonfinite evidence refused before acceptance.",
  "Durably bind one candidate and one predeclared gate to restore_with_state; verify original full SHA after rejection and preserve failed recovery as unverified.",
  "Keep this known-outcome integration replay separate from new holdout science and task-return claims."
 ],
 "execution_counts":{"new_runtime_instances":0,"new_quality_gate_calls":0,"new_model_calls":0,"new_patch_calls":0,"new_restore_calls":0,"new_fit_calls":0,"readonly_catalogue_parse_processes":1},
 "runnable_integration_protocol_frozen":False,
 "reason_no_protocol":"Existing API cannot perform the requested actual-Torch-quality join; no nominal substitute execution proposed.",
 "CI_source_or_production_changed":False
}
with (out/"RESULT.json").open("x") as f:json.dump(summary,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({"result":summary["result"],"guard_available":True,"allowed_fields":summary["actual_native_gate"]["allowed_top_level_fields"],"new_quality_gate_calls":0,"result_sha256":hashlib.sha256((out/"RESULT.json").read_bytes()).hexdigest()},indent=2))
