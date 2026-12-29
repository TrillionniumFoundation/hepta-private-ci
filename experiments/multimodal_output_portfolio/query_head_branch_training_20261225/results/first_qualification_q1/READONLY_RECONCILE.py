import json,hashlib,zipfile,os,sys,time
from pathlib import Path
entered=time.monotonic()
request=json.load(sys.stdin);root=Path(request["root"]);run=root/"first_qualification_q1"
out=root/"first_qualification_q1_readback";out.mkdir(exist_ok=False)
def rec(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def write(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb",buffering=0) as f:
  v=memoryview(raw)
  while v:
   n=f.write(v)
   if not n:raise OSError("short write")
   v=v[n:]
  os.fsync(f.fileno())
 if path.read_bytes()!=raw:raise OSError("readback differs")
def emit(path,value):
 raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
 write(path,raw);return rec(raw)
emit(out/"CONTROL_ORIGINALS.json",request["controls"])
archive=root/"first_qualification_q1.original.zip";archive_raw=archive.read_bytes()
assert rec(archive_raw)==request["archive"]
outer_raw=(run/"FILE_MANIFEST.json").read_bytes();outer=json.loads(outer_raw)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 assert len(z.namelist())==len(set(z.namelist()))==len(outer["files"])+1
 assert set(z.namelist())==set(outer["files"])|{"FILE_MANIFEST.json"}
 assert z.read("FILE_MANIFEST.json")==outer_raw
 for name,wanted in outer["files"].items():
  disk=(run/name).read_bytes();saved=z.read(name)
  assert rec(disk)==wanted and saved==disk,name
science=run/"science";smraw=(science/"FILE_MANIFEST.json").read_bytes();sm=json.loads(smraw)
for name,wanted in sm["files"].items():assert rec((science/name).read_bytes())==wanted,name
result_raw=(science/"data/RESULT.json").read_bytes();result=json.loads(result_raw)
admission_raw=(science/"ADMISSION.json").read_bytes();admission=json.loads(admission_raw)
process_raw=(science/"PROCESS.json").read_bytes();process=json.loads(process_raw)
receipt_raw=(root/"first_qualification_q1.RECEIPT.json").read_bytes();receipt=json.loads(receipt_raw)
assert result["passed"] and result["role"]=="qualify" and result["source_commit"]==request["commit"]
assert result["source_manifest"]==request["science_manifest"]
assert admission["requested_limits"]==admission["actual_limits"]
assert process["status"]=="PASSED" and receipt["passed"]
assert receipt["archive"]["archive_record"]==request["archive"] and not receipt["finalization_errors"]
records=result["legacy_word_comparison"]["records"]
assert sum(x["coordinates"] for x in records)==41052
assert all(x["coordinates"]==x["same_words"] and x["max_scaled_error"]==0 for x in records)
assert len(result["mathematics"]["comparisons"])==32 and len(result["mathematics"]["mixture_comparisons"])==16
assert len(result["mathematics"]["omissions"])==5
assert all(len(x["witnesses"])==8 and any(y["witness"] for y in x["witnesses"]) for x in result["mathematics"]["omissions"])
assert len(result["refusals"])==18 and all(not x["entered"] and not x["completed"] for x in result["refusals"])
assert len(result["pure_selection_checks"])==6
journal=[]
for path in sorted(science.rglob("*.jsonl")):
 for i,line in enumerate(path.read_bytes().splitlines()):
  row=json.loads(line)
  if "zero_gate_before_assert" in json.dumps(row):journal.append({"relative_path":str(path.relative_to(science)),"line":i+1,"record":row})
summary={"schema":"hepta.head-only.first-qualification.readonly-original-reconciliation.v1","passed":True,
 "source_commit":request["commit"],"science_source_manifest":request["science_manifest"],"executor_manifest":request["executor_manifest"],
 "original_archive":request["archive"],"outer_manifest":rec(outer_raw),"science_manifest":rec(smraw),
 "outer_payloads_checked":len(outer["files"]),"archive_members_checked":len(outer["files"])+1,"science_payloads_checked":len(sm["files"]),
 "result":rec(result_raw),"admission":rec(admission_raw),"process":rec(process_raw),"actual_limits_match_requested":True,
 "legacy_output_coordinates":41052,"legacy_same_words":41052,"original_parameter_words_recovered":False,
 "derived_anchor":result["anchor"],"fd_comparisons":32,"max_fd_error":max(x["error"] for x in result["mathematics"]["comparisons"]),
 "reused_mixture_comparisons":16,"max_mixture_fd_error":max(x["error"] for x in result["mathematics"]["mixture_comparisons"]),
 "omission_cases":5,"omission_witness_pairings":40,"refusals":18,"pure_selection_cases":6,"zero_gate_saved_records":journal,
 "actual_abstract_enumeration_work":result["actual_abstract_enumeration_work"],"counts":result["counts"],
 "scientific_wall_seconds":result["scientific_wall_seconds"],"entry_to_result_seconds":result["entry_to_result_seconds"],
 "outer_wall_through_archive":receipt["total_wall_seconds"],"hard_reference_ce":result["hard_reference_ce"],
 "derived_bare_ce":result["derived_bare_ce"],"derived_bare_initially_feasible":result["derived_bare_initially_feasible"],
 "training_updates":0,"new_model_or_gradient_or_fd_runs_in_this_readback":0,
 "scope":"Preserved member bytes/CRC/identities and saved scalar/count reports only. No model, decoder, differentiation, exp/log, or old qualification rerun.",
 "reviewer_role":"author readback; parent independent review is separate",
 "readback_wall_seconds_before_summary":time.monotonic()-entered}
emit(out/"READONLY_ORIGINAL_RECONCILIATION.json",summary)
public=out/"public";public.mkdir()
selected={"RESULT.json":result_raw,"ADMISSION.json":admission_raw,"PROCESS.json":process_raw,
 "EXECUTION.json":(run/"EXECUTION.json").read_bytes(),"RECEIPT.json":receipt_raw,
 "SCIENCE_FILE_MANIFEST.json":smraw,"OUTER_FILE_MANIFEST.json":outer_raw,
 "READONLY_ORIGINAL_RECONCILIATION.json":(out/"READONLY_ORIGINAL_RECONCILIATION.json").read_bytes(),
 "CHILD_STDOUT.raw":(run/"stdout.raw").read_bytes(),"CHILD_STDERR.raw":(run/"stderr.raw").read_bytes()}
for name,raw in selected.items():write(public/name,raw)
emit(out/"PUBLIC_ORIGINALS_MANIFEST.json",{"files":{n:rec(v) for n,v in selected.items()},"original_archive":request["archive"]})
print(json.dumps({"passed":True,"out":str(out),"summary":rec((out/"READONLY_ORIGINAL_RECONCILIATION.json").read_bytes()),"science_manifest":rec(smraw),
 "outer_files":len(outer["files"]),"science_files":len(sm["files"]),"public_files":{n:rec(v) for n,v in selected.items()},"zero_gate_records":len(journal)},sort_keys=True))
