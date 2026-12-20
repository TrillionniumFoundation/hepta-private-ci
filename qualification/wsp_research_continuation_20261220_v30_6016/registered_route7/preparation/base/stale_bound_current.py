"""Exact scoped contract for one known owned/bound, cancelled unstarted task.
This is distinct from allocation_unknown retirement and never grants allocation.
"""
from __future__ import annotations
import copy,hashlib,json
from contextlib import contextmanager
from datetime import datetime,timezone

REQUEST="wsp-fresh32-freeze-scoped-shards-20261216-5177-v4"
KEY="hc-694c8b7f7428e1973ce77db92ea890c850deaa80"
ADAPTER="e5439468-d3d3-4cef-8308-950d80b36a42"
MANAGER_PHASE="unstarted_runtime_absent"
ROUTER_PHASE="CLEANED_UNSTARTED_RUNTIME_ABSENT"
OBS_SCHEMA="colab-owned-bound-endpoint-absence-v1"
PROOF_SCHEMA="hepta-colab-owned-bound-unstarted-absence-v1"
ROUTER_SCHEMA="hepta-compute-owned-bound-unstarted-absence-v1"
ORIGINAL_MANAGER=json.loads("{\"account_email\":\"qiqianpkugsm@gmail.com\",\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"baseline_kernel_ids\":[],\"bound_resource_contract_sha256\":\"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae\",\"client_session_id\":\"f8d53ee1-ebea-4f4e-81df-8ec956a579e2\",\"created_at\":\"2026-12-16T15:09:19.694627+00:00\",\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"intent\":{\"accelerator\":\"NONE\",\"kind\":\"cpu\",\"shape\":\"standard\"},\"jobs_ledger_initialized_before_kernel\":true,\"jobs_state_dir\":\"/home/qian-qi/.local/state/hepta-colab/jobs\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"kernel_path\":\"hepta_c5c906d087fd4cc7a860ecb79522c6ab.ipynb\",\"kernel_submit_attempts\":1,\"key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"notebook_hash\":\"1ad1aeb5-bb45-484f-918e-9ecc9ed9961e\",\"owned_kernel\":true,\"owned_runtime\":true,\"phase\":\"bound\",\"profile_hash\":\"2bba50f214633d787797f8471dfe8043d3277074b03929df06abbeb00e748871\",\"profile_path\":\"/home/qian-qi/.local/state/hepta-colab/profiles/51b8fd5d49676142f1da4f36841c197e057abe445a32c4fc4c104359a4949524.json\",\"requested_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"resource_contract\":{\"limits\":{\"max_artifact_bytes\":33554432,\"max_output_bytes\":8388608,\"max_wall_seconds\":600},\"name\":\"legacy-600s-32m-v1\",\"schema\":\"hepta-colab-resource-v1\",\"sha256\":\"64ff814dbb4f18dcb34d4e695f48bb12812110f62f8b9f683d1bd4451a1ae6ae\"},\"runtime_submit_attempts\":1,\"schema\":1,\"selection\":{\"eligibility_evidence\":\"public_runtime_specs_eligible_true\",\"source\":\"eligible_new_runtime\",\"spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"}},\"server_session_id\":\"dfcc53a1-89f0-4b6f-8132-e4fb9f4bc7fc\",\"session_name\":\"hepta-0e66d1eeb721481aa2134b6c36535cfb\",\"updated_at\":\"2026-12-16T15:09:42.950374+00:00\"}\n")
ORIGINAL_ROUTER=json.loads("{\"account\":\"qiqian\",\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"adapter_job_id\":\"e5439468-d3d3-4cef-8308-950d80b36a42\",\"created_at\":\"2026-12-16T15:06:52.191538+00:00\",\"digest\":\"d84374dbab30f434c0bb3c9257814c78c269ae46aebf4e2ba08872e3888a6172\",\"effects\":{\"allocate\":{\"at\":\"2026-12-16T15:08:55.314110+00:00\",\"status\":\"confirmed\"},\"bind\":{\"at\":\"2026-12-16T15:09:24.263142+00:00\",\"status\":\"confirmed\"},\"cancel_unstarted\":{\"at\":\"2026-12-16T15:48:51.851730+00:00\",\"status\":\"confirmed\"},\"close_unstarted\":{\"at\":\"2026-12-16T15:48:52.601663+00:00\",\"error_code\":\"FIXED_RUNTIME_NOT_FOUND\",\"status\":\"unknown\"},\"input_stage\":{\"at\":\"2026-12-16T15:09:45.314032+00:00\",\"status\":\"unknown\"},\"submit_local\":{\"at\":\"2026-12-16T15:09:43.198274+00:00\",\"status\":\"confirmed\"}},\"evaluation\":{\"automatic_account_rotation\":false,\"candidates\":[{\"account\":\"qiqian\",\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"active_runtime_count\":0,\"allocation_blockers\":[],\"authenticated\":true,\"blockers\":[],\"completed_at\":\"2026-12-16T15:06:52.177013+00:00\",\"observed_at\":\"2026-12-16T15:06:06.643074+00:00\",\"profile_binding_ready\":true,\"provider\":\"colab\",\"ready\":true,\"resource\":{\"accelerator\":\"cpu\",\"eligibility_evidence\":\"public_runtime_specs_eligible_true\",\"eligible\":true}}],\"elapsed_seconds\":45.534,\"observed_at\":\"2026-12-16T15:06:52.177274+00:00\",\"quota_is_allocation_guarantee\":false,\"schema\":\"hepta-compute-evaluation-v1\"},\"events\":[{\"at\":\"2026-12-16T15:06:52.191557+00:00\",\"event\":\"planned\"},{\"at\":\"2026-12-16T15:08:48.800900+00:00\",\"event\":\"execution_claimed\"},{\"at\":\"2026-12-16T15:08:55.314135+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"allocate\"},{\"at\":\"2026-12-16T15:09:24.247997+00:00\",\"event\":\"effect_response_received\",\"stage\":\"allocate\"},{\"at\":\"2026-12-16T15:09:24.263170+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"bind\"},{\"at\":\"2026-12-16T15:09:43.135464+00:00\",\"event\":\"effect_response_received\",\"stage\":\"bind\"},{\"at\":\"2026-12-16T15:09:43.198309+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"submit_local\"},{\"at\":\"2026-12-16T15:09:45.300145+00:00\",\"event\":\"effect_response_received\",\"stage\":\"submit_local\"},{\"at\":\"2026-12-16T15:09:45.311055+00:00\",\"event\":\"adapter_job_bound\"},{\"at\":\"2026-12-16T15:09:45.314048+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"input_stage\"},{\"at\":\"2026-12-16T15:10:19.229199+00:00\",\"event\":\"effect_response_received\",\"stage\":\"input_stage\"},{\"at\":\"2026-12-16T15:10:19.236049+00:00\",\"event\":\"colab_input_stage_checked\",\"ready\":false},{\"at\":\"2026-12-16T15:12:06.750001+00:00\",\"event\":\"original_colab_input_owner_observed\",\"ready\":false},{\"at\":\"2026-12-16T15:48:51.102492+00:00\",\"event\":\"original_colab_input_owner_observed\",\"ready\":false},{\"at\":\"2026-12-16T15:48:51.848310+00:00\",\"event\":\"original_local_submit_key_observed\"},{\"at\":\"2026-12-16T15:48:51.851738+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"cancel_unstarted\"},{\"at\":\"2026-12-16T15:48:52.595431+00:00\",\"event\":\"effect_response_received\",\"stage\":\"cancel_unstarted\"},{\"at\":\"2026-12-16T15:48:52.599206+00:00\",\"event\":\"local_unstarted_cancellation_confirmed\"},{\"at\":\"2026-12-16T15:48:52.601670+00:00\",\"event\":\"effect_intent_persisted\",\"stage\":\"close_unstarted\"},{\"at\":\"2026-12-16T15:48:58.292166+00:00\",\"error_code\":\"FIXED_RUNTIME_NOT_FOUND\",\"event\":\"effect_response_unconfirmed\",\"stage\":\"close_unstarted\"}],\"execution_configuration\":{\"network\":\"provider_default\",\"visibility\":\"authenticated_account_runtime\"},\"execution_source\":{\"manifest_sha256\":\"cdd3cdf018989e50438e7d969d1d20e88255a3f18e49a0b32761a3732cb19062\",\"original_sha256\":\"662be53b4143c166e353e6fe9730f220f8844201dbe62acff74c864d81a2b9bd\",\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/694c8b7f7428e1973ce77db92ea890c850deaa804d7bec0eefbdfd11d58b505c/execution-colab-inputs.py\",\"protocol\":\"colab-private-input-envelope-v1\",\"sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\"},\"intent\":{\"accelerator\":\"cpu\",\"artifacts\":[\"FRESH_FREEZE_ORIGINALS.zip\",\"FRESH_FREEZE_RECEIPT.json\",\"hepta-input-attestation.json\"],\"colab_job_release\":\"wsp-private-inputs-folded-20261215-5177-v2\",\"kaggle_internet\":false,\"kaggle_private\":true,\"private_input_files\":[{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part00\",\"sha256\":\"3f6ce2c7fff624bdad1cb4d330315cde21d395e07fc3e9c79626f3a0977eb7ee\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part01\",\"sha256\":\"29f7811ca1f54683a981d2d4490e2f702d368ef6c499c50cded1726ce3063cf1\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part02\",\"sha256\":\"c0c03e19d5bced77ed48d8749e66127fa8878d90408b343d92b49719e495f3a9\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part03\",\"sha256\":\"f0eacf90aec45dbc842204cb97c9b65d3cc6bf7da79280fcd91a1a01076dee9a\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part04\",\"sha256\":\"3f9967dc0d1dc9b47008ff443812be43a0d70b43a9c902680dc8c36316df7df4\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part05\",\"sha256\":\"812bf9ee20796dbb61173dd1c70ed2f8db696aa6629091e9d14ad98c81bd9e1a\"},{\"bytes\":468992,\"name\":\"FREEZE_INPUTS.part06\",\"sha256\":\"5bf775c11264da4ed0e996ed547676bb2df7051953a0d6a41e8ca73c330a06b6\"}],\"private_input_manifest_sha256\":\"cdd3cdf018989e50438e7d969d1d20e88255a3f18e49a0b32761a3732cb19062\",\"private_input_total_bytes\":3614720,\"requested_account\":\"qiqian\",\"requested_provider\":\"colab\",\"source_sha256\":\"662be53b4143c166e353e6fe9730f220f8844201dbe62acff74c864d81a2b9bd\",\"timeout\":600},\"lease_until\":0,\"private_input_manifest\":\"/home/qian-qi/.local/state/hepta-compute/jobs/694c8b7f7428e1973ce77db92ea890c850deaa804d7bec0eefbdfd11d58b505c/private-input-manifest.json\",\"provider\":\"colab\",\"provider_request_id\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"provision_key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"receipts\":{\"allocate\":{\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"kernel_submit_attempts\":0,\"key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"owned_kernel\":false,\"owned_runtime\":true,\"phase\":\"runtime_ready\",\"runtime_submit_attempts\":1,\"updated_at\":\"2026-12-16T15:09:24.113998+00:00\"},\"bind\":{\"actual_spec\":{\"accelerator\":\"NONE\",\"shape\":\"STANDARD\",\"variant\":\"DEFAULT\"},\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"kernel_submit_attempts\":1,\"key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"owned_kernel\":true,\"owned_runtime\":true,\"phase\":\"bound\",\"profile_hash\":\"2bba50f214633d787797f8471dfe8043d3277074b03929df06abbeb00e748871\",\"runtime_submit_attempts\":1,\"updated_at\":\"2026-12-16T15:09:42.950374+00:00\"},\"cancel_unstarted\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\",\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"error_code\":null,\"job_id\":\"e5439468-d3d3-4cef-8308-950d80b36a42\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"local_only_cancel\":true,\"payload_sha256\":\"7a848be45ae5d55192db75a6c84163145da8db1d4d59d2ec8b9ba69d953fff0b\",\"session_id\":\"f8d53ee1-ebea-4f4e-81df-8ec956a579e2\",\"state\":\"cancelled\",\"submit_attempts\":0,\"updated_at\":1797436132.559291},\"input_stage\":{\"atomic_conditional_PUT_claimed\":false,\"context\":{\"account_identity_sha256\":\"ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01\",\"code_sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\",\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"job_id\":\"e5439468-d3d3-4cef-8308-950d80b36a42\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"manifest_sha256\":\"cdd3cdf018989e50438e7d969d1d20e88255a3f18e49a0b32761a3732cb19062\",\"payload_sha256\":\"7a848be45ae5d55192db75a6c84163145da8db1d4d59d2ec8b9ba69d953fff0b\",\"profile_hash\":\"2bba50f214633d787797f8471dfe8043d3277074b03929df06abbeb00e748871\",\"provider_request_id\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"provision_key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"router_account_lock\":{\"device\":66306,\"inode\":30980802,\"path\":\"/home/qian-qi/.local/state/hepta-compute/locks/account-65deb115f9d05a96b1a86532407fa8094244a4ec296a63b75f50d75cc899acb5.lock\"},\"schema\":\"hepta-colab-private-input-context-v1\",\"session_id\":\"f8d53ee1-ebea-4f4e-81df-8ec956a579e2\",\"task_id\":\"wsp-fresh32-freeze-scoped-shards-20261216-5177-v4\",\"task_intent_sha256\":\"d84374dbab30f434c0bb3c9257814c78c269ae46aebf4e2ba08872e3888a6172\"},\"effects\":{\"FREEZE_INPUTS.part00\":{\"error_code\":\"INPUT_READBACK_UNCLASSIFIED\",\"error_type\":\"FileNotFoundError\",\"status\":\"unknown\",\"write_attempts\":1},\"OWNER.json\":{\"observation\":{\"bytes\":1953,\"sha256\":\"70e8b4783e7b29cef4f08aac3fa5adcd451bd521501296be316f8d9a9aa1d375\"},\"status\":\"confirmed\",\"write_attempts\":1},\"__directory__\":{\"observation\":{\"type\":\"directory\"},\"status\":\"confirmed\",\"write_attempts\":1}},\"files\":[{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part00\",\"sha256\":\"3f6ce2c7fff624bdad1cb4d330315cde21d395e07fc3e9c79626f3a0977eb7ee\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part01\",\"sha256\":\"29f7811ca1f54683a981d2d4490e2f702d368ef6c499c50cded1726ce3063cf1\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part02\",\"sha256\":\"c0c03e19d5bced77ed48d8749e66127fa8878d90408b343d92b49719e495f3a9\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part03\",\"sha256\":\"f0eacf90aec45dbc842204cb97c9b65d3cc6bf7da79280fcd91a1a01076dee9a\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part04\",\"sha256\":\"3f9967dc0d1dc9b47008ff443812be43a0d70b43a9c902680dc8c36316df7df4\"},{\"bytes\":524288,\"name\":\"FREEZE_INPUTS.part05\",\"sha256\":\"812bf9ee20796dbb61173dd1c70ed2f8db696aa6629091e9d14ad98c81bd9e1a\"},{\"bytes\":468992,\"name\":\"FREEZE_INPUTS.part06\",\"sha256\":\"5bf775c11264da4ed0e996ed547676bb2df7051953a0d6a41e8ca73c330a06b6\"}],\"manifest_sha256\":\"cdd3cdf018989e50438e7d969d1d20e88255a3f18e49a0b32761a3732cb19062\",\"namespace_precondition\":\"exclusive task runtime; no external writer\",\"no_kernel_execution\":true,\"no_remote_delete\":true,\"remote_effect_unknown\":true,\"remote_root\":\"/content/hepta_inputs_5cf3d38c1f5e059dad65d9a5655a4a1384dc8831\",\"schema\":\"hepta-colab-private-input-receipt-v1\",\"status\":\"RECONCILIATION_REQUIRED\",\"total_bytes\":3614720},\"submit_local\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\",\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"error_code\":null,\"job_id\":\"e5439468-d3d3-4cef-8308-950d80b36a42\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"local_only_cancel\":false,\"payload_sha256\":\"7a848be45ae5d55192db75a6c84163145da8db1d4d59d2ec8b9ba69d953fff0b\",\"session_id\":\"f8d53ee1-ebea-4f4e-81df-8ec956a579e2\",\"state\":\"queued\",\"submit_attempts\":0,\"updated_at\":1797433785.2165818}},\"request_id\":\"wsp-fresh32-freeze-scoped-shards-20261216-5177-v4\",\"router_version\":\"0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+colab-private-bytes-research-v1\",\"schema\":\"hepta-compute-job-v1\",\"source\":\"/home/qian-qi/.local/state/hepta-compute/jobs/694c8b7f7428e1973ce77db92ea890c850deaa804d7bec0eefbdfd11d58b505c/source.py\",\"state\":\"RECONCILIATION_REQUIRED\",\"submit_lookup\":{\"absence_verified\":false,\"found\":true,\"idempotency_key\":\"hc-694c8b7f7428e1973ce77db92ea890c850deaa80\",\"job\":{\"cloud_execution_stopped\":false,\"code_sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\",\"endpoint\":\"m-s-use1b1-1l57du9fertba\",\"error_code\":null,\"job_id\":\"e5439468-d3d3-4cef-8308-950d80b36a42\",\"kernel_id\":\"f957e9ff-fe0c-4c61-9107-95ba2885f826\",\"local_only_cancel\":false,\"payload_sha256\":\"7a848be45ae5d55192db75a6c84163145da8db1d4d59d2ec8b9ba69d953fff0b\",\"session_id\":\"f8d53ee1-ebea-4f4e-81df-8ec956a579e2\",\"state\":\"queued\",\"submit_attempts\":0,\"updated_at\":1797433785.2165818},\"ledger_present\":true,\"profile_hash\":\"2bba50f214633d787797f8471dfe8043d3277074b03929df06abbeb00e748871\",\"request\":{\"artifacts\":[\"FRESH_FREEZE_ORIGINALS.zip\",\"FRESH_FREEZE_RECEIPT.json\",\"hepta-input-attestation.json\"],\"code_sha256\":\"a830f594986655ce5456cf6cb2a7c12caec02a200a71f07d4e1a593a5e622dee\",\"runner_matches_current\":true,\"runner_sha256\":\"ede149403090f253db3217f34c0c694ebeb36f2e1f204b90a313adffdccd1ac3\",\"wall_seconds\":600}},\"updated_at\":\"2026-12-16T15:48:58.292149+00:00\"}")
ORIGINAL_MANAGER_RAW={"bytes":1789,"sha256":"fbe886effe6b7e28f45fbbeedaf3c9f397a0a45c32a232f2c6ad1ca28f077138"}
ORIGINAL_ROUTER_RAW={"bytes":11951,"sha256":"d9fa29c3f0ce149c14631ae048bcbdfb7babfa9a2dc0cb26d083fb9271604e39"}
assert KEY == "hc-" + hashlib.sha256(REQUEST.encode()).hexdigest()[:40] and len(KEY) == 43
assert ORIGINAL_MANAGER["key"] == ORIGINAL_ROUTER["provision_key"] == ORIGINAL_ROUTER["provider_request_id"] == KEY
assert ORIGINAL_ROUTER["adapter_job_id"] == ADAPTER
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
