"""Independent read-only review of A4b Stage1 data facade and retained test records."""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,re,time
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-a4b-data")
D=BASE/"delivery_stage1"
OLD=Path("/home/qian-qi/hepta-seven-cell-4f93-a4a-new")
FIXTURE=Path("/home/qian-qi/hepta-seven-cell-4f93-a4a-baseline/legacy_bytes_v1")
OUT=Path(__file__).resolve().parent
C=Counter();SEEN={};START=time.perf_counter()
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def raw(p):
    p=Path(p);b=p.read_bytes();pin=sha_bytes(b)
    if p in SEEN:ok(SEEN[p]==pin,"retained_file_identity_stable")
    else:SEEN[p]=pin
    return b
def sha(p):return sha_bytes(raw(p))
def read(p):
    p=Path(p);b=raw(p)
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def check(p,item):
    b=raw(p);ok(len(b)==item["bytes"] and sha_bytes(b)==item["sha256"],"retained_bytes_and_size")
def tokens(text):
    # Bounded lexical comparison for these two retained files, not a general Rust verifier.
    ts=re.findall(r'//[^\n]*|/\*[\s\S]*?\*/|b?"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*|[0-9][A-Za-z_0-9]*|::|->|=>|[^\s]',text)
    return [v for i,v in enumerate(ts) if not (v=="," and i+1<len(ts) and ts[i+1] in (")","]","}"))]
ok(sha(D/"PROVENANCE.json")=="936c05ccd484329cd514769727c8355654e67c1644b1672b94e3d71f4b2a9673","external_delivery_provenance")
p=read(D/"PROVENANCE.json");fmt=read(D/"FORMAT_RESULT.json")
ok(p["contract_commit"]=="0a2dfd1d422bca5501b059b6b3680118d16cd133" and p["product_parent"]=="2a361f8fb985e2243dab2fb352cadf44e91debff","frozen_contract_and_product_parent")
ok(set(str(x.relative_to(D)) for x in D.rglob("*") if x.is_file())==set(p["files"])|{"PROVENANCE.json"} and len(p["files"])+1==32,"complete_32_file_delivery")
for n,item in p["files"].items():check(D/n,item)
before=read(D/"BEFORE_MANIFEST.json.gz");prefmt=read(D/"PREFORMAT_SOURCES.json.gz")
preparation=read(D/"PREPARATION_INPUTS.json.gz");m=read(D/"SOURCE_MANIFEST.json.gz")
refs=read(OUT/"REFERENCE_INPUTS.json")
ok(preparation["contract"]==refs["contract"] and preparation["old_training"]==refs["old_training"]
   and preparation["old_lib"]==refs["old_lib"],"direct_Git_contract_and_old_product_bytes")
ok(sha_bytes(gzip.decompress(raw(D/"SOURCE_MANIFEST.json.gz")))==
   "c9229d3c4f075ace978cdd7bc495259716c146eedc56c69e8c4ea2caa3ead04b","actual_test_source_manifest_pin")
ok(len(m["files"])==306 and m["contract_commit"]==p["contract_commit"]
   and m["product_parent"]==p["product_parent"],"complete_306_test_source_registry")
for n,item in m["files"].items():
    file=BASE/n;bn=file.name
    if n.startswith("hepta-neuron/src/") and bn in prefmt:
        ok(sha_bytes(prefmt[bn].encode())==item["sha256"]==fmt["before_sha256"][bn],"exact_preformat_tested_bytes")
        ok(sha(file)==fmt["after_sha256"][bn],"exact_final_formatted_bytes")
    else:check(file,item)
changed_existing=[]
for n,item in before.items():
    if n in ("hepta-neuron/src/cell_head_training.rs","hepta-neuron/src/lib.rs"):
        changed_existing.append(n)
    else:check(BASE/n,item)
ok(set(m["files"])-set(before)=={"hepta-neuron/src/cell_training_data.rs","hepta-neuron/src/cell_training_data_tests.rs","justfile"},"only_expected_new_workspace_inputs")
for item in p["product_elements"]:check(BASE/item["path"].removeprefix("codex-rs/"),item)
ok(sum(x["added"]+x["removed"] for x in p["product_elements"])==349,"349_line_product_diff")
old_training=refs["old_training"];old_lib=refs["old_lib"]
new_training=raw(BASE/"hepta-neuron/src/cell_head_training.rs").decode()
new_lib=raw(BASE/"hepta-neuron/src/lib.rs").decode()
data_decl='#[path = "cell_training_data.rs"]\nmod data;\n'
exports='pub use data::CellTrainingDataJournalV1;\npub use data::CellTrainingDataProfileV1;\n'
lib_exports='pub use cell_head_training::CellTrainingDataJournalV1;\npub use cell_head_training::CellTrainingDataProfileV1;\n'
for text in (prefmt["cell_head_training.rs"],new_training):
    ok(text.replace(data_decl,"",1).replace(exports,"",1)==old_training,"training_only_new_module_and_exports")
ok(new_lib.replace(lib_exports,"",1)==old_lib and prefmt["lib.rs"]==new_lib,"lib_only_two_exports_exact")
for n in ("cell_training_data.rs","cell_training_data_tests.rs"):
    ok(tokens(prefmt[n])==tokens(raw(BASE/"hepta-neuron/src"/n).decode()),"new_files_format_only_lexical_comparison")
ok(fmt["exit_code"]==0 and fmt["source_drift_outside_changed_files"]==[]
   and p["source_drift"]==[] and not fmt["tests_rerun_after_fmt"] and not p["tests_rerun_after_fmt"],"format_scope_and_no_invented_retest")
critical=[]
for f in (OLD/"hepta-neuron/src").iterdir():
    n=f.name
    if n.startswith("cell_head_source_set_training") or n in {"cell_head_training_types.rs","cell_head_training_codec.rs",
      "cell_head_training_material.rs","cell_head_training_completion.rs","cell_head_training_storage.rs",
      "cell_head_training_frame_store.rs","cell_head_training_budget.rs","cell_head_training_learner_port.rs",
      "cell_head_training_compatibility_tests.rs","cell_head_training_tests.rs"}:
        ok(raw(f)==raw(BASE/"hepta-neuron/src"/n),"old_raw_strict_and_A4a_files_exact");critical.append(n)
ok(sha(BASE/"hepta-neuron/src/cell_head_training_frame_store.rs")==m["original_frame_store_sha256"]==
   "8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72","original_store_not_modified")

receipts={};manifests={}
expected={"data_round1":(101,None),"data_round2":(0,"3 passed; 0 failed; 0 ignored"),
 "raw_legacy_round1":(0,"1 passed; 0 failed; 0 ignored"),"raw_gates_round1":(0,"17 passed; 0 failed; 2 ignored")}
for name,(exitcode,summary) in expected.items():
    d=D/"evidence"/name;rc=read(d/"TEST_RESULT.json");receipts[name]=rc
    mb=gzip.decompress(raw(d/"SOURCE_MANIFEST.json.gz"));manifests[name]=json.loads(mb)
    ok(sha_bytes(mb)==rc["source_manifest_sha256"] and rc["source_changes"]==[],"four_actual_execution_source_pins")
    ok(rc["exit_code"]==exitcode and not rc["tests_rerun_after_fmt"],"actual_exit_codes_and_test_scope")
    stdout=raw(d/"TEST_STDOUT.txt").decode();stderr=raw(d/"TEST_STDERR.txt").decode()
    if summary:ok(summary in stdout,"actual_cargo_summary")
    else:ok(stdout=="" and "error[E0283]" in stderr and "Journal::binding_digest" in stderr,"original_compile_failure_preserved")
    ok(rc["command"][0:2]==["/home/qian-qi/.cargo/bin/just","test"],"scoped_just_execution")
base=manifests["data_round2"]
for name in ("raw_legacy_round1","raw_gates_round1"):ok(manifests[name]==base,"same_successful_test_sources")
one=manifests["data_round1"]
differences=[n for n in one["files"] if one["files"][n]!=base["files"][n]]
ok(differences==["hepta-neuron/src/cell_training_data_tests.rs"],"only_W_annotation_fixed_after_failed_build")
failed=gzip.decompress(raw(D/"evidence/data_round1/FAILED_TEST_SOURCE.rs.gz"))
ok(sha_bytes(failed)==one["files"][differences[0]]["sha256"],"failed_test_source_retained_exact")
ok(failed.decode().replace("Journal::binding_digest","Journal::<FileAnchorWitnessStore>::binding_digest")
   ==prefmt["cell_training_data_tests.rs"],"exact_test_only_compile_fix")
legacy=receipts["data_round2"]["legacy_fixture_files"]
ok(len(legacy)==8 and all(x["legacy_fixture_files"]==legacy for x in receipts.values()),"same_eight_original_raw_fixture_registry")
for n,item in legacy.items():check(FIXTURE/n,item)
ok("stage=admitted" in raw(D/"evidence/raw_legacy_round1/TEST_STDOUT.txt").decode()
   and "stage=completed" in raw(D/"evidence/raw_legacy_round1/TEST_STDOUT.txt").decode(),"actual_old_raw_admitted_and_completed_readback")
ok(p["new_temporal_credit_calls"]==0,"no_new_temporal_credit_execution")
for file,pin in SEEN.items():ok(hashlib.sha256(file.read_bytes()).hexdigest()==pin,"all_reviewed_artifacts_unchanged")
line_counts={x["path"]:x["lines"] for x in p["product_elements"]}
old_lib_lines=len(old_lib.splitlines());final_lib_lines=len(new_lib.splitlines())
ok((old_lib_lines,final_lib_lines)==(577,579),"existing_oversized_lib_two_export_exception")

report={"schema":"hepta.a4b.stage1.independent-review.v1","status":"PASS_FUNCTIONAL_WITH_DECLARED_LIMITS",
 "method":"Read-only retained source, fixed Git parent bytes, original test evidence and final-format comparison; no tests or fits rerun.",
 "contract_commit":p["contract_commit"],"product_parent":p["product_parent"],
 "delivery_git_tree":"d2de5ff242a04f8461f3bb3e581ac6797d90f493","published_stage1_commit":"af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225",
 "delivery_provenance_sha256":sha(D/"PROVENANCE.json"),
 "final_source_sha256":fmt["after_sha256"],"tested_source_sha256":fmt["before_sha256"],
 "test_source_registry_entries":306,"delivery_files":32,"baseline_files_checked":len(before),
 "critical_unchanged_files":critical,"original_frame_store_sha256":m["original_frame_store_sha256"],
 "original_raw_fixture_files":legacy,"test_result_sha256":{n:sha(D/"evidence"/n/"TEST_RESULT.json") for n in receipts},
 "actual_test_outcomes":{"data_round1":"compile error E0283; no tests executed","data_round2":"3 passed",
  "raw_legacy_round1":"1 passed","raw_gates_round1":"17 passed; 2 ignored"},
 "execution_wall_seconds":{n:x["wall_seconds"] for n,x in receipts.items()},
 "line_counts":line_counts,"product_diff_lines":349,
 "all_changed_Rust_files_at_most_500":False,
 "existing_lib_exception":{"old_lines":577,"final_lines":579,"added_exports":2,"new_business_logic":False,"literal_500_line_gate_closed":False},
 "new_Rust_files_at_most_500":True,"tests_rerun_after_format":False,"tests_rerun_by_reviewer":False,
 "new_data_test_binary_fixtures_archived":False,"new_temporal_credit_calls":0,
 "temporal_durable_attempt_closed_by_stage1":False,"RSI_claim":False,
 "all_reviewed_files_unchanged":True,"retained_files_hashed":len(SEEN),"checks":dict(C),
 "review_wall_seconds":time.perf_counter()-START,
 "limitations":["Purity/immutable-owner behavior is a trusted-profile contract, not Rust-enforced isolation of arbitrary implementations.",
 "Stage1 data tests compare real temporary files in the actual run, then remove them; their original binaries are not separately archived.",
 "Old raw fixtures are a separate retained A4a baseline generation; this stage cold-reads them but does not rerun the original writer export.",
 "The 17 raw test entries include process helpers; ignored probes are not counted as passed.",
 "Final formatting was not followed by tests; exact preformat sources and lexical/whole-file comparisons are retained.",
 "The existing lib.rs exceeds the literal frozen 500-line threshold; only two exports were added, without new business logic.",
 "Temporal material, live permit issuance/consumption, original A2 attempt persistence and typed cold completion require later stages."]}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
print(json.dumps({"status":report["status"],"result_sha256":hashlib.sha256((OUT/"REVIEW_RESULT.json").read_bytes()).hexdigest(),
 "source_entries":306,"delivery_files":32,"raw_fixtures":8,"legacy_lib_lines":final_lib_lines,"review_wall_seconds":report["review_wall_seconds"]}))
