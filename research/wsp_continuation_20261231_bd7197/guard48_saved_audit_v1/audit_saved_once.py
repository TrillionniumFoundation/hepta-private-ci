"""Saved-only Guard48 R2 evidence join. Never loads SDK, ELF, VM or oracle code."""
from pathlib import Path
from collections import Counter
import hashlib,io,json,os,sqlite3,time,zipfile
R=Path("/workspace/scratch/bd719729a748/guard48_r2_saved_custody_v2/originals")
OUT=Path(__file__).resolve().parent/"actual_once"
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def need(v,msg):
 if not v:raise ValueError(msg)
def value(o):
 v={"status":"returned","values":o["values"]} if o["status"]=="returned" else {"status":o["status"]}
 if "buffers" in o:v["buffers"]=o["buffers"]
 return v
def seq_json(raw):
 s=raw.decode();dec=json.JSONDecoder();pos=0;out=[]
 while pos<len(s):
  while pos<len(s) and s[pos].isspace():pos+=1
  if pos==len(s):break
  v,pos=dec.raw_decode(s,pos);out.append(v)
 return out
def main():
 started=time.monotonic();OUT.mkdir(parents=True,exist_ok=False)
 rawm=(R/"external/EVIDENCE_MANIFEST.private.json").read_bytes()
 need(sha(rawm)=="b0c2b490300085fe4474018468ec60e5267c1a95773f59370780f76a416ba0d2","MANIFEST")
 manifest=json.loads(rawm);need(len(manifest["files"])==87,"FILES")
 snapshots={}
 for d in manifest["files"]:
  b=(R/d["relative_path"]).read_bytes()
  need(len(b)==d["bytes"] and sha(b)==d["sha256"],"MEMBER_SHA:"+d["relative_path"])
  snapshots[d["relative_path"]]=d["sha256"]
 need(sum(d["bytes"] for d in manifest["files"])==5494720,"BYTES")
 result=read("phase/RESULT.private.json");exp=read("phase/EXPECTED_CASES.json")
 measured=read("phase/MEASUREMENTS.private.json");prepared=read("phase/PREPARED_FROM_BASELINE_VM.private.json")
 saved=read("phase/SAVED_OUTPUT_COMPARISONS.json")
 worker=read("phase/WORKER_TERMINAL.private.json");outer=read("external/EXTERNAL_TERMINAL.private.json")
 entries=[read("phase/RUNNER_%02d_ENTRY.private.json"%i) for i in range(1,5)]
 vm={role:read("phase/REFERENCE_"+role.upper()+"_RETURN.private.json") for role in ("baseline","candidate")}
 native={role:read("phase/NATIVE_"+role.upper()+"_RETURN.private.json") for role in ("baseline","candidate")}
 need(len(exp["case_records"])==len(exp["workload"]["cases"])==len(prepared["cases"])==48,"CASE_CARDINALITY")
 need(read("phase/artifact_inputs/GUARD48.WORKLOAD.json")==exp["workload"],"ORIGINAL_WORKLOAD")
 need(exp["workload"]["repetitions"]==1 and exp["workload"]["warmup_iterations"]==0,"WORKLOAD_COUNTS")
 need(len(measured["observations"])==48,"MEASUREMENTS")
 for i,e in enumerate(entries):
  need(e["mode"]==("reference" if i<2 else "native") and e["role"]==("baseline" if i%2==0 else "candidate"),"ENTRY_ORDER")
  need(e["warmup"]==0 and e["repetitions"]==1,"ENTRY_REPETITIONS")
  need(e["cases"]==(exp["workload"]["cases"] if i<2 else prepared["cases"]),"ENTRY_CASE_BINDING")
 for role in ("baseline","candidate"):
  for obj,kind in ((vm[role],"VM"),(native[role],"native")):
   need(obj["returncode"]==0 and obj["started"] is True and obj["termination_confirmed"] is True,"RETURN_TERMINAL")
   report=obj["report"]
   need(report["complete"] is True and report["planned_cases"]==report["completed_cases"]==48 and report["warmup"]==0 and report["repetitions"]==1,"REPORT_COMPLETE")
   need(len(report["observations"])==48,"OBSERVATION_COUNT")
  need(measured["reference_runs"][role]==vm[role],"MEASUREMENT_VM_JOIN")
  need(measured["native_runs"][role]["normal"]==native[role] and measured["native_runs"][role]["traps"]==[],"MEASUREMENT_NATIVE_JOIN")
  need(native[role]["report"]["measured_calls"]==48,"MEASURED_CALLS")
  need(len(native[role]["buffer_snapshots"])==48,"NATIVE_SNAPSHOTS")
 counts=Counter(); rows=[]; codes=Counter()
 for i,record in enumerate(exp["case_records"]):
  case=exp["workload"]["cases"][i];prep=prepared["cases"][i]
  codes[str(record["return_code"])]+=1
  need(case["function"]==record["entry"] and case["arguments"][0]["bytes_hex"]==record["input_hex"],"INPUT_CASE")
  rawin=bytes.fromhex(record["input_hex"])
  need(len(rawin)==record["expected_input"]["byte_length"] and sha(rawin)==record["expected_input"]["sha256"],"INPUT_HEX_IDENTITY")
  vb=vm["baseline"]["report"]["observations"][i];vc=vm["candidate"]["report"]["observations"][i]
  need(prep==dict(case,expected=value(vb)),"OFFICIAL_PREPARED_PROJECTION")
  need((vb.get("values"),vb.get("trap_code"),vb["ledger"]["resources"])==(vc.get("values"),vc.get("trap_code"),vc["ledger"]["resources"]),"CANDIDATE_VM_SEMANTICS")
  declared="expected" in case
  need(declared==(record["expected_output_hex"] is not None),"DECLARED_ORACLE_SCOPE")
  if declared:
   rawout=bytes.fromhex(record["expected_output_hex"])
   need(len(rawout)==record["output_length"]==record["expected_output"]["byte_length"] and sha(rawout)==record["expected_output"]["sha256"],"OUTPUT_HEX_IDENTITY")
   need(case["expected"]==value(vb),"DECLARED_EXPECTED")
   if record["format_rejected"]:
    arg=case["arguments"][1]
    need(rawout==bytes([arg["fill_byte"]])*arg["byte_length"],"FORMAT_UNCHANGED_SENTINEL")
   else:need(record["arithmetic_oracle"] is True,"ARITHMETIC_ORACLE_DECLARATION")
  else:
   need(record["expected_output"] is None and record["return_code"]==2 and record["output_must_be_discarded"] is True and record["arithmetic_oracle"] is False,"UNSUPPORTED_NO_ORACLE")
  mr=measured["observations"][i]
  need(mr["index"]==i and mr["function"]==case["function"] and mr["arguments"]==case["arguments"],"MEASUREMENT_ORDER")
  for role in ("baseline","candidate"):
   v=vm[role]["report"]["observations"][i];n=native[role]["report"]["observations"][i]
   need(mr[role+"_vm"]==v and mr[role+"_native"]==n,"MEASURED_FULL_RETURN_JOIN")
   need(value(n)==prep["expected"] and n["mismatch"] is False,"NATIVE_PREPARED_EXPECTED")
   need(value(n)==value(v),"VM_NATIVE_VALUE_PARITY")
   need(native[role]["buffer_snapshots"][i]=={"case":i,"buffers":n["buffers"]},"NATIVE_SNAPSHOT_JOIN")
   need(v["status"]==n["status"]=="returned" and v["values"]==n["values"]==[record["return_code"]],"RETURN_CODE")
   need(len(v["buffers"])==len(n["buffers"])==2 and v["buffers"]==n["buffers"],"TWO_BUFFER_PARITY")
   counts["VM_native_two_buffer_parity_comparisons"]+=2
   for kind,o in (("VM",v),("native",n)):
    need(o["buffers"][0]==record["expected_input"],"INPUT_UNCHANGED")
    counts["input_hash_comparisons"]+=1
    if declared:
     need(o["buffers"][1]==record["expected_output"],"INDEPENDENT_COMPLETE_OUTPUT_HASH")
     counts["full_independent_output_hash_comparisons"]+=1
    else:counts["unsupported_output_observations_discarded"]+=1
   counts["VM_cases_confirmed"]+=1;counts["native_calls_confirmed"]+=1
   rows.append({"case_index":i,"id":record["id"],"role":role,"declared_full_output_oracle":declared,"return_code":record["return_code"],"input_unchanged":True,"VM_native_two_buffer_parity":True,"full_return_objects_joined_to_measurements":True,"raw_native_output_bytes_preserved":False,"output_discard_required":record["output_must_be_discarded"]})
 need(dict(codes)=={"0":26,"1":6,"2":16},"INDEPENDENT_STATUS_COUNTS")
 need(len({x["id"] for x in exp["case_records"]})==48 and Counter(x["id"][0] for x in exp["case_records"])=={"R":28,"B":20},"FIXED_CASE_IDS")
 need(sum(x["arithmetic_oracle"] is True for x in exp["case_records"])==26 and sum(x["format_rejected"] is True for x in exp["case_records"])==6,"ORACLE_CLASSES")
 need(dict(codes)=={k:v for k,v in exp["status_counts"].items() if v},"STATUS_COUNTS")
 expected_counts={"VM_cases_confirmed":96,"native_calls_confirmed":96,"full_independent_output_hash_comparisons":128,"VM_native_two_buffer_parity_comparisons":192,"input_hash_comparisons":192,"unsupported_output_observations_discarded":64}
 need(dict(counts)==expected_counts,"INDEPENDENT_COUNTS")
 for k,v in expected_counts.items():need(saved[k]==v and result["actual_output_comparisons"][k]==v,"REPORTED_COUNTS")
 need(len(saved["rows"])==96 and saved["raw_native_output_bytes_preserved"] is False,"SAVED_COMPARISON_SCOPE")
 lookup={(x["role"],x["case_index"]):x for x in saved["rows"]}
 need(len(lookup)==96,"SAVED_COMPARISON_UNIQUE")
 for row in rows:
  x=lookup[row["role"],row["case_index"]];need(x["id"]==row["id"] and x["VM_native_buffer_hash_parity"] is True,"COMPARISON_ROW")
  for k in ("VM","native"):
   need(x[k]["return_code"]==row["return_code"] and x[k]["input_unchanged"] is True and x[k]["full_independent_output_hash_checked"]==row["declared_full_output_oracle"] and x[k]["output_discard_required"]==row["output_discard_required"] and x[k]["raw_native_output_bytes_preserved"] is False,"COMPARISON_FIELDS")
 journal=seq_json((R/"phase/SDK_JOURNAL.private.jsonl").read_bytes())
 ec=Counter(x["event"] for x in journal)
 need(dict(ec)=={"TOOL_INTENT":21,"TOOL_RETURN":21,"COMPILE_ENTRY":2,"COMPILE_RETURN":2,"RUNNER_ENTRY_ATTEMPT":4,"RUNNER_ENTRY_ACCEPTED":4,"RUNNER_RETURN_OBSERVED":4,"RUNNER_RETURN_SAVED":4},"JOURNAL_EVENT_COUNTS")
 for ordinal in range(1,5):
  seq=[x for x in journal if x.get("ordinal")==ordinal and x["event"].startswith("RUNNER_")]
  need([x["event"] for x in seq]==["RUNNER_ENTRY_ATTEMPT","RUNNER_ENTRY_ACCEPTED","RUNNER_RETURN_OBSERVED","RUNNER_RETURN_SAVED"],"RUNNER_LIFECYCLE_ORDER")
  want_kind="reference" if ordinal<=2 else "native"
  want_role="baseline" if ordinal%2 else "candidate"
  need(all(x["role"]==want_role and x.get("kind",x.get("mode"))==want_kind for x in seq),"RUNNER_LIFECYCLE_ROLE")
 pending=None;answers=[];tools_seen=[]
 for x in journal:
  if x["event"]=="TOOL_INTENT":
   need(pending is None,"NESTED_UNRETURNED_TOOL");pending=x["tool"];tools_seen.append(pending)
  elif x["event"]=="TOOL_RETURN":
   need(pending==x["tool"] and x["answer"]["status"]=="completed","TOOL_PAIR")
   answers.append(x["answer"]);pending=None
 need(pending is None,"UNRETURNED_TOOL")
 need(not (set(tools_seen)&{"hia_adopt","hia_acquire","hia_invoke","hia_release"}),"UNEXPECTED_TRANSACTION_TOOL")
 for x in journal:
  if x["event"]=="COMPILE_RETURN":need(x["tuple_returned"] is True,"COMPILE_RETURN")
  if x["event"]=="RUNNER_RETURN_OBSERVED":
   need(x["reported_calls"]==48 and x["termination_confirmed"] is True and x["missing_count_not_assigned_zero"] is False,"RUNNER_OBSERVED")
  if x["event"] in ("RUNNER_ENTRY_ACCEPTED","RUNNER_RETURN_SAVED"):
   d=x["entry_arguments"] if x["event"]=="RUNNER_ENTRY_ACCEPTED" else x["full_return_object"]
   prefix="/home/qian-qi/HeptaRuntimeTasks/wsp-guard48-finite-bd719729-v2.qualification_once/"
   need(d["path"].startswith(prefix),"JOURNAL_DESCRIPTOR_ROOT")
   p=d["path"][len(prefix):];b=(R/p).read_bytes()
   need(len(b)==d["bytes"] and sha(b)==d["sha256"],"JOURNAL_DESCRIPTOR_BYTES")
 sqlp=R/"phase/isolated_sdk_store/state.sqlite3";sqlhash=sha(sqlp.read_bytes())
 conn=sqlite3.connect(sqlp.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
 try:
  table_counts={t:conn.execute("select count(*) from "+t).fetchone()[0] for t in ("artifacts","contexts","costs","cursors","execution_budgets","leases","profiles","requests","slots","versions")}
  need(table_counts=={"artifacts":59,"contexts":1,"costs":21,"cursors":6,"execution_budgets":1,"leases":0,"profiles":9,"requests":10,"slots":0,"versions":0},"SQL_COUNTS")
  request_rows=conn.execute("select tool,state,response from requests").fetchall()
  need(all(state=="completed" and json.loads(response) in answers for tool,state,response in request_rows),"SQL_COMPLETED_RESPONSES")
  need(conn.execute("select count(*) from costs where status!='completed'").fetchone()[0]==0,"SQL_COST_TERMINALS")
  budgets=conn.execute("select used_native_ns,owner from execution_budgets").fetchall()
  need(len(budgets)==1 and budgets[0][1] is None,"SQL_BUDGET_OWNER_RELEASED")
  costledger=read("phase/SDK_COST_LEDGER.private.json")
  need(str(budgets[0][0])==costledger["native_child_wall_ns"],"SQL_NATIVE_COST_LEDGER")
  artifact_rows=conn.execute("select sha256,content_key,kind from artifacts").fetchall()
  artifact_kinds=Counter()
  for digest,content_key,kind in artifact_rows:
   b=(R/"phase/isolated_sdk_store/artifacts"/digest).read_bytes()
   need(sha(b)==digest,"SQL_ARTIFACT_HASH");artifact_kinds[kind]+=1
  need(artifact_kinds["native"]==artifact_kinds["core"]==artifact_kinds["measurements"]==artifact_kinds["evaluation-receipt"]==1,"SQL_PRIMARY_ARTIFACTS")
 finally:conn.close()
 need(sha(sqlp.read_bytes())==sqlhash,"SQL_READONLY_UNCHANGED")
 native_sha="d434c487222ebbb1ec85638f1123834f42dbf65d9d7bed67ba71356c274f2049"
 core_sha="2991c75c0234b3c5d4e07e2784ffd680b61f834beac018225b8e893632aae26d"
 need(sha((R/"phase/guard48.actual.so").read_bytes())==native_sha,"ELF_IDENTITY")
 need(sha((R/"phase/artifact_inputs/GUARD48.core.json").read_bytes())==core_sha,"CORE_IDENTITY")
 need(measured["baseline_artifact"]["sha256"]==measured["candidate_artifact"]["sha256"]==native_sha,"SAME_ARTIFACT_ROLES")
 need(measured["outcome"]=="unchanged" and measured["metric"]=="artifact_bytes" and measured["baseline_value"]==measured["candidate_value"]=="55512","UNCHANGED_ARTIFACT_BYTES")
 for role in ("baseline","candidate"):
  core_digest=vm[role]["report"]["artifact_sha256"]
  need(read("phase/isolated_sdk_store/artifacts/"+core_digest)==read("phase/artifact_inputs/GUARD48.core.json"),"CANONICAL_CORE_IDENTITY")
  need(vm[role]["report"]["native_code_executed"] is False,"VM_DOES_NOT_EXECUTE_ELF")
  need(native[role]["report"]["artifact_sha256"]==native_sha,"NATIVE_ARTIFACT_IDENTITY")
 need(result["status"]=="completed_fixed_arithmetic_qualification" and result["meaning"]=="FINITE_GUARD_ARITHMETIC_QUALIFICATION_NOT_REAL_FIELD_ACCEPTANCE","RESULT_SCOPE")
 for k in ("counts_finalized","source_input_environment_postcheck","service_store_closed","full_VM_return_objects_preserved","full_native_runner_return_objects_preserved"):
  need(result[k] is True,"RESULT_TRUE:"+k)
 for k in ("actual_task_covered","arithmetic_overflow_return_3_exercised","historical_v1_VM_outputs_reconstructed","production_adoption_admitted","raw_VM_child_stdout_bytes_preserved","raw_native_output_bytes_preserved","universal_native_refinement_proved_by_finite_cases"):
  need(result[k] is False,"RESULT_FALSE:"+k)
 for k in ("adoption_calls","gradient_calls","lease_acquisitions","new_model_calls","new_optimization_candidates","new_sampling","parameter_owner_calls","real_708_rows_used"):
  need(result[k]==0,"NO_OTHER_WORK:"+k)
 target=result["actual_target_counts"]
 for k,v in {"compile_entries":2,"compile_returned_tuples":2,"VM_cases_reported":96,"native_calls_reported":96,"runner_entry_attempts":4,"runner_entries_rejected":0,"runner_return_events":4,"candidate_reference_semantic_pairs_checked":48,"projection_attempts":96,"projection_returned":96}.items():
  need(target[k]==v,"TARGET_COUNTS:"+k)
 need(worker["error"] is None and worker["exit_code_planned"]==0 and worker["service_closed"] is True and worker["source_input_postcheck"] is True,"WORKER_TERMINAL")
 for k in ("all_target_children_known_terminal","deadline_pass","owned_group_cleanup_once","worker_observed_WNOWAIT","worker_popen_completed","worker_reaped","worker_registration_complete","worker_spawn_attempted"):
  need(outer[k] is True,"OUTER:"+k)
 need(outer["status"]=="completed" and outer["error"] is None and outer["worker_exit_code"]==0 and outer["owner_success_exit_planned"]==0 and outer["UNKNOWN_replayed_or_retired"] is False,"OUTER_TERMINAL")
 provider_raw=(R.parent/"root_core_originals/ROOT_JOB_STATUS.original.json").read_bytes()
 core_archive=(R.parent/"root_core_library/Guard48_R2_Original_Core_Readback_R34.private.zip").read_bytes()
 need(sha(core_archive)=="bb4c9dc1438a7bf0b585d9591f178f4ba209ff0589e7f813bab403011a7df0f7","ROOT_CORE_ARCHIVE")
 with zipfile.ZipFile(io.BytesIO(core_archive)) as z:
  names=[n for n in z.namelist() if n.split("/")[-1]=="ROOT_JOB_STATUS.original.json"]
  need(len(names)==1 and z.read(names[0])==provider_raw,"PROVIDER_TOOL_IDENTITY")
 carrier=json.loads(provider_raw)
 provider=carrier["structuredContent"] or json.loads(next(x["text"] for x in carrier["content"] if x["type"]=="text"))
 need(provider["job_id"]=="1a2d4974782-5600-3fe9" and provider["state"]=="succeeded" and provider["exit_code"]==0 and provider["timed_out"] is False,"PROVIDER_SUCCESS")
 need(all(provider[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed")),"PROVIDER_DURABLE")
 for p,digest in snapshots.items():need(sha((R/p).read_bytes())==digest,"POSTCHECK:"+p)
 need(len(exp["source_rejections"])==8 and all(x["expected_ValueError"] is True for x in exp["source_rejections"]),"SAVED_HOST_REJECTION_RECORDS")
 need(result["source_freeze"]["sha256"]=="6d38c1d05b23bb529807554edba7c8c9d8cf8e236990e5e5b0fcf85098b8e7a5","R2_FREEZE")
 need(result["runner_return_custody"]["official_service_source_sha256"]=="14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621","OFFICIAL_PROJECTION_SOURCE")
 semantics=read("phase/CANDIDATE_VM_SEMANTICS.private.json")
 need(semantics["pairs"]==48 and semantics["value_first_trap_resources_exactly_equal"] is True and semantics["native_expected_still_comes_only_from_baseline_VM"] is True and semantics["unsupported_outputs_remain_discard_only"] is True,"SEMANTIC_RECEIPT")
 need(sha(rawm)==sha((R/"external/EVIDENCE_MANIFEST.private.json").read_bytes()),"MANIFEST_POSTCHECK")
 write_json(OUT/"PER_CASE_JOINS.public.json",{"schema":"hepta.guard48-finite.saved-per-case-joins.v1","rows":rows})
 report={
  "schema":"hepta.guard48-finite.saved-qualification-independent-review.v1",
  "review_pass":True,"original_qualification_confirmed":True,
  "scientific_execution_admitted":False,"new_scientific_execution":False,
  "source_freeze_sha256":result["source_freeze"]["sha256"],
  "source_tree":"a81c44e35913a7e54afe41834b03f59c35c1b90c",
  "source_and_delivery_tree":"a62d61764770b2acade7d8d91c255f50703037c1",
  "original_provider_job_id":provider["job_id"],
  "original_provider_terminal":{"state":provider["state"],"exit_code":provider["exit_code"],"timed_out":provider["timed_out"],"output_complete":provider["output_complete"],"output_durable":provider["output_durable"],"terminal_publication_confirmed":provider["terminal_publication_confirmed"],"original_tool_carrier_sha256":sha(provider_raw)},
  "originals":{"manifest_bytes":len(rawm),"manifest_sha256":sha(rawm),"bound_members":87,"bound_member_bytes":5494720,"all_manifest_member_hashes_before_after_equal":True,"manifest_and_external_terminal_are_additional":True,"complete_qualification_private_archive":{"filename":"Guard48_R2_Complete_Qualification_Originals.private.zip","bytes":1788636,"sha256":"dcd9c712dd59f97c4fc39565801caa406df4b2f20589ae546a76f2aa4da58999","library_file_id":"libfile_fde3_f-9336f5aa9f588191ae023abea08f5e71_8da960a3c0b48191a74898256d846263","version":0}},
  "full_return_objects":{"reference":2,"native":2,"saved_runner_entry_arguments":4,"complete_case_observations":192,"joined_to_measurements":True,"native_snapshots_joined":True,"official_value_projection_reimplemented_only_for_saved_objects":True,"official_service_source_sha256":"14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621"},
  "finite_scope":{"fixed_cases":48,"row_cases":28,"budget_cases":20,"arithmetic_complete_oracles":26,"format_unchanged_oracles":6,"unsupported_without_arithmetic_output_oracle":16,"host_rejection_records":8,"return_status_counts":dict(codes),"overflow_status3_exercised":False,"all_supported_cases_are_not_all_predicate_true":True},
  "independent_saved_comparisons":dict(counts),
  "SDK_journal":{"complete_JSON_objects":len(journal),"format":"concatenated pretty JSON objects, not one object per physical line","event_counts":dict(ec),"unreturned_tool_intents":0,"compile_entries":2,"compile_returns":2,"runner_entry_attempts":4,"runner_saved_returns":4,"no_adoption_or_lease_transaction_tools":True},
  "SQLite":{"mode":"read-only immutable local copy","sha256_before_after":sqlhash,"table_counts":table_counts,"all_request_responses_joined_to_original_journal":True,"all_costs_completed":True,"execution_budget_owner":None,"execution_budget_native_ns_matches_saved_cost_ledger":True,"artifact_rows":59,"all_artifact_content_bytes_hash_verified":True,"artifact_kind_counts":dict(artifact_kinds),"no_SQL_writes":True},
  "artifact":{"raw_Core_sha256":core_sha,"canonical_Core_JSON_equal":True,"native_ELF_bytes":55512,"native_ELF_sha256":native_sha,"same_artifact_both_roles":True,"outcome":"unchanged","metric":"artifact_bytes"},
  "lifecycle":{"worker_planned_exit":0,"worker_external_observed_exit":0,"provider_outer_exit":0,"worker_WNOWAIT_observed":True,"worker_reaped":True,"registered_group_cleanup_completed":True,"target_children_known_terminal":True,"service_closed_reported":True,"original_elapsed_prefix_seconds":outer["elapsed_before_terminal_fsync_seconds"],"original_worker_wall_prefix_before_result_fsync_seconds":result["worker_wall_prefix_before_result_fsync_seconds"],"original_worker_CPU_prefix_since_process_start_seconds":result["worker_CPU_prefix_since_process_start_seconds"],"original_reaped_worker_CPU_prefix_seconds":outer["reaped_worker_CPU_prefix_seconds"],"cost_prefixes_have_different_origins_not_additive":True},
  "limits":{"finite_arithmetic_qualification_only":True,"real_708_rows_used":0,"parameter_owner_calls":0,"adoption_calls":0,"lease_acquisitions":0,"raw_native_output_bytes_preserved":False,"raw_VM_child_stdout_bytes_preserved":False,"native_output_evidence":"complete returned observation objects and hashes; independent expected bytes are not observed native bytes","unsupported_outputs_discarded":True,"finite_cases_do_not_prove_universal_refinement":True,"unchanged_same_artifact_does_not_prove_quality_improvement":True,"original_missing_directory_collector_status":"UNKNOWN; not replayed, retired or replaced by this audit","complete_qualification_archive_is_not_all_source_or_metadata_task_bytes":True},
  "new_audit_work":{"source_or_oracle_imports":0,"ELF_loads":0,"SDK_calls":0,"VM_calls":0,"native_calls":0,"model_calls":0,"arithmetic_oracle_recomputations":0,"numeric_array_decodes":0,"new_H_processes":0,"saved_hex_decodes_hashes_and_JSON_SQL_reads_only":True},
  "new_audit_wall_prefix_seconds":time.monotonic()-started
 }
 write_json(OUT/"INDEPENDENT_SAVED_REVIEW.json",report)
 print(json.dumps({"review_pass":True,"report":"INDEPENDENT_SAVED_REVIEW.json","cases":48,"rows":len(rows),"saved_VM_observations":counts["VM_cases_confirmed"],"saved_native_observations":counts["native_calls_confirmed"],"new_target_calls":0},sort_keys=True))
def write_json(path,o):
 b=(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 try:
  off=0
  while off<len(b):
   n=os.write(fd,b[off:]);need(n>0,"SHORT_WRITE");off+=n
  os.fsync(fd)
 finally:os.close(fd)
 fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
if __name__=="__main__":
 import resource,signal
 resource.setrlimit(resource.RLIMIT_CPU,(5,6))
 resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
 resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 def stop(signum,frame):os._exit(124)
 signal.signal(signal.SIGALRM,stop);signal.alarm(8)
 try:main()
 except BaseException as e:
  if OUT.is_dir():
   try:write_json(OUT/"FAILURE.json",{"schema":"hepta.guard48-finite.saved-audit-failure.v1","type":type(e).__name__,"message":str(e),"new_target_calls":0})
   except Exception:pass
  raise
 finally:signal.alarm(0)
