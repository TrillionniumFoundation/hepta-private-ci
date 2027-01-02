"""Read saved identities/counts only. Does not import or call any candidate."""
import hashlib,json,os,sys
from pathlib import Path
from collections import Counter
root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
freeze=json.loads((root/"SOURCE_FREEZE_R0.json").read_text())
actual={}
for r in freeze["files"]:
 b=(root/r["path"]).read_bytes();p=pin(b);assert p=={k:r[k] for k in p};actual[r["path"]]=p
raw=(root/"attempt_r0/RESULT.json").read_bytes();assert len(raw)==10573388
assert hashlib.sha256(raw).hexdigest()=="717246248d07afb41fb579a28877f4be8fdb5a68bda0500c2ba9e9f6228c732e"
result=json.loads(raw);closed=json.loads((root/"attempt_r0/CLOSED.json").read_text())
tool=json.loads((root/"ORIGINAL_TOOL_EXECUTION.private.json").read_text())
assert tool["terminal"]["exit_code"]==0 and json.loads(tool["terminal"]["output"])==closed
assert closed["result"]=={k:v for k,v in pin(raw).items() if k!="git_blob"}
assert result["sources_before"]==result["sources_after"]==actual and result["status"]==closed["status"]=="passed"
assert not (root/"attempt_r0/FAILURE.json").exists()
records=result["records"];w=result["minimality_witnesses"];reject=result["rejection_records"]
assert [x["index"] for x in records]==list(range(2640))
assert len(records)==2640 and sum(len(x["corrections"]) for x in records)==7920
assert len(w)==147 and sum(len(x["witnesses"]) for x in w)==366 and len(reject)==22
by_n=dict(Counter(x["n"] for x in records));info=dict(Counter(x["n"] for x in w))
pert={n:sum(len(x["witnesses"]) for x in w if x["n"]==n) for n in info}
assert by_n=={1:240,2:480,4:1920} and info=={1:9,2:24,4:114} and pert=={1:9,2:39,4:318}
summary={"schema":"hepta.posterior-curvature.independent-read-only-identity.r0","source_files":actual,
 "original_result":pin(raw),"original_terminal_exit":0,"original_terminal_matches_closed":True,
 "sources_before_after_actual_equal":True,"failure_file_present":False,
 "matrix_records_by_n":by_n,"matrix_records":len(records),"correction_records":7920,
 "informative_states_by_n":info,"informative_states":147,"kernel_perturbations_by_n":pert,"kernel_perturbations":366,
 "rejection_records":len(reject),"matrix_cases_with_extra_channels":result["cases_with_extra_channels"],
 "untested_accepted_API_dimension":3,"native_calls_from_original":result["native_calls"],
 "new_trajectories_from_original":result["new_trajectories"],"owner_operations_from_original":result["owner_operations"],
 "original_cost_including_result_write":{k:v for k,v in closed.items() if k.startswith(("wall_","cpu_","maxrss_"))},
 "independent_review_calls":{"candidate_imports":0,"candidate_function_calls":0,"matrix_oracle_calls":0,"HIA_native":0,"new_scientific_execution":0},
 "scope":"Full source and saved RESULT byte identities, original terminal linkage, list lengths/indexes and finite grouping only. No numerical re-evaluation or new qualification."}
b=(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
with (out/"READ_ONLY_SOURCE_AND_RESULT_IDENTITY_R0.json").open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
print(json.dumps({"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"status":"read-only metadata matched","numerical_reexecutions":0},separators=(",",":")))

