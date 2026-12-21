"""Read-only retained A3 provenance checks; does not compile, test, or change source."""
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,time
BASE=Path("/home/qian-qi/hepta-seven-cell-4f93-a3")
D=BASE/"delivery"
OUT=Path("/home/qian-qi/hepta-seven-cell-4f93-a3-independent-review-v1")
C=Counter();START=time.perf_counter()
def ok(v,label):
    if not v:raise AssertionError(label)
    C[label]+=1
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def pinned(p,expected):
    b=Path(p).read_bytes()
    ok(len(b)==expected["bytes"] and hashlib.sha256(b).hexdigest()==expected["sha256"],"file_identity")
def inventory(p):return {str(x.relative_to(p)):sha(x) for x in p.rglob("*") if x.is_file()}
before=inventory(D)
ok(sha(D/"PROVENANCE.json")=="906d4d9d1d0d11dff06687d791236679dfdb548b90ed54fe4bc26d3cf42d6e27","external_provenance")
ok(sha(D/"FORMAT_RESULT.json")=="63cd4dddcbba0cb5cde937af1496b5848052f4611c27f495317249b4b7f6d250","external_format")
prov=read(D/"PROVENANCE.json");fmt=read(D/"FORMAT_RESULT.json")
for n,item in prov["files"].items():pinned(D/n,item)
ok(set(before)==set(prov["files"])|{"PROVENANCE.json"},"complete_delivery_registry")
source_bytes=gzip.decompress((D/"SOURCE_MANIFEST.json.gz").read_bytes())
source=json.loads(source_bytes)
sourcepin=hashlib.sha256(source_bytes).hexdigest()
ok(sourcepin==prov["source_manifest_sha256"]=="74e4346bc21f18884e2b567266c63cfdc096d4800025d28648feb87ea756a7d5","tested_input_manifest")
ok(source["product_head"]==prov["product_head"]=="83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a","product_head")
ok(len(source["product_files"])==prov["product_files"]==285,"product_file_count")
for item in source["product_files"]:
    p=BASE/item["workspace_path"];ok(p.resolve().is_relative_to(BASE),"product_path_scope");pinned(p,item)
    ok(source["files"][item["workspace_path"]]=={"sha256":item["sha256"],"bytes":item["bytes"]},"product_manifest_binding")
formatted=set()
for n,item in source["files"].items():
    p=BASE/n;ok(p.resolve().is_relative_to(BASE),"source_path_scope")
    if n.startswith("admission/") and n.endswith(".rs"):
        bn=Path(n).name;formatted.add(bn)
        ok(item["sha256"]==fmt["before_sha256"][bn],"tested_preformat_pin")
        ok(sha(p)==fmt["after_sha256"][bn]==sha(D/bn),"final_formatted_source_pin")
    else:pinned(p,item)
ok(formatted==set(fmt["before_sha256"])==set(fmt["after_sha256"]),"four_formatted_sources")
ok(fmt["command"]==["just","fmt"] and fmt["exit_code"]==0 and not fmt["source_drift_outside_admission"],"bounded_format_record")
ok(prov["tests_rerun_after_fmt"] is False and fmt["tests_rerun_after_fmt"] is False,"honest_no_postformat_test_claim")
a2=read(D/"A2_SOURCES.json");a2root=Path(a2["source_directory"])
for n,item in a2["files"].items():pinned(BASE/n,item);pinned(a2root/n,item)
ok(len([n for n in a2["files"] if n.endswith(".rs")])==8,"eight_unchanged_A2_Rust_files")
r1=read(D/"evidence/round1/TEST_RESULT.json");r2=read(D/"evidence/round2/TEST_RESULT.json")
ok(r1["exit_code"]==101 and r2["exit_code"]==0,"recorded_attempt_exit_codes")
ok(r2["source_manifest_sha256"]==sourcepin and r2["source_changes"]==[],"round2_test_source_identity")
ok(r1["cargo_lock_sha256"]==r2["cargo_lock_sha256"]==sha(D/"Cargo.lock"),"same_dependency_lock")
r1source=gzip.decompress((D/"evidence/round1/SOURCE_MANIFEST.json.gz").read_bytes())
ok(hashlib.sha256(r1source).hexdigest()==r1["source_manifest_sha256"],"failed_attempt_manifest_retained")
ok("attempting to make an HTTP request, but --offline was specified" in (D/"evidence/round1/TEST_STDERR.txt").read_text(),"round1_dependency_cache_reason")
stdout=(D/"evidence/round2/TEST_STDOUT.txt").read_text()
ok("test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" in stdout,"actual_three_test_receipt")
for tag in ("ARTIFACT_PUBLISHED base","ARTIFACT_PUBLISHED adapter","ARTIFACT_PUBLISHED head",
            "PAYLOAD_READ_BACK","BUNDLE_APPENDED","ADMITTED_SOURCE","ADMITTED_CREDIT_ATTEMPT","ARTIFACT_OWNER_REOPENED"):
    ok(tag in stdout,"actual_product_sequence_receipt")
ok(inventory(D)==before,"delivery_unchanged_after_read")
report={"schema":"hepta.source-admission-independent-review.v1","status":"PASS_SCOPED_REVIEW",
        "method":"read-only source review plus retained provenance verification; no new test execution",
        "product_head":source["product_head"],"retained_product_files_checked":285,
        "retained_A2_Rust_files_checked":8,"retained_harness_manifest_entries":len(source["files"]),
        "delivery_files":len(before),"tested_source_manifest_sha256":sourcepin,
        "format_result_sha256":sha(D/"FORMAT_RESULT.json"),"final_source_sha256":fmt["after_sha256"],
        "provenance_sha256":sha(D/"PROVENANCE.json"),
        "reviewed_actual_test_result_sha256":sha(D/"evidence/round2/TEST_RESULT.json"),
        "tests_rerun_by_reviewer":False,"tests_rerun_after_format":False,"checks":dict(C),
        "round1_exit_code":r1["exit_code"],"round2_exit_code":r2["exit_code"],
        "delivery_unchanged":True,"review_wall_seconds":time.perf_counter()-START,
        "scope":"current admitted bundle plus actual loaded head bytes association to A2 in bounded local consume",
        "not_closed":["real encoder/shared-base semantic admission","training-row and CellPartitionOwner frontier admission",
          "durable A2 attempt","bundle owner crash recovery","distributed current-to-adoption transaction",
          "candidate publication and selection/adoption","new-run consumption","learning efficacy or RSI"],
        "limitations":["Retained 285 source files checked against fixed manifest; not independently re-fetched all from GitHub.",
          "Actual scoped test receipt is before final rustfmt; final source separately read.",
          "Existing A2 test suites were not rerun and are not recounted as new A3 coverage."]}
with (OUT/"REVIEW_RESULT.json").open("x") as f:json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
print(json.dumps({"status":report["status"],"checked_product":285,"checked_A2_Rust":8,
                  "manifest_entries":len(source["files"]),"delivery_files":len(before),
                  "result_sha256":sha(OUT/"REVIEW_RESULT.json"),"wall_seconds":report["review_wall_seconds"]}))
