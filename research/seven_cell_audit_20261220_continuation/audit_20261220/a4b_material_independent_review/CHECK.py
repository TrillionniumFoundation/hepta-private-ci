"""Independent retained-byte review of A4b Stage2a. No Rust, credit, fit or native execution."""
from pathlib import Path
from collections import Counter
import difflib,gzip,hashlib,json,re,time,tomllib
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-a4b-material-sealed")
D=BASE/"delivery_stage2a"
S1=Path("/home/qian-qi/hepta-seven-cell-4f93-a4b-data")
S1D=S1/"delivery_stage1"
OUT=Path(__file__).resolve().parent
C=Counter();SEEN={};START=time.perf_counter()
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def git_blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw(path):
    p=Path(path);b=p.read_bytes();pin=sha_bytes(b)
    if p in SEEN:ok(SEEN[p]==pin,"same_retained_file_on_repeat_read")
    else:SEEN[p]=pin
    return b
def read(path):
    p=Path(path);b=raw(p)
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def check(path,item):
    b=raw(path);ok(len(b)==item["bytes"] and sha_bytes(b)==item["sha256"],"retained_byte_pin")
    if "git_blob" in item:ok(git_blob(b)==item["git_blob"],"retained_Git_blob_identity")
    return b
refs=read(OUT/"REFERENCE_INPUTS.json")
ok(sha_bytes(raw(D/"PROVENANCE.json"))==refs["provenance_sha256"],"independently_supplied_provenance_pin")
p=read(D/"PROVENANCE.json");fmt=read(D/"FORMAT_RESULT.json")
ok(p["contract_commit"]==refs["contract_commit"] and p["stage1_commit"]==refs["stage1_commit"],"frozen_contract_and_stage1")
ok(len(p["files"])+1==26 and set(str(x.relative_to(D)) for x in D.rglob("*") if x.is_file())==set(p["files"])|{"PROVENANCE.json"},"complete_26_file_delivery")
for n,item in p["files"].items():check(D/n,item)
mb=gzip.decompress(raw(D/"SOURCE_MANIFEST.json.gz"));m=json.loads(mb)
ok(sha_bytes(mb)==refs["successful_test_source_manifest"] and len(m["files"])==313,"complete_successful_313_source_manifest")
pre=read(D/"PREFORMAT_SOURCES.json.gz");prep=read(D/"PREPARE_INPUTS.json.gz");parents=read(D/"A2_PARENT_SOURCES.json.gz")
ok(parents["credit_update.rs"]==prep["old_credit"]==refs["old_credit"] and parents["lib.rs"]==prep["old_lib"]==refs["old_lib"],"old_A2_sources_directly_equal_Git_readback")
ok(git_blob(refs["old_credit"].encode())==refs["old_credit_blob"] and git_blob(refs["old_lib"].encode())==refs["old_lib_blob"],"old_A2_Git_object_binding")
for n,item in m["files"].items():
    if n in pre:
        b=pre[n].encode()
        ok(len(b)==item["bytes"] and sha_bytes(b)==item["sha256"]==fmt["before_sha256"][n],"tested_preformat_sources_exact")
        ok(sha_bytes(raw(BASE/n))==fmt["after_sha256"][n],"final_format_pin_exact")
    else:check(BASE/n,item)
ok(set(pre)==set(fmt["before_sha256"])==set(fmt["after_sha256"]) and len(pre)==8,"exact_format_scope")
for n,pin in refs["original_read_pins"].items():
    path=("candidate/" if n=="credit_update.rs" else "temporal/")+n
    ok(sha_bytes(pre[path].encode())==pin,"independent_prefinal_readback")
for n,pin in refs["final_read_pins"].items():
    ok(sha_bytes(raw(BASE/"temporal"/n))==pin,"independent_final_source_readback")
ok(pre["candidate/credit_update.rs"]==prep["new_credit"] and pre["candidate/lib.rs"]==prep["new_lib"],"prepared_A2_equals_tested_source")
for n,text in prep["files"].items():
    path="temporal/"+n
    tested=pre.get(path)
    if tested is None:tested=raw(BASE/path).decode()
    ok(tested==text,"prepared_temporal_equals_tested_source")
ok(raw(BASE/"justfile").decode()==prep["just"],"exact_scoped_test_and_format_recipes")
ok(fmt["exit_code"]==0 and fmt["source_drift_outside_changed_files"]==[] and p["source_drift"]==[]
    and not fmt["tests_rerun_after_fmt"] and not p["tests_rerun_after_fmt"],"format_receipt_without_invented_retest")
changed_by_format=[n for n in pre if fmt["before_sha256"][n]!=fmt["after_sha256"][n]]
ok(set(changed_by_format)=={"temporal/lib.rs","temporal/material.rs","temporal/material_tests.rs","temporal/material_wire.rs","temporal/request_wire.rs"},"five_new_files_changed_only_in_final_format")

# Exact unchanged product and A3 inputs; only isolated workspace/A2 additions may differ.
m1=read(S1D/"SOURCE_MANIFEST.json.gz");p1=read(S1D/"PROVENANCE.json")
allowed={"candidate/credit_update.rs","candidate/lib.rs","Cargo.toml","Cargo.lock","justfile"}
ok(set(m["files"])-set(m1["files"])=={"temporal/"+n for n in p["code_files"]},"only_seven_expected_new_inputs")
for n in m1["files"]:
    if n not in allowed:
        ok(raw(BASE/n)==raw(S1/n),"unchanged_stage1_product_and_A3_input")
for item in p1["product_elements"]:
    check(BASE/item["path"].removeprefix("codex-rs/"),item)
ok(sha_bytes(raw(BASE/"hepta-neuron/src/cell_head_training_frame_store.rs"))==
   "8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72","original_frame_store_unchanged")
old=refs["old_credit"];new=raw(BASE/"candidate/credit_update.rs").decode()
anchor="impl CellUpdatePortV1 for ScalarCreditUpdatePortV1<'_> {"
ok(old[old.index(anchor):]==new[new.index(anchor):],"complete_propose_tail_byte_equal")
a="        let source = decode_head_v1(input.source_payload, input.source_pin)"
old_block=old[old.index(a):old.index("        Ok(Self {",old.index(a))]
new_block=new[new.index(a):new.index("        Ok(ScalarCreditInputIdentityV1 {",new.index(a))]
ok(old_block==new_block and len(old_block)==2882,"pure_identity_extract_byte_equal")
getter="    pub fn dataset_digest(&self) -> Digest32 {"
ok(old[old.index(getter):]==new[new.index(getter):],"all_old_getters_and_propose_unchanged")
def projection(text):return text[text.index("fn projection("):].split("\n}\n",1)[0]+"\n}"
ok(projection(raw(BASE/"admission/source_admission.rs").decode())==projection(raw(BASE/"temporal/fixture_projection.rs").decode()),"fixture_private_projection_exact_original")
patch=[];diff_total=0;linecounts={}
for e in p["a2_elements"]:
    n=Path(e["path"]).name;b=check(BASE/"candidate"/n,e)
    ok(git_blob(b)==e["sha"],"final_A2_blob_pin")
    prev=parents[n];diff=list(difflib.unified_diff(prev.splitlines(True),b.decode().splitlines(True),fromfile="a/"+e["path"],tofile="b/"+e["path"]))
    plus=sum(x.startswith("+") and not x.startswith("+++") for x in diff)
    minus=sum(x.startswith("-") and not x.startswith("---") for x in diff)
    ok((plus,minus,len(b.decode().splitlines()))==(e["added"],e["removed"],e["lines"]),"exact_A2_diff_and_lines")
    diff_total+=plus+minus;patch.extend(diff);linecounts["candidate/"+n]=e["lines"]
ok("".join(patch)==raw(D/"A2_CHANGES.patch").decode() and diff_total==40,"exact_40_line_A2_patch")
newlines=0
for n,item in p["code_files"].items():
    b=check(BASE/"temporal"/n,item)
    ok(len(b.decode().splitlines())==item["lines"],"new_code_lines")
    newlines+=item["lines"];linecounts["temporal/"+n]=item["lines"]
ok(newlines==607 and newlines+diff_total==647,"647_source_diff_lines_including_new_Cargo_manifest")
ok(all(v<=500 for n,v in linecounts.items() if n.endswith(".rs")),"all_eight_changed_Rust_files_within_500")
old_lock=tomllib.loads(raw(D/"BEFORE_Cargo.lock").decode());new_lock=tomllib.loads(raw(D/"Cargo.lock").decode())
def external(lock):
    return sorted((x["name"],x["version"],x.get("source"),x.get("checksum")) for x in lock["package"] if "source" in x)
ok(external(old_lock)==external(new_lock),"external_dependency_versions_sources_checksums_unchanged")
old_local={x["name"] for x in old_lock["package"] if "source" not in x}
new_local={x["name"] for x in new_lock["package"] if "source" not in x}
ok(new_local-old_local=={"codex-hepta-temporal-durable-research"} and old_local<=new_local,"only_new_local_research_package")

receipts={};sums={}
expected={"material_round1":(3,"codex-hepta-temporal-durable-research",
  "962277209e837ac230411d5f416a12c367f76b8f0aa5a5cd5b32a05f50075481"),
 "a2_compat_round1":(17,"codex-hepta-head-candidate-research",
  "cd4fc163c549147acf3cfc0427f4e13b21b90a580af8c48a7fea4c74cd7401d5")}
for label,(count,package,pin) in expected.items():
    q=D/"evidence"/label;r=read(q/"TEST_RESULT.json");receipts[label]=r
    ok(sha_bytes(raw(q/"TEST_RESULT.json"))==pin,"original_test_result_pin")
    ok(gzip.decompress(raw(q/"SOURCE_MANIFEST.json.gz"))==mb and r["source_manifest_sha256"]==sha_bytes(mb)
       and r["source_changes"]==[],"actual_test_inputs_unchanged")
    ok(r["exit_code"]==0 and r["command"][1:]==["test","-p",package,"--lib","--","--nocapture","--test-threads=1"]
       and r["cwd"]=="/home/qian-qi/hepta-seven-cell-4f93-a4b-temporal","actual_test_scope")
    stdout=raw(q/"TEST_STDOUT.txt").decode();stderr=raw(q/"TEST_STDERR.txt").decode()
    summary=f"test result: ok. {count} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;"
    ok(summary in stdout and stdout.count("test result:")==1,"actual_cargo_test_count")
    ok(f"cargo test --offline --locked -p {package} --lib" in stderr,"locked_offline_test_command")
    ok(not r["tests_rerun_after_fmt"],"no_claim_of_final_format_retest")
    sums[label]={"passed":count,"failed":0,"ignored":0}
material_log=raw(D/"evidence/material_round1/TEST_STDOUT.txt").decode()
ok(material_log.count("ARTIFACT_PUBLISHED ")==9 and material_log.count("BUNDLE_APPENDED ")==3
   and material_log.count("PAYLOAD_READ_BACK ")==6,"three_actual_controlled_A3_fixture_paths")
ok("TYPED_MATERIAL_ROUND_TRIP bytes=3461 payload=06fa7e4230ddeb8429d4a84b87135b90a0f024bdefc983de6757476a38f45074 phase=material-only" in material_log,
   "actual_canonical_material_round_trip_log")
ok(receipts["material_round1"]["legacy_fixture_files"]==receipts["a2_compat_round1"]["legacy_fixture_files"]
   and len(receipts["material_round1"]["legacy_fixture_files"])==8,"same_auxiliary_old_fixture_index_not_a_new_cold_gate")
u=read(D/"UNCERTAIN_SEAL_RECORD.json")
ok(u["original_launch"]["job_id"]=="1a29695cd69-d253-1f78" and u["original_launch"]["outcome"]=="unknown"
   and u["original_launch"]["state"]=="launch_unknown" and not u["original_launch"]["automatic_retry"],
   "unknown_original_seal_preserved_as_unknown")
ss=refs["new_seal_status"]
ok(ss["job_id"]=="1a2969b4a99-d253-1fdd" and ss["state"]=="succeeded" and ss["exit_code"]==0
   and ss["terminal_publication_confirmed"],"new_isolated_seal_independent_runtime_status")
for path,pin in list(SEEN.items()):
    ok(sha_bytes(path.read_bytes())==pin,"all_reviewed_files_unchanged")
elapsed=time.perf_counter()-START
result={
 "schema":"hepta.a4b.stage2a.independent-review.v1",
 "status":"PASS_LIMITED_MATERIAL_QUALIFICATION",
 "method":"Read retained sources, direct fixed Git parent bytes, original test records and final formatted sources; no test/credit/fit/native rerun.",
 "contract_commit":p["contract_commit"],"stage1_commit":p["stage1_commit"],
 "delivery_provenance_sha256":refs["provenance_sha256"],
 "source_manifest_sha256":sha_bytes(mb),"source_entries":len(m["files"]),
 "delivery_files":len(p["files"])+1,"checks":dict(sorted(C.items())),
 "final_A2_bytes_equal_tested":all(fmt["before_sha256"][n]==fmt["after_sha256"][n] for n in ("candidate/credit_update.rs","candidate/lib.rs")),
 "complete_propose_tail_byte_equal":True,"identity_body_byte_equal":True,
 "identity_body_chars":len(old_block),"unchanged_stage1_source_entries":C["unchanged_stage1_product_and_A3_input"],
 "new_temporal_code_files":p["code_files"],"final_A2_elements":p["a2_elements"],
 "line_counts":linecounts,"A2_diff_lines":diff_total,"new_code_lines_including_Cargo":newlines,
 "code_diff_lines_including_new_Cargo":diff_total+newlines,
 "changed_Rust_files_within_500":True,
 "whole_workspace_500_line_gate_claimed":False,
 "test_outcomes":sums,
 "test_result_sha256":{k:v[2] for k,v in expected.items()},
 "test_command_wall_seconds":{k:v["wall_seconds"] for k,v in receipts.items()},
 "source_parse_owner_IO_cost_within_A2_kernel_budget_claimed":False,
 "new_material_path_credit_calls":0,"A2_regression_credit_calls_present_separately":True,
 "typed_journal_admission_executed":False,"live_permit_implemented":False,
 "full_temporal_durable_attempt_closed":False,
 "tests_rerun_by_reviewer":False,"tests_rerun_after_final_fmt":False,
 "files_changed_by_final_format":changed_by_format,
 "new_material_binary_fixture_archived":False,
 "external_dependency_versions_sources_checksums_unchanged":True,
 "original_seal_job":"1a29695cd69-d253-1f78","original_seal_status":"unknown",
 "new_isolated_seal_job":ss["job_id"],"new_isolated_seal_status":ss["state"],
 "all_reviewed_files_unchanged":True,"reviewed_files":len(SEEN),"review_wall_seconds":elapsed,
 "limitations":[
 "Material is historical data. Source/row/model authority must be entered again; current permission is not recovered by decoding.",
 "Input inspection intentionally does not execute temporal-credit semantics; later original credit errors remain possible.",
 "Three material tests do not implement typed journal, live permit, attempt completion, selection or adoption.",
 "Actual material fixture binaries were temporary; retained evidence is source assertions and original logs.",
 "Final formatting changed five new files and was not followed by tests. Manual source review does not claim a new executed test.",
 "The existing Stage1 lib.rs 579-line exception remains separately documented; this checks only the eight changed Rust files.",
 "Budget working bytes are the inherited internal-buffer bound, excluding borrowed inputs, allocator and RSS.",
 "The original uncertain sealing launch remains unknown; the new isolated result does not prove that earlier task never executed."
 ],
 "RSI_claim":False
}
(OUT/"REVIEW_RESULT.json").open("x").write(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"status":result["status"],"source_entries":len(m["files"]),"delivery_files":len(p["files"])+1,
 "reviewed_files":len(SEEN),"result_sha256":sha_bytes((OUT/"REVIEW_RESULT.json").read_bytes()),"review_wall_seconds":elapsed}))
