"""Byte-only public IPM closeout. Does not import or execute scientific targets."""
from pathlib import Path
import json,hashlib,os,zipfile
C=Path("/home/agent/wsp601614-q147-multirow-ipm-closeout-20261221-v1")
P=Path("/home/agent/wsp601614-q147-multirow-ipm-preparation-20261221-v1")
A=Path("/home/agent/wsp601614-q147-multirow-ipm-farkas-execution-20261221-v1")
S=A/"work/scientific"
PR=Path("/home/agent/wsp601614-q147-multirow-ipm-preparation-retention-20261221-v1")
PREFIX="qualification/wsp_research_continuation_20261220_v70_6016/q147_multirow_ipm_exact_obstruction_actual/"
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():
  if p.read_bytes()!=b:raise ValueError("different existing public "+str(p))
 else:
  with p.open("xb") as f:
   if f.write(b)!=len(b):raise OSError("short metadata write")
   f.flush();os.fsync(f.fileno())
files=[]
def add(original,relative):
 original=Path(original);b=original.read_bytes();b.decode("utf8")
 local=C/"public"/relative;put(local,b)
 files.append({"relative_path":relative,"local_path":str(local),"original_path":str(original),
               "repo_path":PREFIX+relative,**pin(b)})
for n in ["REPORT_Q147_IPM_EXACT_OBSTRUCTION_ZH.md","COMPLETE_BYTE_REVIEW.json",
 "SAVED_PROOF_COUNTS_AND_COST_REVIEW.json","SUPPORT_99_SEMANTIC_COMPOSITION.json",
 "SUPPORT_ACTION_COVERAGE.json","DUAL_WEIGHT_REPAIR_THEOREM_STATIC_REVIEW_ZH.md",
 "ACTUAL_LIBRARY_CREATE_ORIGINAL.json","ACTUAL_LIBRARY_VERIFIED.json",
 "verify_original_bytes_once.py","review_saved_proof_metadata.py","review_saved_action_coverage.py",
 "ACTION_COVERAGE_REPORT_ADDITION.diff","add_action_coverage_to_report_bytes_only.py",
 "build_public_closeout_bytes_only.py"]:
 add(C/n,"afteronly/"+n)
add(C/"history/REPORT_BEFORE_ACTION_COVERAGE_ZH.md","afteronly/history/REPORT_BEFORE_ACTION_COVERAGE_ZH.md")
add(C/"reviewed_theory/Dual_Obstruction_Guided_Weight_Space_Repair_ZH.md","reviewed_theory/Dual_Obstruction_Guided_Weight_Space_Repair_ZH.md")
for n in ["METHOD_SOURCE_ONLY_ZH.md","FARKAS_CORE_METHOD_ORIGINAL_ZH.md",
 "INTEGRATION_AND_RESOURCE_CONTRACT_ZH.md","PROPOSAL_SOURCE_ONLY.json",
 "INPUTS_FROZEN.json","PROTOCOL_FROZEN.json","LOCAL_ENVELOPE_FROZEN.json",
 "READY_FOR_ROOT_REVIEW.json","UNIQUE_REQUEST.json","SOURCE_ONLY_FINAL_OBSERVATION.json",
 "SOURCE_SCHEMA_AND_RUNTIME_BYTE_REVIEW.json","RUNTIME_PROFILE_FROZEN.json",
 "SOURCE_ADAPTATION_RECEIPT.json","RUNTIME_TASK_PATHS_ONLY.diff","PARENT_IDENTITY_ONLY.diff",
 "DUAL_DS_TO_IPM_SOURCE.diff","WORKER_DS_TO_IPM_SOURCE.diff",
 "FREEZER_DS_TO_IPM_METADATA.diff","INTEGRATION_METHOD_ONLY.diff",
 "OFFICIAL_SOURCE_BYTE_PINS.json","SCIPY_OFFICIAL_INTERFACE_AUDIT.json",
 "run_once.py","run_multirow.py","freeze_metadata_only.py"]:
 add(P/n,"preparation/"+n)
protocol=json.loads((P/"PROTOCOL_FROZEN.json").read_bytes())
for name,p in protocol["sources"].items():
 b=Path(p["path"]).read_bytes()
 assert pin(b)=={k:p[k] for k in ("bytes","sha256")},"changed source "+name
 add(p["path"],"preparation/source/"+name+".py")
for n in ["PREPARATION_COMPLETE_BYTE_REVIEW.json","PREPARATION_ARCHIVE_MANIFEST.json",
 "METADATA_FREEZE_TOOL_ORIGINAL.json","LIBRARY_CREATE_ORIGINAL.json","LIBRARY_RETENTION_VERIFIED.json"]:
 add(PR/n,"preparation/retention/"+n)
for n in ["RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json","COST_AND_COUNTS.json",
 "DUAL_ACTUAL_PROBLEM.json","DUAL_SOLVER_RETURN_ORIGINAL.json","SOLVER_ITERATION_ACCOUNTING.json",
 "SOLE_DUAL_SUPPORT_SELECTION.json","PRIMARY_EXACT_REFINEMENT_RESULT.json",
 "INDEPENDENT_FARKAS_RESULT.json","SAME_DUAL_NUMERICAL_WORDS.json","MATCHED_DS_BASELINE.json",
 "BOUND_DUAL_INPUTS.json","ORIGINAL_CASE_AXIS.json","PHASE_EVENTS.jsonl",
 "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","PROC_MAPS_CALLER_BINDING.json"]:
 add(S/n,"actual/"+n)
add(A/"PROCESS_RECEIPT.json","actual/PROCESS_RECEIPT.json")
add(A/"OUTPUT_MANIFEST.json","actual/OUTPUT_MANIFEST.json")
for p in sorted((A/"control").glob("*.json")):add(p,"actual/control/"+p.name)
for n in ["CHILD_STDOUT.log","CHILD_STDERR.log"]:add(A/"work"/n,"actual/"+n)
for n in ["ROOT_ADMISSION.json","ROOT_TOOL_ORIGINALS.json"]:add(C/n,"root_review/"+n)
assert len({x["repo_path"] for x in files})==len(files)
white={"schema":"Q147-multirow-IPM-exact-obstruction-public-whitelist-v1",
 "files":files,"files_count":len(files),"bytes":sum(x["bytes"] for x in files),
 "all_files_are_UTF8":True,"branch_update_performed":False,"root_coordinates_branch":True,
 "private_matrices_models_raw_coefficients_raw_lambda_and_pivot_traces_excluded":True,
 "complete_originals_retained_in_Library":True,"scientific_reexecution":0,
 "afteronly_metadata_counting_does_not_recompute_rank_or_lambda_or_gap":True,
 "source_only_observations_are_historical_pre_dispatch_snapshots":True,
 "scientific_status":"EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION",
 "support_rows":99,"box_support_rows":0,"independent_continuation_heads_absent":[3],
 "root_theory_copy_is_the_exact_6896_byte_reviewed_version_not_a_claim_of_latest_version":True}
wb=enc(white);put(C/"PUBLIC_WHITELIST.json",wb)
archive=C/"Hepta_Q147_IPM_Exact_Obstruction_Complete_Closeout_20261221.zip"
with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for x in files:z.writestr(x["relative_path"],Path(x["local_path"]).read_bytes())
 z.writestr("PUBLIC_WHITELIST.json",wb)
with archive.open("rb") as f:os.fsync(f.fileno())
with zipfile.ZipFile(archive) as z:
 assert len(z.namelist())==len(set(z.namelist()))==len(files)+1
 for x in files:
  actual=z.read(x["relative_path"])
  assert pin(actual)=={k:x[k] for k in ("bytes","sha256")}
 assert z.read("PUBLIC_WHITELIST.json")==wb
review={"archive":{"path":str(archive),**pin(archive.read_bytes())},
 "archive_members":len(files)+1,"public_files":len(files),"public_bytes":white["bytes"],
 "whitelist":{"path":str(C/"PUBLIC_WHITELIST.json"),**pin(wb)},
 "full_public_UTF8_and_SHA_and_zip_CRC_reads_passed":True,
 "private_scientific_arrays_and_inputs_excluded":True,"branch_updated":False,"scientific_reexecution":0}
put(C/"PUBLIC_CLOSEOUT_BYTE_REVIEW.json",enc(review))
print(json.dumps(review,sort_keys=True))

