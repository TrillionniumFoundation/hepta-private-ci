"""Exact scoped contract for one known owned/bound, cancelled unstarted task.
This is distinct from allocation_unknown retirement and never grants allocation.
"""
from __future__ import annotations
import copy,hashlib,json
from contextlib import contextmanager
from datetime import datetime,timezone

REQUEST="wsp-fresh32-colab-freeze-20261215-5177-v2"
KEY="hc-29fff70c2f987361fc9339ce37390e4262338c1f"
ADAPTER="8a50ca95-1d1d-4ea3-98cd-067144b56830"
MANAGER_PHASE="unstarted_runtime_absent"
ROUTER_PHASE="CLEANED_UNSTARTED_RUNTIME_ABSENT"
OBS_SCHEMA="colab-owned-bound-endpoint-absence-v1"
PROOF_SCHEMA="hepta-colab-owned-bound-unstarted-absence-v1"
ROUTER_SCHEMA="hepta-compute-owned-bound-unstarted-absence-v1"
ORIGINAL_MANAGER=json.loads("{\"account_email\":\"qiqianpkugsm@gmail.com\",\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"baseline_kernel_ids\":[],\"bound_resource_contract_sha256\":\"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae\",\"client_session_id\":\"1d00c8e9-aeb4-470b-a230-af02b3aca450\",\"created_at\":\"2026-12-16T11:32:58.743991+00:00\",\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"intent\":{\"accelerator\":\"NONE\",\"kind\":\"cpu\",\"shape\":\"standard\"},\"jobs_ledger_initialized_before_kernel\":true,\"jobs_state_dir\":\"/home/qian-qi/.local/state/hepta-colab/jobs\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"kernel_path\":\"hepta_c794202cd0a94189b11d4c8442f552f2.ipynb\",\"kernel_submit_attempts\":1,\"key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"notebook_hash\":\"784ffd7f-d146-41f4-9836-2b64e86ee894\",\"owned_kernel\":true,\"owned_runtime\":true,\"phase\":\"bound\",\"profile_hash\":\"993433702e132def2e5b86262586169a407c878908123b165900e2b7f6a52b61\",\"profile_path\":\"/home/qian-qi/.local/state/hepta-colab/profiles/011a64c2165a28290819614441bb23f5d0b732a314543f3be544489e81d4dd5b.json\",\"requested_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"resource_contract\":{\"limits\":{\"max_artifact_bytes\":33554432,\"max_output_bytes\":8388608,\"max_wall_seconds\":600},\"name\":\"legacy-600s-32m-v1\",\"schema\":\"hepta-colab-resource-v1\",\"sha256\":\"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae\"},\"runtime_submit_attempts\":1,\"schema\":1,\"selection\":{\"eligibility_evidence\":\"public_runtime_specs_eligible_true\",\"source\":\"eligible_new_runtime\",\"spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"}},\"server_session_id\":\"696f4666-fb93-4193-b3d2-d6918abaf9f8\",\"session_name\":\"hepta-13e86483f28f473abe52fb72392a6fc5\",\"updated_at\":\"2026-12-16T11:33:22.802073+00:00\"}\n")
ORIGINAL_ROUTER=json.loads("{\"account\":\"qiqian\",\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"adapter_job_id\":\"8a50ca95-1d1d-4ea3-98cd-067144b56830\",\"created_at\":\"2026-12-16T11:30:08.658369+00:00\",\"digest\":\"7c97c615a6c48a231689a542f5f667840b74fc84054a64992031b9f6431f4c65\",\"effects\":{\"allocate\":{\"at\":\"2026-12-16T11:32:47.526929+00:00\",\"status\":\"confirmed\"},\"bind\":{\"at\":\"2026-12-16T11:33:03.710221+00:00\",\"status\":\"confirmed\"},\"cancel_unstarted\":{\"at\":\"2026-12-16T11:45:45.493312+00:00\",\"status\":\"confirmed\"},\"close_unstarted\":{\"at\":\"2026-12-16T11:45:46.248801+00:00\",\"error_code\":\"BOOTSTRAP_OPERATION_FAILED\",\"status\":\"unknown\"},\"input_stage\":{\"at\":\"2026-12-16T11:33:23.942432+00:00\",\"status\":\"unknown\"},\"submit_local\":{\"at\":\"2026-12-16T11:33:22.904246+00:00\",\"status\":\"confirmed\"}},\"evaluation\":{\"automatic_account_rotation\":false,\"candidates\":[{\"account\":\"qiqian\",\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"active_runtime_count\":0,\"allocation_blockers\":[],\"authenticated\":true,\"blockers\":[],\"completed_at\":\"2026-12-16T11:30:08.555006+00:00\",\"observed_at\":\"2026-12-16T11:29:41.395813+00:00\",\"profile_binding_ready\":true,\"provider\":\"colab\",\"ready\":true,\"resource\":{\"accelerator\":\"cpu\",\"eligibility_evidence\":\"public_runtime_specs_eligible_true\",\"eligible\":true}}],\"elapsed_seconds\":27.16,\"observed_at\":\"2026-12-16T11:30:08.555231+00:00\",\"quota_is_allocation_guarantee\":false,\"schema\":\"hepta-compute-evaluation-v1\"},\"events\":[{\"at\":\"2026-12-16T11:30:08.658396+00:00\",\"event\":\"planned\"},{\"at\":\"2026-12-16T11:32:43.293982+00:00\",\"event\":\"execution_claimed\"},{\"at\":\"2026-12-16T11:32:47.526956+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"allocate\"},{\"at\":\"2026-12-16T11:33:03.700055+00:00\",\"event\":\"effect_response_received\",\"stage\":\"allocate\"},{\"at\":\"2026-12-16T11:33:03.710232+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"bind\"},{\"at\":\"2026-12-16T11:33:22.896698+00:00\",\"event\":\"effect_response_received\",\"stage\":\"bind\"},{\"at\":\"2026-12-16T11:33:22.904270+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"submit_local\"},{\"at\":\"2026-12-16T11:33:23.926200+00:00\",\"event\":\"effect_response_received\",\"stage\":\"submit_local\"},{\"at\":\"2026-12-16T11:33:23.939420+00:00\",\"event\":\"adapter_job_bound\"},{\"at\":\"2026-12-16T11:33:23.942450+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"input_stage\"},{\"at\":\"2026-12-16T11:33:53.984730+00:00\",\"event\":\"effect_response_received\",\"stage\":\"input_stage\"},{\"at\":\"2026-12-16T11:33:53.988374+00:00\",\"event\":\"colab_input_stage_checked\",\"ready\":false},{\"at\":\"2026-12-16T11:42:10.876116+00:00\",\"event\":\"original_colab_input_owner_observed\",\"ready\":false},{\"at\":\"2026-12-16T11:45:44.715310+00:00\",\"event\":\"original_colab_input_owner_observed\",\"ready\":false},{\"at\":\"2026-12-16T11:45:45.488728+00:00\",\"event\":\"original_local_submit_key_observed\"},{\"at\":\"2026-12-16T11:45:45.493323+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"cancel_unstarted\"},{\"at\":\"2026-12-16T11:45:46.242047+00:00\",\"event\":\"effect_response_received\",\"stage\":\"cancel_unstarted\"},{\"at\":\"2026-12-16T11:45:46.246322+00:00\",\"event\":\"local_unstarted_cancellation_confirmed\"},{\"at\":\"2026-12-16T11:45:46.248807+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"close_unstarted\"},{\"at\":\"2026-12-16T11:46:08.808552+00:00\",\"error_code\":\"BOOTSTRAP_OPERATION_FAILED\",\"event\":\"effect_response_unconfirmed\",\"stage\":\"close_unstarted\"}],\"execution_configuration\":{\"network\":\"provider_default\",\"visibility\":\"authenticated_account_runtime\"},\"execution_source\":{\"manifest_sha256\":\"28f31f1fdd7a28aec492802116fb92445f51585d1d97eaf5569f76ecfde1d821\",\"original_sha256\":\"5fcab3e09bd3626c6dcf69fa203d10932e8d301429a2bb0d5ce387845758d31d\",\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/29fff70c2f987361fc9339ce37390e4262338c1f19a31a4f2cdb83f9f2112fcf/execution-colab-inputs.py\",\"protocol\":\"colab-private-input-envelope-v1\",\"sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\"},\"intent\":{\"accelerator\":\"cpu\",\"artifacts\":[\"FRESH_FREEZE_ORIGINALS.zip\",\"FRESH_FREEZE_RECEIPT.json\",\"hepta-input-attestation.json\"],\"colab_job_release\":\"wsp-private-inputs-folded-20261215-5177-v2\",\"kaggle_internet\":false,\"kaggle_private\":true,\"private_input_files\":[{\"bytes\":3614720,\"name\":\"FREEZE_INPUTS.tar\",\"sha256\":\"f2b8d818e98d2ee7f4129fe21711b8ff8adff576d80a0e8ed7353a030e2e0674\"}],\"private_input_manifest_sha256\":\"28f31f1fdd7a28aec492802116fb92445f51585d1d97eaf5569f76ecfde1d821\",\"private_input_total_bytes\":3614720,\"requested_account\":\"qiqian\",\"requested_provider\":\"colab\",\"source_sha256\":\"5fcab3e09bd3626c6dcf69fa203d10932e8d301429a2bb0d5ce387845758d31d\",\"timeout\":600},\"lease_until\":0,\"private_input_manifest\":\"/home/qian-qi/.local/state/hepta-compute/jobs/29fff70c2f987361fc9339ce37390e4262338c1f19a31a4f2cdb83f9f2112fcf/private-input-manifest.json\",\"provider\":\"colab\",\"provider_request_id\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"provision_key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"receipts\":{\"allocate\":{\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"kernel_submit_attempts\":0,\"key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"owned_kernel\":false,\"owned_runtime\":true,\"phase\":\"runtime_ready\",\"runtime_submit_attempts\":1,\"updated_at\":\"2026-12-16T11:33:03.636321+00:00\"},\"bind\":{\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"kernel_submit_attempts\":1,\"key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"owned_kernel\":true,\"owned_runtime\":true,\"phase\":\"bound\",\"profile_hash\":\"993433702e132def2e5b86262586169a407c878908123b165900e2b7f6a52b61\",\"runtime_submit_attempts\":1,\"updated_at\":\"2026-12-16T11:33:22.802073+00:00\"},\"cancel_unstarted\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\",\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"error_code\":null,\"job_id\":\"8a50ca95-1d1d-4ea3-98cd-067144b56830\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"local_only_cancel\":true,\"payload_sha256\":\"7d3b0d07e5cdb46ff4d2ba99a65d7ec88936f25c0d1e0b8078796cd3af712244\",\"session_id\":\"1d00c8e9-aeb4-470b-a230-af02b3aca450\",\"state\":\"cancelled\",\"submit_attempts\":0,\"updated_at\":1797421546.2086594},\"input_stage\":{\"atomic_conditional_PUT_claimed\":false,\"context\":{\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"code_sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\",\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"job_id\":\"8a50ca95-1d1d-4ea3-98cd-067144b56830\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"manifest_sha256\":\"28f31f1fdd7a28aec492802116fb92445f51585d1d97eaf5569f76ecfde1d821\",\"payload_sha256\":\"7d3b0d07e5cdb46ff4d2ba99a65d7ec88936f25c0d1e0b8078796cd3af712244\",\"profile_hash\":\"993433702e132def2e5b86262586169a407c878908123b165900e2b7f6a52b61\",\"provider_request_id\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"provision_key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"router_account_lock\":{\"device\":66306,\"inode\":30980802,\"path\":\"/home/qian-qi/.local/state/hepta-compute/locks/account-65deb115f9d05a96b1a86532407fa8094244a4ec296a63b75f50d75cc899acb5.lock\"},\"schema\":\"hepta-colab-private-input-context-v1\",\"session_id\":\"1d00c8e9-aeb4-470b-a230-af02b3aca450\",\"task_id\":\"wsp-fresh32-colab-freeze-20261215-5177-v2\",\"task_intent_sha256\":\"7c97c615a6c48a231689a542f5f667840b74fc84054a64992031b9f6431f4c65\"},\"effects\":{\"FREEZE_INPUTS.tar\":{\"error_code\":\"INPUT_READBACK_UNCLASSIFIED\",\"error_type\":\"FileNotFoundError\",\"status\":\"unknown\",\"write_attempts\":1},\"OWNER.json\":{\"observation\":{\"bytes\":1205,\"sha256\":\"8d27e07d2275056dfa280c748f4489171625020e566f80b8823029eb6403397f\"},\"status\":\"confirmed\",\"write_attempts\":1},\"__directory__\":{\"observation\":{\"type\":\"directory\"},\"status\":\"confirmed\",\"write_attempts\":1}},\"files\":[{\"bytes\":3614720,\"name\":\"FREEZE_INPUTS.tar\",\"sha256\":\"f2b8d818e98d2ee7f4129fe21711b8ff8adff576d80a0e8ed7353a030e2e0674\"}],\"manifest_sha256\":\"28f31f1fdd7a28aec492802116fb92445f51585d1d97eaf5569f76ecfde1d821\",\"namespace_precondition\":\"exclusive task runtime; no external writer\",\"no_kernel_execution\":true,\"no_remote_delete\":true,\"remote_effect_unknown\":true,\"remote_root\":\"/content/hepta_inputs_c72846618caed24a25d16e0597e6830db2e93b69\",\"schema\":\"hepta-colab-private-input-receipt-v1\",\"status\":\"RECONCILIATION_REQUIRED\",\"total_bytes\":3614720},\"submit_local\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\",\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"error_code\":null,\"job_id\":\"8a50ca95-1d1d-4ea3-98cd-067144b56830\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"local_only_cancel\":false,\"payload_sha256\":\"7d3b0d07e5cdb46ff4d2ba99a65d7ec88936f25c0d1e0b8078796cd3af712244\",\"session_id\":\"1d00c8e9-aeb4-470b-a230-af02b3aca450\",\"state\":\"queued\",\"submit_attempts\":0,\"updated_at\":1797420803.8729699}},\"request_id\":\"wsp-fresh32-colab-freeze-20261215-5177-v2\",\"router_version\":\"0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+colab-private-bytes-research-v1\",\"schema\":\"hepta-compute-job-v1\",\"source\":\"/home/qian-qi/.local/state/hepta-compute/jobs/29fff70c2f987361fc9339ce37390e4262338c1f19a31a4f2cdb83f9f2112fcf/source.py\",\"state\":\"RECONCILIATION_REQUIRED\",\"submit_lookup\":{\"absence_verified\":false,\"found\":true,\"idempotency_key\":\"hc-29fff70c2f987361fc9339ce37390e4262338c1f\",\"job\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\",\"endpoint\":\"m-s-use4a6-3329jolyres3w\",\"error_code\":null,\"job_id\":\"8a50ca95-1d1d-4ea3-98cd-067144b56830\",\"kernel_id\":\"4be749a7-c114-4c2a-bc66-111711e3e29e\",\"local_only_cancel\":false,\"payload_sha256\":\"7d3b0d07e5cdb46ff4d2ba99a65d7ec88936f25c0d1e0b8078796cd3af712244\",\"session_id\":\"1d00c8e9-aeb4-470b-a230-af02b3aca450\",\"state\":\"queued\",\"submit_attempts\":0,\"updated_at\":1797420803.8729699},\"ledger_present\":true,\"profile_hash\":\"993433702e132def2e5b86262586169a407c878908123b165900e2b7f6a52b61\",\"request\":{\"artifacts\":[\"FRESH_FREEZE_ORIGINALS.zip\",\"FRESH_FREEZE_RECEIPT.json\",\"hepta-input-attestation.json\"],\"code_sha256\":\"b6d4d8043cea999bd529a3ac48be887a3433e9da6c92276a269791a98bf0760f\",\"runner_matches_current\":true,\"runner_sha256\":\"ede149403090f253db3217f34c0c694ebeb36f2e1f204b90a313adffdccd1ac3\",\"wall_seconds\":600}},\"updated_at\":\"2026-12-16T11:46:08.808530+00:00\"}")
ORIGINAL_MANAGER_RAW={"bytes":1789,"sha256":"e86e8426665194fb8efcf5028850236a2d9f1bcac2d51122f5e046320408e973"}
ORIGINAL_ROUTER_RAW={"bytes":10458,"sha256":"2113c4fb8f2a5e713500ebcb95f9cb5fa7e6ca9e115a1068bbcb74a996eec79c"}
OBS_KEYS={"schema","scope","scope_sha256","read_started_at","observed_at","response_type",
 "notebook_identity_verified","variant_accelerator_identity_verified","request_spec_bound",
 "shape_echo_available","account_identity_verified","provider_read_count","original_endpoint_count",
 "assignment_list_count","consumption_assignment_count","assignment_endpoint_ids_unique",
 "global_account_idle_claimed","new_allocation_authority","foreign_resources_mutated"}
LEDGER_COLUMNS=("job_id","idempotency_key","profile_hash","payload_sha256","code_sha256",
 "endpoint","kernel_id","session_id","state","submit_attempts","dispatched_at",
 "worker_pid","worker_start_ticks","receipt_json","manifest_json")
PROOF_KEYS={"schema","original_record","original_record_identity","original_phase",
 "historical_runtime_allocation","cleanup_reason","never_dispatched",
 "current_original_runtime_absence_verified","release_performed_by_this_task","provider_mutations",
 "original_request_must_not_be_replayed","atomic_provider_snapshot",
 "future_runtime_absence_impossibility_proven","ledger","observations","checked_at",
 "scope_sha256","age_gate_role","global_account_idle_claimed","new_allocation_authority"}
class ContractError(Exception):
 def __init__(self,code):self.code=code;super().__init__(code)
def need(ok,code):
 if not ok:raise ContractError(code)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def stamp(x):
 need(type(x) is str,"STALE_BOUND_TIME_INVALID")
 try:r=datetime.fromisoformat(x.replace("Z","+00:00"))
 except (ValueError,TypeError):raise ContractError("STALE_BOUND_TIME_INVALID") from None
 need(r.tzinfo is not None and r.utcoffset() is not None,"STALE_BOUND_TIME_INVALID")
 return r.astimezone(timezone.utc)
def original_manager(r):
 need(type(r) is dict and canonical(r)==canonical(ORIGINAL_MANAGER),"STALE_BOUND_ORIGINAL_MANAGER_CHANGED")
def original_router(r):
 need(type(r) is dict and canonical(r)==canonical(ORIGINAL_ROUTER),"STALE_BOUND_ORIGINAL_ROUTER_CHANGED")
def scope():
 r=ORIGINAL_MANAGER
 return {"request_id":REQUEST,"key":KEY,"notebook_hash":r["notebook_hash"],
  "requested_spec":copy.deepcopy(r["requested_spec"]),"endpoint":r["endpoint"],"kernel_id":r["kernel_id"],
  "profile_hash":r["profile_hash"],"client_session_id":r["client_session_id"],"adapter_job_id":ADAPTER,
  "account_identity_sha256":hashlib.sha256(("colab:"+r["account_email"].strip().casefold()).encode()).hexdigest(),
  "resource_contract_sha256":r["resource_contract"]["sha256"]}
def observation(o,checked,maximum_age=60):
 s=scope()
 need(type(o) is dict and set(o)==OBS_KEYS and o["schema"]==OBS_SCHEMA
  and canonical(o["scope"])==canonical(s) and o["scope_sha256"]==digest(s)
  and o["response_type"]=="GetAssignmentResponse","STALE_BOUND_TYPED_SCOPE_INVALID")
 need(all(o[k] is True for k in ("notebook_identity_verified","variant_accelerator_identity_verified",
  "request_spec_bound","account_identity_verified","assignment_endpoint_ids_unique"))
  and all(o[k] is False for k in ("shape_echo_available","global_account_idle_claimed",
   "new_allocation_authority","foreign_resources_mutated")),"STALE_BOUND_TYPED_IDENTITY_INVALID")
 need(type(o["provider_read_count"]) is int and o["provider_read_count"]==3
  and type(o["original_endpoint_count"]) is int and o["original_endpoint_count"]==0
  and type(o["assignment_list_count"]) is int and 0<=o["assignment_list_count"]<=64
  and type(o["consumption_assignment_count"]) is int and 0<=o["consumption_assignment_count"]<=100000,
  "STALE_BOUND_ENDPOINT_NOT_CONFIRMED_ABSENT")
 # Global counts are observations only. They are deliberately not an idle/capacity gate.
 start,end=stamp(o["read_started_at"]),stamp(o["observed_at"])
 need(0<=(end-start).total_seconds()<=60 and 0<=(stamp(checked)-end).total_seconds()<=maximum_age,
  "STALE_BOUND_OBSERVATION_TIME_INVALID")
 return start,end

def ledger_evidence(db,observed_at):
 rows=db.execute("SELECT "+",".join(LEDGER_COLUMNS)+" FROM jobs WHERE endpoint=? ORDER BY job_id",
  (ORIGINAL_MANAGER["endpoint"],)).fetchmany(65)
 need(len(rows)<=64,"STALE_BOUND_LEDGER_ROW_CAP")
 events=db.execute("SELECT e.event FROM events e JOIN jobs j ON e.job_id=j.job_id "
  "WHERE j.endpoint=? AND e.event IN ('dispatch_claimed','cloud_observed') LIMIT 2",
  (ORIGINAL_MANAGER["endpoint"],)).fetchall()
 result={"schema":"hepta-fixed-endpoint-unstarted-ledger-v1","jobs_state_dir":ORIGINAL_MANAGER["jobs_state_dir"],
  "scope":"all_account_ledger_jobs_on_original_endpoint","endpoint":ORIGINAL_MANAGER["endpoint"],
  "rows":[{k:r[k] for k in LEDGER_COLUMNS} for r in rows],"dispatch_events":[r[0] for r in events],
  "observed_at":observed_at}
 validate_ledger(result);return result
def validate_ledger(x):
 need(type(x) is dict and set(x)=={"schema","jobs_state_dir","scope","endpoint","rows","dispatch_events","observed_at"}
  and x["schema"]=="hepta-fixed-endpoint-unstarted-ledger-v1"
  and x["jobs_state_dir"]==ORIGINAL_MANAGER["jobs_state_dir"]
  and x["scope"]=="all_account_ledger_jobs_on_original_endpoint"
  and x["endpoint"]==ORIGINAL_MANAGER["endpoint"]
  and type(x["rows"]) is list and 1<=len(x["rows"])<=64 and x["dispatch_events"]==[],
  "STALE_BOUND_LEDGER_INVALID")
 need(stamp(x["observed_at"])>=max(stamp(ORIGINAL_MANAGER["updated_at"]),stamp(ORIGINAL_ROUTER["updated_at"])),
  "STALE_BOUND_LEDGER_PREDATES_ORIGINAL_HISTORY")
 seen=set();own=[]
 for r in x["rows"]:
  need(type(r) is dict and set(r)==set(LEDGER_COLUMNS),"STALE_BOUND_LEDGER_SCHEMA")
  need(type(r["job_id"]) is str and r["job_id"] not in seen,"STALE_BOUND_LEDGER_DUPLICATE")
  seen.add(r["job_id"])
  need(r["endpoint"]==ORIGINAL_MANAGER["endpoint"] and r["state"]=="cancelled"
   and type(r["submit_attempts"]) is int and r["submit_attempts"]==0
   and all(r[k] is None for k in ("dispatched_at","worker_pid","worker_start_ticks","receipt_json","manifest_json")),
   "STALE_BOUND_JOB_MAY_HAVE_DISPATCHED")
  if r["job_id"]==ADAPTER:own.append(r)
 need(len(own)==1,"STALE_BOUND_ORIGINAL_ADAPTER_MISSING")
 r=own[0];c=ORIGINAL_ROUTER["receipts"]["cancel_unstarted"]
 need(r["idempotency_key"]==KEY and r["profile_hash"]==ORIGINAL_MANAGER["profile_hash"]
  and r["kernel_id"]==ORIGINAL_MANAGER["kernel_id"] and r["session_id"]==ORIGINAL_MANAGER["client_session_id"]
  and r["code_sha256"]==c["code_sha256"] and r["payload_sha256"]==c["payload_sha256"],
  "STALE_BOUND_ORIGINAL_ADAPTER_CHANGED")
def manager_transition(original,ledger,observations,checked_at):
 original_manager(original);validate_ledger(ledger)
 need(type(observations) is list and len(observations)==2,"STALE_BOUND_TWO_INTERNAL_OBSERVATIONS_REQUIRED")
 one=observation(observations[0],checked_at);two=observation(observations[1],checked_at)
 need(2<=(two[0]-one[1]).total_seconds()<=60,"STALE_BOUND_OBSERVATION_ORDER")
 need(stamp(ledger["observed_at"])<=one[0] and
  0<=(stamp(checked_at)-stamp(ledger["observed_at"])).total_seconds()<=120,"STALE_BOUND_LEDGER_TIME")
 proof={"schema":PROOF_SCHEMA,"original_record":copy.deepcopy(original),"original_record_identity":ORIGINAL_MANAGER_RAW,
  "original_phase":"bound","historical_runtime_allocation":"confirmed_owned_and_bound",
  "cleanup_reason":"unstarted_compute","never_dispatched":True,"current_original_runtime_absence_verified":True,
  "release_performed_by_this_task":False,"provider_mutations":0,"original_request_must_not_be_replayed":True,
  "atomic_provider_snapshot":False,"future_runtime_absence_impossibility_proven":False,
  "ledger":copy.deepcopy(ledger),"observations":copy.deepcopy(observations),"checked_at":checked_at,
  "scope_sha256":digest(scope()),"age_gate_role":"stability_only",
  "global_account_idle_claimed":False,"new_allocation_authority":False}
 out=copy.deepcopy(original);out.update(phase=MANAGER_PHASE,updated_at=checked_at,
  cleanup_reason="unstarted_compute",never_dispatched=True,unstarted_absence_reconciliation=proof)
 validate_manager_terminal(out);return out
def validate_manager_terminal(r):
 need(type(r) is dict and r.get("phase")==MANAGER_PHASE,"STALE_BOUND_TERMINAL_REQUIRED")
 p=r.get("unstarted_absence_reconciliation")
 need(type(p) is dict and set(p)==PROOF_KEYS and p["schema"]==PROOF_SCHEMA
  and p["original_record_identity"]==ORIGINAL_MANAGER_RAW,"STALE_BOUND_PROOF_SCHEMA")
 original_manager(p["original_record"]);validate_ledger(p["ledger"])
 need(p["original_phase"]=="bound" and p["historical_runtime_allocation"]=="confirmed_owned_and_bound"
  and p["cleanup_reason"]=="unstarted_compute" and p["never_dispatched"] is True
  and p["current_original_runtime_absence_verified"] is True and p["release_performed_by_this_task"] is False
  and type(p["provider_mutations"]) is int and p["provider_mutations"]==0
  and p["original_request_must_not_be_replayed"] is True and p["atomic_provider_snapshot"] is False
  and p["future_runtime_absence_impossibility_proven"] is False and p["age_gate_role"]=="stability_only"
  and p["global_account_idle_claimed"] is False and p["new_allocation_authority"] is False
  and p["scope_sha256"]==digest(scope()),"STALE_BOUND_PROOF_SEMANTICS")
 need(type(p["observations"]) is list and len(p["observations"])==2,"STALE_BOUND_TWO_INTERNAL_OBSERVATIONS_REQUIRED")
 a=observation(p["observations"][0],p["checked_at"]);b=observation(p["observations"][1],p["checked_at"])
 need(2<=(b[0]-a[1]).total_seconds()<=60 and stamp(p["ledger"]["observed_at"])<=a[0]
  and 0<=(stamp(p["checked_at"])-stamp(p["ledger"]["observed_at"])).total_seconds()<=120,
  "STALE_BOUND_PROOF_TIME")
 want=copy.deepcopy(ORIGINAL_MANAGER);want.update(phase=MANAGER_PHASE,updated_at=r["updated_at"],
  cleanup_reason="unstarted_compute",never_dispatched=True,unstarted_absence_reconciliation=p)
 need(canonical(want)==canonical(r) and stamp(r["updated_at"])>=stamp(p["checked_at"]),
  "STALE_BOUND_HISTORY_CHANGED")
 return p
def observe_and_prepare(original,ledger,backend,clock,sleeper):
 original_manager(original);validate_ledger(ledger);obs=[]
 for index in range(2):
  if index:sleeper(2.01)
  v=backend.confirm_bound_endpoint_absence(original)
  observation(v,clock());obs.append(v)
 return manager_transition(original,ledger,obs,clock())

def outcome():
 return {"provider_terminal_state":"owned_runtime_currently_absent_unstarted",
  "compute_succeeded":False,"resource_released":False,"resource_currently_absent":True,
  "release_performed_by_this_task":False,"never_dispatched":True,
  "historical_runtime_allocation":"confirmed_owned_and_bound",
  "original_request_must_not_be_replayed":True,"future_runtime_absence_impossibility_proven":False,
  "global_account_idle_claimed":False,"new_allocation_authority":False}
def router_transition(original,manager,at):
 original_router(original);validate_manager_terminal(manager);stamp(at)
 need(stamp(at)>=stamp(manager["unstarted_absence_reconciliation"]["checked_at"]),"STALE_BOUND_ROUTER_TIME")
 out=copy.deepcopy(original);out.update(state=ROUTER_PHASE,lease_until=0,updated_at=at)
 out["unstarted_absence_cleanup"]={"schema":ROUTER_SCHEMA,"original_router_identity":ORIGINAL_ROUTER_RAW,
  "manager_record":copy.deepcopy(manager),"confirmed_at":at,"provider_mutations":0,
  "original_request_must_not_be_replayed":True}
 out["outcome"]=outcome()
 out["events"].append({"at":at,"event":"owned_unstarted_runtime_absence_confirmed","provider_mutations":0})
 validate_router_terminal(out);return out
def validate_router_terminal(r):
 need(type(r) is dict and r.get("state")==ROUTER_PHASE,"STALE_BOUND_ROUTER_TERMINAL_REQUIRED")
 p=r.get("unstarted_absence_cleanup")
 need(type(p) is dict and set(p)=={"schema","original_router_identity","manager_record","confirmed_at",
  "provider_mutations","original_request_must_not_be_replayed"} and p["schema"]==ROUTER_SCHEMA
  and p["original_router_identity"]==ORIGINAL_ROUTER_RAW and type(p["provider_mutations"]) is int
  and p["provider_mutations"]==0 and p["original_request_must_not_be_replayed"] is True,
  "STALE_BOUND_ROUTER_PROOF")
 validate_manager_terminal(p["manager_record"])
 at=p["confirmed_at"];stamp(at)
 need(stamp(at)>=stamp(p["manager_record"]["unstarted_absence_reconciliation"]["checked_at"]),
  "STALE_BOUND_ROUTER_TIME")
 want=copy.deepcopy(ORIGINAL_ROUTER);want.update(state=ROUTER_PHASE,lease_until=0,updated_at=r["updated_at"],
  unstarted_absence_cleanup=p,outcome=outcome())
 want["events"].append({"at":at,"event":"owned_unstarted_runtime_absence_confirmed","provider_mutations":0})
 need(canonical(want)==canonical(r) and stamp(r["updated_at"])>=stamp(at),"STALE_BOUND_ROUTER_HISTORY_CHANGED")
 return p
@contextmanager
def readonly_authorization():
 # Only deny credential mutations/refresh; never supply or waive credentials.
 from colab_cli import auth
 import keyring
 from google.oauth2.credentials import Credentials
 def deny(*a,**k):raise ContractError("STALE_BOUND_READONLY_AUTH_REFRESH_REQUIRED")
 old=[]
 try:
  for obj,name in ((auth,"_save_token_to_keyring"),(auth,"_run_remote_flow"),
   (keyring,"set_password"),(keyring,"delete_password"),(Credentials,"refresh")):
   if hasattr(obj,name):old.append((obj,name,getattr(obj,name)));setattr(obj,name,deny)
  yield
 finally:
  for obj,name,value in reversed(old):setattr(obj,name,value)
