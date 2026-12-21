"""Independent retained-data/source review for A4b completion codec. No credit, tests, fitting or native execution."""
from pathlib import Path
from collections import Counter
import difflib,gzip,hashlib,json,re,time
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-a4b-completion-v2")
D=BASE/"delivery_stage2b_completion";B=D/"review_baseline"
PREV=Path("/home/qian-qi/hepta-seven-cell-4f93-a4b-material-sealed")
PREVD=PREV/"delivery_stage2a"
OUT=Path(__file__).resolve().parent
C=Counter();SEEN={};START=time.perf_counter()
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw(path):
    p=Path(path);b=p.read_bytes();pin=sha_bytes(b)
    if p in SEEN:ok(SEEN[p]==pin,"repeat_read_same_bytes")
    else:SEEN[p]=pin
    return b
def read(path):
    p=Path(path);b=raw(p)
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def check(path,item):
    b=raw(path);ok(len(b)==item["bytes"] and sha_bytes(b)==item["sha256"],"retained_bytes_and_size")
    if "git_blob" in item:ok(blob(b)==item["git_blob"],"retained_git_object")
    return b
refs=read(OUT/"REFERENCE_INPUTS.json")
ok(sha_bytes(raw(D/"PROVENANCE.json"))==refs["provenance_sha256"],"independent_delivery_pin")
p=read(D/"PROVENANCE.json");bp=read(B/"PROVENANCE.json")
ok(p["contract_commit"]==refs["contract_commit"] and p["stage2a_commit"]==refs["stage2a_commit"],"frozen_contract_and_stage2a")
ok(set(str(x.relative_to(D)) for x in D.rglob("*") if x.is_file())==set(p["files"])|{"PROVENANCE.json"}
   and len(p["files"])+1==33,"complete_33_file_delivery")
for n,item in p["files"].items():check(D/n,item)
ok(set(str(x.relative_to(B)) for x in B.rglob("*") if x.is_file())==set(bp["files"])|{"PROVENANCE.json","FINAL_SOURCES.json.gz"}
   and len(bp["files"])+1==16,"original_16_file_baseline_plus_frozen_final_sources")
for n,item in bp["files"].items():check(B/n,item)
fmt=read(D/"FORMAT_RESULT.json");bfmt=read(B/"FORMAT_RESULT.json")
pre=read(D/"PREFORMAT_SOURCES.json.gz");bpre=read(B/"PREFORMAT_SOURCES.json.gz")
bfinal=read(B/"FINAL_SOURCES.json.gz");parents=read(D/"PARENT_SOURCES.json.gz")
mbytes=gzip.decompress(raw(D/"SOURCE_MANIFEST.json.gz"));m=json.loads(mbytes)
bbytes=gzip.decompress(raw(B/"SOURCE_MANIFEST.json.gz"));bm=json.loads(bbytes)
ok(sha_bytes(mbytes)==refs["v2_source_manifest_sha256"] and len(m["files"])==317,"v2_317_actual_source_manifest")
ok(sha_bytes(bbytes)==refs["v1_source_manifest_sha256"] and len(bm["files"])==317,"v1_317_actual_source_manifest")
ok(parents==read(B/"PARENT_SOURCES.json.gz") and parents["lib.rs"]==refs["old_lib"]
   and blob(refs["old_lib"].encode())==refs["old_lib_blob"],"same_seven_parent_sources_and_direct_Git_lib")
ok(set(pre)==set(bpre)==set(bfinal)==set(fmt["before_sha256"])==set(fmt["after_sha256"])
   ==set(bfmt["before_sha256"])==set(bfmt["after_sha256"]) and len(pre)==5,"exact_five_source_format_and_baseline_sets")
for n,text in bpre.items():
    item=bm["files"]["temporal/"+n];b=text.encode()
    ok(sha_bytes(b)==item["sha256"]==bfmt["before_sha256"][n]==refs["v1_readback_pins"][n]
       and len(b)==item["bytes"],"v1_original_tested_bytes")
    ok(sha_bytes(bfinal[n].encode())==bfmt["after_sha256"][n]==refs["v1_final_readback_pins"][n],"v1_formatted_frozen_bytes")
for n,item in bm["files"].items():
    if n not in {"temporal/"+q for q in bpre}:check(BASE/n,item)
for n,item in m["files"].items():check(BASE/n,item)
for n,text in pre.items():
    ok(text.encode()==raw(BASE/"temporal"/n),"v2_final_source_byte_equal_tested_preformat")
    ok(sha_bytes(text.encode())==fmt["before_sha256"][n]==fmt["after_sha256"][n]==refs["v2_readback_pins"][n],"v2_tested_and_final_pins_exact")
ok(fmt["before_sha256"]==fmt["after_sha256"] and fmt["exit_code"]==bfmt["exit_code"]==0
   and fmt["source_drift"]==bfmt["source_drift"]==[] and p["source_drift"]==[]
   and not fmt["tests_rerun_after_fmt"] and not bfmt["tests_rerun_after_fmt"],"format_receipts_no_invented_retest")

ok(m["review_baseline_provenance_sha256"]==sha_bytes(raw(B/"PROVENANCE.json")),"v2_manifest_binds_original_review_baseline")
ok(sha_bytes(raw(PREVD/"PROVENANCE.json"))==refs["stage2a_provenance_sha256"]==
   bm["stage2a_provenance_sha256"],"exact_previous_stage2a_provenance")
pm=read(PREVD/"SOURCE_MANIFEST.json.gz");pp=read(PREVD/"PROVENANCE.json")
ok(set(m["files"])==set(bm["files"]) and set(m["files"])-set(pm["files"])==
   {"temporal/"+n for n in ("completion.rs","completion_wire.rs","error_wire.rs","completion_tests.rs")},"only_four_new_completion_files")
for n in pm["files"]:
    if n!="temporal/lib.rs":ok(raw(BASE/n)==raw(PREV/n),"unchanged_stage2a_product_A2_A3_material_input")
for n,t in parents.items():
    ok(t.encode()==raw(PREV/"temporal"/n),"all_seven_parent_sources_exact")
    ok(sha_bytes(t.encode())==pp["code_files"][n]["sha256"],"prior_final_code_pins")
for n in ("Cargo.lock","Cargo.toml","justfile"):
    ok(raw(BASE/n)==raw(PREV/n),"unchanged_dependency_lock_workspace_and_recipe")
for n,path in {"temporal_credit.rs":"hepta-neuron/src/plasticity/temporal_credit.rs",
 "plasticity.rs":"hepta-neuron/src/plasticity.rs","cell_head.rs":"hepta-neuron/src/cell_head.rs"}.items():
    ok(sha_bytes(raw(BASE/path))==refs["original_product_reference_pins"][n],"original_product_semantic_reference_unchanged")
current={n:raw(BASE/"temporal"/n).decode() for n in pre}
ok(current["completion.rs"].count(refs["deadline_block"])==1
   and current["completion.rs"].replace(refs["deadline_block"],"",1)==bfinal["completion.rs"],"exact_five_line_deadline_invariant_change")
ok(current["completion_tests.rs"].count(refs["probe_block"])==1
   and current["completion_tests.rs"].replace(refs["probe_block"],"",1)==bfinal["completion_tests.rs"],"exact_five_line_existing_record_probe")
for n in set(current)-{"completion.rs","completion_tests.rs"}:
    ok(current[n]==bfinal[n],"other_three_completion_sources_unchanged_after_review")

registration="\nmod completion;\nmod completion_wire;\nmod error_wire;\npub use completion::ScalarCreditCompletionV1;\n#[cfg(test)]\nmod completion_tests;\n"
ok(current["lib.rs"]==refs["old_lib"]+registration,"lib_only_seven_line_registration")
patch=[];diff_total=0;linecounts={}
for e in p["code_elements"]:
    n=e["path"];b=check(BASE/"temporal"/n,e)
    ok(blob(b)==e["sha"],"final_completion_Git_blob_pin")
    previous=parents.get(n,"");diff=list(difflib.unified_diff(previous.splitlines(True),b.decode().splitlines(True),
      fromfile="a/temporal/"+n,tofile="b/temporal/"+n))
    plus=sum(x.startswith("+") and not x.startswith("+++") for x in diff)
    minus=sum(x.startswith("-") and not x.startswith("---") for x in diff)
    ok((plus,minus,len(b.decode().splitlines()))==(e["added"],e["removed"],e["lines"]),"exact_diff_and_lines")
    patch.extend(diff);diff_total+=plus+minus;linecounts[n]=e["lines"]
ok(diff_total==635 and "".join(patch)==raw(D/"CHANGES.patch").decode(),"exact_635_line_completion_patch")
ok(max(linecounts.values())==170,"changed_files_maximum_170_lines")
for e in bp["code_elements"]:
    b=bfinal[e["path"]].encode()
    ok(len(b)==e["bytes"] and sha_bytes(b)==e["sha256"] and blob(b)==e["sha"],"v1_final_code_manifest")
# Bounded source check, not a general Rust call-graph proof.
for n in ("completion.rs","completion_wire.rs","error_wire.rs"):
    t=current[n]
    ok(all(x not in t for x in ("ScalarCreditUpdatePortV1::new(","accumulate_frozen_temporal_credit_q24(",
       "construct_action_candidate_v1(",".propose(")),"no_direct_learner_or_credit_constructor_in_cold_codec_files")
ok(current["completion_tests.rs"].count("port.propose(material.request())")==1
   and current["completion_tests.rs"].count("#[test]")==4,"one_actual_propose_helper_for_same_four_paths")

receipts={};outcomes={};credit_calls={};test_pins={}
expected=[
 ("completion_round1",B,bbytes,"/home/qian-qi/hepta-seven-cell-4f93-a4b-completion"),
 ("completion_round2",D,mbytes,"/home/qian-qi/hepta-seven-cell-4f93-a4b-completion-v2")]
for label,folder,mb,cwd in expected:
    q=folder/"evidence"/label;r=read(q/"TEST_RESULT.json");receipts[label]=r
    test_pins[label]=sha_bytes(raw(q/"TEST_RESULT.json"))
    ok(r["source_manifest_sha256"]==sha_bytes(mb) and r["source_changes"]==[]
       and r["exit_code"]==0,"actual_scoped_test_result_and_source")
    ok(r["command"][1:]==["test","-p","codex-hepta-temporal-durable-research","completion_tests","--","--nocapture"]
       and r["cwd"]==cwd,"actual_completion_filter_scope")
    stdout=raw(q/"TEST_STDOUT.txt").decode();stderr=raw(q/"TEST_STDERR.txt").decode()
    ok(stdout.count("test result:")==1 and
      "test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 3 filtered out;" in stdout,
      "four_actual_passes_three_material_tests_filtered")
    ok("cargo test --offline --locked -p codex-hepta-temporal-durable-research completion_tests -- --nocapture" in stderr,
      "isolated_custom_just_to_cargo_command")
    rows=re.findall(r"COMPLETION_ROUND_TRIP bytes=(\d+) original_credit_calls=(\d+) result=([^\n]+)",stdout)
    ok(len(rows)==4 and all(int(x[1])==1 for x in rows),"four_original_one_call_records")
    credit_calls[label]=sum(int(x[1]) for x in rows)
    c=Counter("Candidate" if "Ok(Candidate(" in x[2] else "NoUpdate" if "Ok(NoUpdate)" in x[2] else x[2] for x in rows)
    ok(c=={"Candidate":1,"NoUpdate":1,"Err(InvalidInput)":2},"actual_result_categories")
    ok(stdout.count("ARTIFACT_PUBLISHED ")==12 and stdout.count("BUNDLE_APPENDED ")==4
       and stdout.count("PAYLOAD_READ_BACK ")==8,"four_actual_source_freeze_fixture_paths")
    ok(not r["tests_rerun_after_fmt"],"test_receipt_no_final_format_retest")
    outcomes[label]={"passed":4,"failed":0,"ignored":0,"filtered_out":3,"record_bytes":sorted(int(x[0]) for x in rows)}
for refs_key in ("v1_published_original_logs","v2_published_original_logs"):
    for n,text in refs[refs_key].items():ok(raw(D/n).decode()==text,"direct_Git_original_logs_equal_ROG")
ok(sum(credit_calls.values())==8,"eight_actual_credit_calls_across_two_qualifications")
ok(receipts["completion_round1"]["legacy_fixture_files"]==receipts["completion_round2"]["legacy_fixture_files"],
   "old_raw_fixture_index_only_not_new_raw_execution")
ok(sha_bytes(raw(D/"PROVENANCE.json"))==refs["published_provenance_sha256"] and blob(raw(D/"PROVENANCE.json"))==refs["published_provenance_git_blob"],"published_commit_provenance_matches")
for path,pin in list(SEEN.items()):ok(sha_bytes(path.read_bytes())==pin,"all_reviewed_files_unchanged")
elapsed=time.perf_counter()-START

result={
 "schema":"hepta.a4b.completion.independent-review.v1",
 "status":"PASS_LIMITED_COMPLETION_CODEC",
 "method":"Retained source/original test logs and fixed Git objects only; no test, credit, fit, native, or Rust execution by reviewer.",
 "contract_commit":p["contract_commit"],"stage2a_commit":p["stage2a_commit"],"published_commit":refs["published_commit"],
 "delivery_provenance_sha256":refs["provenance_sha256"],"delivery_files":len(p["files"])+1,
 "v1_source_manifest_sha256":sha_bytes(bbytes),"v2_source_manifest_sha256":sha_bytes(mbytes),
 "source_entries_per_round":len(m["files"]),"unchanged_stage2a_inputs":C["unchanged_stage2a_product_A2_A3_material_input"],
 "original_review_baseline_files":16,"original_final_source_snapshot_retained":True,
 "review_correction":{"production_added_lines":5,"test_added_lines":5,"other_completion_files_changed":0,
   "rule":"DeadlineExceeded implies floor(elapsed_nanos/1000) exceeds request.maximum_elapsed_micros.",
   "actual_new_deadline_credit_experiment":False},
 "final_sources":p["code_elements"],"code_diff_lines":diff_total,"line_counts":linecounts,
 "final_code_bytes_identical_to_tested_source":True,"tests_rerun_after_format":False,
 "test_outcomes":outcomes,"original_credit_calls_per_round":credit_calls,"total_actual_credit_calls":sum(credit_calls.values()),
 "distinct_qualification_paths":4,"independent_scientific_samples_claimed":False,
 "test_result_sha256":test_pins,"test_command_wall_seconds":{k:v["wall_seconds"] for k,v in receipts.items()},
 "deadline_inconsistent_record_rejection_asserted":True,"actual_deadline_execution_qualified":False,
 "zero_credit_call_actual_attempt_qualified":False,"all_error_variants_executed":False,
 "typed_completion_round_trip_in_same_process":True,"typed_journal_recovery_executed":False,
 "A3_revalidation_at_propose_in_tests":False,"live_row_model_authority_in_tests":False,
 "live_permit_closed":False,"full_temporal_durable_attempt_closed":False,
 "original_encoded_completion_files_archived":False,
 "checks":dict(sorted(C.items())),"all_reviewed_files_unchanged":True,
 "reviewed_files":len(SEEN),"review_wall_seconds":elapsed,
 "limitations":[
 "The four executed outcomes qualify same-process data codec only, not typed journal/witness recovery.",
 "Tests freeze source through A3 then create a direct A2 port; they do not re-enter A3 CURRENT at propose or enter live row/model owners.",
 "Historical data validation preserves original facts and field relations but does not recompute or independently certify numerical credit.",
 "Deadline field relation is checked; the added negative assertion reuses an existing record and is not an observed runtime timeout.",
 "Two actual error outcomes (credit FutureFeedback and head ParameterRange) do not qualify all reachable error variants or the zero-credit-call deadline path.",
 "Original material/completion bytes are checked by runtime equality assertions, but are not separately archived binary fixtures here.",
 "The final format did not change source bytes. No post-format tests were rerun.",
 "Retained raw fixture indices are incidental runner evidence, not new raw cold tests.",
 "Original working-bytes bound excludes borrowed inputs, allocator and RSS; command wall times are not credit performance metrics.",
 "No production user-trajectory authorization, selection, adoption, next-run consumption, or RSI is established."
 ],"RSI_claim":False
}
(OUT/"REVIEW_RESULT.json").open("x").write(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"status":result["status"],"source_entries":len(m["files"]),"delivery_files":len(p["files"])+1,
 "credit_calls":sum(credit_calls.values()),"reviewed_files":len(SEEN),"result_sha256":sha_bytes((OUT/"REVIEW_RESULT.json").read_bytes()),
 "review_wall_seconds":elapsed}))
