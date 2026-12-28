"""Read-only metadata of an already trained ACT candidate; no model or source trials."""
import collections, hashlib, json, math, os, stat, sys, time
from pathlib import Path
START=time.monotonic()
def sha(x):return hashlib.sha256(x).hexdigest()
def pinned(path,expected,maximum):
 p=Path(path)
 if not p.is_absolute() or p.resolve()!=p:raise RuntimeError("PATH_IDENTITY")
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
 try:
  b=os.fstat(fd)
  if not stat.S_ISREG(b.st_mode) or b.st_size>maximum:raise RuntimeError("SIZE_OR_TYPE")
  raw=b""
  while True:
   x=os.read(fd,1048576)
   if not x:break
   raw+=x
  a=os.fstat(fd)
  ident=lambda z:(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  if ident(a)!=ident(b) or sha(raw)!=expected:raise RuntimeError("PIN")
  return json.loads(raw),{"sha256":sha(raw),"bytes":len(raw)}
 finally:os.close(fd)
cfg=json.loads(sys.stdin.read())
job,jp=pinned(cfg["job"],"6aa613e66402422a3a3e8061d5d4b64543579e4823518dd39cccd2d39131b5a5",1048576)
candidate,cp=pinned(cfg["candidate"],"4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9",1048576)
if candidate["adapter_sha256"]!="94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0":
 raise RuntimeError("CANDIDATE_SOURCE")
src,sp=pinned(job["closed_action_source"],job["closed_action_source_sha256"],32*1048576)
if src["source_id"]!=job["closed_action_source_id"] or src["source_id"]!=candidate["closed_action_source_id"]:
 raise RuntimeError("CLOSED_SOURCE_BINDING")
rows=src["closed_source"]["rows"];by={r["row_id"]:r for r in rows}
if len(by)!=len(rows):raise RuntimeError("DUPLICATE_ROWS")
labels={r["row_id"]:max(range(7),key=lambda k:r["frozen_parent_probs"][k])==r["target_class"] for r in rows}
if any(type(r["parent_correct"]) is not bool or r["parent_correct"]!=labels[r["row_id"]] for r in rows):
 raise RuntimeError("PARENT_CORRECT_LABEL")
cutoff=src["training_cutoff_ms"]
if any(not(r["anchor_ms"]<r["future_outcome_available_ms"]<=cutoff) for r in rows):
 raise RuntimeError("LABEL_AFTER_CUTOFF")
pairs=src["pair_row_ids"];cal=[by[k] for k in src["calibration_row_ids"]]
if any(len(p)!=2 or sum(by[k]["parent_correct"] for k in p)!=1 for p in pairs):
 raise RuntimeError("PAIR_BALANCE")
flat=[k for p in pairs for k in p]
if len(set(flat))!=len(flat):raise RuntimeError("PAIR_REUSE")
profile=candidate["action_training_profile"];phase=candidate["action_phase"];steps=phase["steps"]
counts={"ACT_correct":sum(r["parent_correct"] for r in cal),"ESCALATE_wrong":sum(not r["parent_correct"] for r in cal)}
if counts!=profile["labels"] or len(steps)!=4*len(pairs):raise RuntimeError("PROFILE_COUNTS")
if any(s["closed_action_row_ids"]!=pairs[i%len(pairs)] or s["epoch"]!=i//len(pairs)+1 for i,s in enumerate(steps)):
 raise RuntimeError("STEP_PAIR_ORDER")
T=profile["action_temperature_training_only"]
if not math.isfinite(T) or T<1 or T!=profile["training_p90_abs_action_logit_margin"]:raise RuntimeError("TEMPERATURE")
known_keys=["schema","action_temperature_training_only","training_p90_abs_action_logit_margin","training_rows","labels",
 "action_optimizer_admitted","batch_balance_strategy","action_gradient_target","action_distribution_scope",
 "raw_pretrained_action_logit_interface_unchanged","action_head_trade_permission","price_population_filtered_by_action_labels",
 "action_refusal_reason","profile_id","train_cutoff_ms","training_row_ids_digest"]
phase_keys=["schema","profile","unique_rows","attempted_steps","applied_steps","rolled_back_steps","gradient_presentations",
 "price_parameters_unchanged","encoder_parameters_unchanged","repeated_presentations_are_new_independent_rows"]
numbers=lambda key:{"min":min(float(s[key]) for s in steps),"max":max(float(s[key]) for s in steps),
 "first":float(steps[0][key]),"last":float(steps[-1][key])}
res={"schema":"wsp.r22.source94.ACT-training-loop-metadata.v1","observed_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
 "input_pins":{"job":jp,"candidate":cp,"closed_source":sp},"adapter_sha256":candidate["adapter_sha256"],
 "configured_parent_candidate_id":candidate["parent_id"],"candidate_id":candidate["candidate_id"],
 "objective_schema":candidate["objective"]["schema"],"job_objective_schema":job["objective"]["schema"],
 "action_output_profile":candidate.get("action_output_profile"),"action_head_trained":candidate.get("action_head_trained"),
 "action_optimizer_admitted":candidate.get("action_optimizer_admitted"),"action_update_steps":candidate.get("action_update_steps"),
 "action_profile":{k:profile[k] for k in known_keys if k in profile},
 "phase":{k:phase[k] for k in phase_keys if k in phase},
 "phase_diagnostics":candidate.get("action_phase_diagnostics"),"adapter_validation":candidate.get("action_adapter_validation"),
 "source":{"source_id":src["source_id"],"all_closed_rows":len(rows),"closed_labels":{"ACT_correct":sum(r["parent_correct"] for r in rows),
 "ESCALATE_wrong":sum(not r["parent_correct"] for r in rows)},"calibration_rows":len(cal),"disjoint_pairs":len(pairs),
 "selected_gradient_rows":len(flat),"labels_recomputed_from_stored_frozen_parent_probs_and_target":True,
 "all_labels_mature_by_frozen_cutoff":True,"selected_pair_balance_pass":True,
 "all_original_prediction_files_reverified_in_this_metadata_job":False,
 "source_manifest":src["closed_source"]["manifest"]},
 "step_summary":{"loss":numbers("action_loss"),"gradient_norm_before_clip":numbers("gradient_norm_before_clip"),
 "stored_gradient_digest_unique":len(set(s["gradient_digest"] for s in steps)),"all_gradient_digests_nonempty":all(isinstance(s["gradient_digest"],str) and len(s["gradient_digest"])==64 for s in steps),
 "per_tensor_actual_gradients_not_stored_here":True,"exact_pair_order_matches_frozen_source":True,
 "step_records_sha256":sha(json.dumps(steps,sort_keys=True,separators=(",",":")).encode())},
 "raw_input_rows_emitted":False,"new_labels_or_new_holdout":False,"model_forward_count":0,
 "optimizer_steps_started":0,"production_writes":False,"source_files_written":False,"seconds":time.monotonic()-START}
print(json.dumps(res,sort_keys=True,indent=2),flush=True)
