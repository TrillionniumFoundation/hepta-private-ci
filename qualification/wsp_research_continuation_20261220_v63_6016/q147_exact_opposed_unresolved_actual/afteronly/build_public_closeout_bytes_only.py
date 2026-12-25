"""Byte-only public closeout packaging. Private matrix/model pages are excluded."""
from pathlib import Path
import hashlib,json,zipfile
C=Path("/tmp/wsp601614-q147-exact-opposed-closeout-20261221-v1")
D=Path("/workspace/scratch/601614ff46a5/neuron_q147_exact_obstruction_source_v1")
R=Path("/tmp/wsp601614-q147-joint-exact-opposed-rows-execution-20261221-v1")
G=Path("/workspace/scratch/601614ff46a5/wsp_root_v63")
prefix="qualification/wsp_research_continuation_20261220_v63_6016/q147_exact_opposed_unresolved_actual/"
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
selected={}
for name in ("REPORT_Q147_EXACT_OPPOSED_UNRESOLVED_ZH.md","COMPLETE_BYTE_REVIEW.json",
 "SAVED_PAGES_COUNTS_AND_COST_REVIEW.json","ACTUAL_LIBRARY_ORIGINAL.json","ACTUAL_LIBRARY_VERIFIED.json",
 "verify_original_bytes_once.py","review_saved_pages_and_costs.py","build_public_closeout_bytes_only.py"):
 selected["afteronly/"+name]=C/name
for name in ("METHOD_SOURCE_ONLY_ZH.md","INPUTS_FROZEN.json","PROTOCOL_FROZEN.json",
 "LOCAL_ENVELOPE_FROZEN.json","READY_FOR_ROOT_REVIEW.json","UNIQUE_REQUEST.json",
 "RUNTIME_PROFILE_FROZEN.json","RUNTIME_PROFILE_DELTA.json","PARENT_LIMITS_FROZEN.json",
 "OUTPUT_CAPACITY_PLAN.json","PARENT_FROM_JOINT_RESOURCE_SCOPE.diff","PAGES_BUDGET_ONLY.diff",
 "OPPOSED_SUPPORT_ORDER_WORDING_ONLY.diff","METHOD_FINAL_ASSEMBLY.diff",
 "ROOT_REVIEWED_OPPOSED_ROWS.py.txt","ROOT_REVIEWED_METHOD_ZH.md",
 "run_obstruction.py","run_once.py","freeze_metadata_only.py",
 "COMPLETE_SOURCE_INPUT_BYTE_REVIEW.json","PREPARATION_LIBRARY_ORIGINAL.json",
 "PREPARATION_LIBRARY_VERIFIED.json"):
 selected["preparation/"+name]=D/name
for p in sorted((D/"source").glob("*.py")):selected["preparation/source/"+p.name]=p
selected["preparation/source/lp_runtime.py"]=Path("/workspace/scratch/601614ff46a5/neuron_q147_lp_preparation_v2/source/lp_runtime.py")
for name in ("RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json","COST_AND_COUNTS.json",
 "BOUND_SAVED_ROWS_RESULT.json","PRIMARY_SCAN_RESULT.json","INDEPENDENT_SUPPORTS_RESULT.json",
 "DIRECTION_GROUPS_INDEX.json","CONSTANT_ROWS_INDEX.json","PROC_MAPS_CALLER_BINDING.json",
 "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","PHASE_EVENTS.jsonl"):
 selected["actual/"+name]=R/"work/scientific"/name
selected["actual/PROCESS_RECEIPT.json"]=R/"PROCESS_RECEIPT.json"
for name in ("CHILD_WAIT4.json","CHILD_STARTED.json","LAUNCH_INTENT.json","CLAIM_ORIGINAL.json"):
 selected["actual/control/"+name]=R/"control"/name
for name in ("Q147_Exact_Opposed_Root_Admission.json","Q147_Exact_Opposed_Root_Tool_Receipt.json"):
 selected["root_review/"+name]=G/name
selected["actual/CHILD_STDOUT.log"]=R/"work/CHILD_STDOUT.log"
selected["actual/CHILD_STDERR.log"]=R/"work/CHILD_STDERR.log"
records=[]
for relative,p in selected.items():
 b=p.read_bytes();b.decode("utf8");dst=C/"public"/relative;dst.parent.mkdir(parents=True,exist_ok=True)
 with dst.open("xb") as f:f.write(b)
 assert dst.read_bytes()==b
 records.append({"relative_path":relative,"repo_path":prefix+relative,"original_path":str(p),
                 "local_path":str(dst),**pin(b)})
whitelist={"schema":"Q147-exact-opposed-unresolved-public-whitelist-v1","files":records,
 "files_count":len(records),"bytes":sum(x["bytes"] for x in records),"all_files_are_UTF8":True,
 "private_matrices_models_and_raw_row_pages_excluded":True,"branch_update_performed":False,
 "scientific_reexecution":0,
 "terminal_tool_receipt_scope":"dispatch original; terminal only fields retained from visible root response"}
raw=(json.dumps(whitelist,sort_keys=True,indent=2)+"\n").encode()
with (C/"PUBLIC_WHITELIST.json").open("xb") as f:f.write(raw)
archive=C/"Hepta_Q147_Exact_Opposed_Unresolved_Closeout_20261221.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for x in records:z.writestr(x["relative_path"],Path(x["local_path"]).read_bytes())
 z.writestr("PUBLIC_WHITELIST.json",raw)
with zipfile.ZipFile(archive) as z:
 assert len(z.namelist())==len(records)+1 and len(set(z.namelist()))==len(records)+1
 for x in records:assert pin(z.read(x["relative_path"]))=={k:x[k] for k in ("bytes","sha256")}
 assert z.read("PUBLIC_WHITELIST.json")==raw
review={"archive":{"path":str(archive),**pin(archive.read_bytes())},"members":len(records)+1,
 "public_files":len(records),"public_bytes":whitelist["bytes"],"all_members_full_byte_verified":True,
 "branch_update_performed":False,"new_scientific_calls":0}
with (C/"PUBLIC_CLOSEOUT_BYTE_REVIEW.json").open("x") as f:json.dump(review,f,sort_keys=True,indent=2);f.write("\n")
print(json.dumps({"review":review,"report":pin((C/"REPORT_Q147_EXACT_OPPOSED_UNRESOLVED_ZH.md").read_bytes()),
                  "whitelist":pin(raw)},sort_keys=True))

