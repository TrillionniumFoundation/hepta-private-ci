"""Byte-only public closeout assembly. No scientific import or execution."""
from pathlib import Path
import json,hashlib,os,zipfile
C=Path("/home/agent/wsp601614-q147-multirow-closeout-20261221-v1")
P=Path("/workspace/scratch/601614ff46a5/neuron_q147_multiline_obstruction_proposal_v1")
A=Path("/home/agent/wsp601614-q147-multirow-farkas-execution-20261221-v1")
S=A/"work/scientific"
PR=Path("/home/agent/wsp601614-q147-multirow-preparation-retention-20261221-v1")
ROOT=Path("/workspace/scratch/601614ff46a5/wsp_root_v63")
PREFIX="qualification/wsp_research_continuation_20261220_v69_6016/q147_multirow_dual_ds_unresolved_actual/"
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists():
  if p.read_bytes()!=b:raise ValueError("different existing public "+str(p))
 else:
  with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
files=[]
def add(original,relative):
 original=Path(original);b=original.read_bytes();b.decode("utf8")
 local=C/"public"/relative;put(local,b)
 files.append({"relative_path":relative,"local_path":str(local),"original_path":str(original),
               "repo_path":PREFIX+relative,**pin(b)})
for n in ["REPORT_Q147_MULTIROW_DS_UNRESOLVED_ZH.md","COMPLETE_BYTE_REVIEW.json",
 "SAVED_RETURN_COUNTS_AND_COST_REVIEW.json","ACTUAL_BEFORE_LIBRARY_BYTE_OBSERVATION.json",
 "ACTUAL_LIBRARY_ORIGINAL.json","ACTUAL_LIBRARY_VERIFIED.json",
 "verify_original_bytes_once.py","review_saved_return_and_costs.py","build_public_closeout_bytes_only.py"]:
 add(C/n,"afteronly/"+n)
for n in ["METHOD_SOURCE_ONLY_ZH.md","INTEGRATION_AND_RESOURCE_CONTRACT_ZH.md",
 "PROPOSAL_SOURCE_ONLY.json","INPUTS_FROZEN.json","PROTOCOL_FROZEN.json",
 "LOCAL_ENVELOPE_FROZEN.json","READY_FOR_ROOT_REVIEW.json","UNIQUE_REQUEST.json",
 "SOURCE_ONLY_FINAL_OBSERVATION.json","SOURCE_SCHEMA_AND_RUNTIME_BYTE_REVIEW.json",
 "RUNTIME_PROFILE_FROZEN.json","RUNTIME_TASK_PATHS_ONLY.diff","PARENT_FROM_JOINT.diff",
 "PAGES_FILECAP_ONLY.diff","SOURCE_ADAPTATION_RECEIPT.json","run_once.py","run_multirow.py",
 "freeze_metadata_only.py"]:
 add(P/n,"preparation/"+n)
protocol=json.loads((P/"PROTOCOL_FROZEN.json").read_bytes())
for name,p in protocol["sources"].items():add(p["path"],"preparation/source/"+name+".py")
for n in ["PREPARATION_COMPLETE_BYTE_REVIEW.json","METADATA_FREEZE_TOOL_ORIGINAL.json",
 "LIBRARY_CREATE_ORIGINAL.json","LIBRARY_RETENTION_VERIFIED.json"]:
 add(PR/n,"preparation/retention/"+n)
for n in ["RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json","COST_AND_COUNTS.json",
 "DUAL_ACTUAL_PROBLEM.json","DUAL_SOLVER_RETURN_ORIGINAL.json","SOLE_DUAL_SUPPORT_SELECTION.json",
 "BOUND_DUAL_INPUTS.json","PHASE_EVENTS.jsonl","RUNTIME_BEFORE.json","RUNTIME_AFTER.json",
 "PROC_MAPS_CALLER_BINDING.json"]:
 add(S/n,"actual/"+n)
add(A/"PROCESS_RECEIPT.json","actual/PROCESS_RECEIPT.json")
for p in sorted((A/"control").glob("*.json")):add(p,"actual/control/"+p.name)
for n in ["CHILD_STDOUT.log","CHILD_STDERR.log"]:add(A/"work"/n,"actual/"+n)
for n in ["V69_Q147_Multirow_Root_Admission.json","V69_Q147_Multirow_Root_Tool_Originals.json"]:
 add(ROOT/n,"root_review/"+n)
if len({x["repo_path"] for x in files})!=len(files):raise ValueError("duplicate repository path")
white={"schema":"Q147-multirow-DS-unresolved-public-whitelist-v1",
 "files":files,"files_count":len(files),"bytes":sum(x["bytes"] for x in files),
 "all_files_are_UTF8":True,"branch_update_performed":False,"root_coordinates_branch":True,
 "private_matrices_models_raw_rows_and_full_CASE_axis_excluded":True,
 "private_complete_originals_already_in_Library":True,"scientific_reexecution":0,
 "source_only_observations_are_historical_pre_dispatch_snapshots":True}
wb=enc(white);put(C/"PUBLIC_WHITELIST.json",wb)
archive=C/"Hepta_Q147_Multirow_DS_Unresolved_Closeout_20261221.zip"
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
 "full_public_UTF8_and_SHA_and_zip_CRC_reads_passed":True,
 "private_scientific_arrays_and_inputs_excluded":True,"branch_updated":False,"scientific_reexecution":0}
put(C/"PUBLIC_CLOSEOUT_BYTE_REVIEW.json",enc(review))
print(json.dumps(review,sort_keys=True))

