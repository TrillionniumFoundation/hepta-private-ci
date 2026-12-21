"""Independent read-only review of retained raw learner-port compatibility evidence."""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,re,time
OLD=Path("/home/qian-qi/hepta-seven-cell-4f93-a4a-baseline")
NEW=Path("/home/qian-qi/hepta-seven-cell-4f93-a4a-new")
D=NEW/"delivery"
OUT=Path("/home/qian-qi/hepta-seven-cell-4f93-a4a-independent-review-v1")
C=Counter();START=time.perf_counter()
def ok(v,k):
    if not v:raise AssertionError(k)
    C[k]+=1
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    p=Path(p);b=p.read_bytes()
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def pinned(p,item):
    b=Path(p).read_bytes();ok(len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"],"retained_file_identity")
def inventory(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob("*") if f.is_file()}
before=inventory(D);fixture_before=inventory(OLD/"legacy_bytes_v1")
ok(sha(D/"PROVENANCE.json")=="56055bc383d9fa53ff6aa88819331b6c9c0ea66101f68b1701fe3ce93caf985a","external_provenance_pin")
prov=read(D/"PROVENANCE.json");fmt=read(D/"FORMAT_RESULT.json")
for n,item in prov["files"].items():pinned(D/n,item)
ok(set(before)==set(prov["files"])|{"PROVENANCE.json"} and len(before)==31,"complete_31_file_delivery")
manifests=[]
for root,n,pin in ((OLD,"SOURCE_MANIFEST_BASELINE.json.gz","c4ff57227c659a5f486de0c2356b3f362bc2abd639bbf003a642d1ca8d74873c"),
                   (NEW,"SOURCE_MANIFEST_NEW.json.gz","7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9")):
    raw=gzip.decompress((D/n).read_bytes());m=json.loads(raw);manifests.append(m)
    ok(hashlib.sha256(raw).hexdigest()==pin,"tested_source_manifest_pin")
    ok(m["product_head"]==prov["product_ref"]=="83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a","fixed_product_head")
    ok(len(m["product_files"])==233,"product_input_count")
    for path,item in m["files"].items():
        q=root/path;ok(q.resolve().is_relative_to(root),"source_path_scope")
        bn=q.name
        if root==NEW and path.startswith("hepta-neuron/src/") and bn in fmt["after_sha256"]:
            ok(item["sha256"]==fmt["before_sha256"][bn] and sha(q)==fmt["after_sha256"][bn],"tested_and_formatted_pin")
        else:pinned(q,item)
old,new=manifests
ok(old["product_files"]==new["product_files"],"same_product_origin_registry")
allowed_baseline={"hepta-neuron/src/cell_head_training_tests.rs"}
allowed_new=allowed_baseline|{"hepta-neuron/src/cell_head_training.rs"}
for m,root,allowed in ((old,OLD,allowed_baseline),(new,NEW,allowed_new)):
    deviations=set()
    for item in m["product_files"]:
        path=item["workspace_path"]
        if sha(root/path)!=item["sha256"]:deviations.add(path)
    ok(deviations==allowed,"only_declared_existing_product_changes")
for item in prov["product_elements"]:
    p=NEW/item["path"].removeprefix("codex-rs/")
    pinned(p,item)
critical=[]
for p in (OLD/"hepta-neuron/src").iterdir():
    n=p.name
    if n.startswith("cell_head_source_set_training") or n in {
      "cell_head_training_types.rs","cell_head_training_budget.rs","cell_head_training_codec.rs",
      "cell_head_training_completion.rs","cell_head_training_frame_store.rs",
      "cell_head_training_material.rs","cell_head_training_storage.rs"}:
        ok(p.read_bytes()==(NEW/"hepta-neuron/src"/n).read_bytes(),"critical_profile_bytes_equal")
        critical.append(n)
oldtext=(OLD/"hepta-neuron/src/cell_head_training.rs").read_text()
newtext=(NEW/"hepta-neuron/src/cell_head_training.rs").read_text()
ok(re.findall(r"pub fn [\s\S]*?\{",oldtext)==re.findall(r"pub fn [\s\S]*?\{",newtext),"public_function_signatures_equal")
ok(re.findall(r"pub struct [\s\S]*?\n\}",oldtext)==re.findall(r"pub struct [\s\S]*?\n\}",newtext),"public_struct_definitions_equal")

receipts={}
for label,expected_pin,expected_text in (
 ("baseline_export_round1","c4ff57227c659a5f486de0c2356b3f362bc2abd639bbf003a642d1ca8d74873c","1 passed; 0 failed; 0 ignored"),
 ("new_legacy_read_round1","7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9","1 passed; 0 failed; 0 ignored"),
 ("new_raw_gates_round1","7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9","17 passed; 0 failed; 2 ignored")):
    r=read(D/"evidence"/label/"TEST_RESULT.json");receipts[label]=r
    ok(r["source_manifest_sha256"]==expected_pin and r["source_changes"]==[] and r["exit_code"]==0,"three_original_runs_pass")
    ok(expected_text in (D/"evidence"/label/"TEST_STDOUT.txt").read_text(),"actual_cargo_result")
    ok(r["legacy_fixture_files"]==prov["legacy_fixture_files"],"same_eight_fixture_registry")
ok(len(prov["legacy_fixture_files"])==8,"eight_fixture_files")
for n,item in prov["legacy_fixture_files"].items():
    pinned(OLD/"legacy_bytes_v1"/n,item);pinned(D/"legacy_bytes_v1"/n,item)
export=(D/"evidence/baseline_export_round1/TEST_STDOUT.txt").read_text()
cold=(D/"evidence/new_legacy_read_round1/TEST_STDOUT.txt").read_text()
ok("fit_attempted: true" in export and "RAW_ORIGINAL_FIT" in export,"actual_original_fitter_receipt")
ok("RAW_ORIGINAL_FIT" not in cold and "stage=admitted" in cold and "stage=completed" in cold,"new_cold_read_is_history_only")
ok(not fmt["tests_rerun_after_fmt"] and not prov["tests_rerun_after_fmt"],"no_invented_postformat_tests")
ok(fmt["source_drift_outside_changed_files"]==[] and fmt["exit_code"]==0,"bounded_successful_format")
same=[n for n in fmt["before_sha256"] if fmt["before_sha256"][n]==fmt["after_sha256"][n]]
ok(set(same)=={"cell_head_training.rs","cell_head_training_tests.rs","cell_head_training_learner_port.rs"},"three_runtime_related_files_byte_identical_to_tested")
ok(prov["A2_durable_supported"] is False,"no_A2_durable_claim")
ok(inventory(D)==before and inventory(OLD/"legacy_bytes_v1")==fixture_before,"delivery_and_original_fixture_unchanged")
report={"schema":"hepta.raw-profile-port.independent-review.v1","status":"PASS_SCOPED_REVIEW",
 "method":"read-only old/new source comparison and retained exact-byte compatibility evidence review; no test rerun",
 "product_ref":prov["product_ref"],"product_inputs_checked_per_workspace":233,
 "source_manifest_entries":{"baseline":len(old["files"]),"new":len(new["files"])},
 "external_provenance_sha256":sha(D/"PROVENANCE.json"),
 "source_manifest_sha256":{"baseline":"c4ff57227c659a5f486de0c2356b3f362bc2abd639bbf003a642d1ca8d74873c",
                          "new":"7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9"},
 "reviewed_test_result_pins":{k:sha(D/"evidence"/k/"TEST_RESULT.json") for k in receipts},
 "final_source_sha256":fmt["after_sha256"],"critical_profile_files_unchanged":critical,
 "legacy_fixture_files":prov["legacy_fixture_files"],"three_byte_identical_after_format":same,
 "test_counts":{"baseline_export":1,"new_cold_read":1,"new_live_gates_passed":17,"new_live_gates_ignored":2},
 "A2_durable_supported":False,"public_function_signatures_equal":True,"public_struct_definitions_equal":True,
 "tests_rerun_by_reviewer":False,"tests_rerun_after_fmt":False,"checks":dict(C),
 "delivery_and_original_fixture_unchanged":True,"review_wall_seconds":time.perf_counter()-START,
 "limitations":["Only the existing concrete ridge raw-action learner implements the private port.",
 "Cold-read compatibility is historical readback, not permission renewal or a resumed numerical attempt.",
 "Existing live gates exercise the new delegations separately from the cold-read probe.",
 "FixtureAuthority is controlled policy with real CellOwner history, not production Memory authorization.",
 "Product origin file registry is checked as retained; not all 233 files re-fetched independently from GitHub."]}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps({"status":report["status"],"legacy_files":8,"delivery_files":31,
 "source_entries":report["source_manifest_entries"],"result_sha256":sha(OUT/"REVIEW_RESULT.json"),
 "review_wall_seconds":report["review_wall_seconds"]}))
