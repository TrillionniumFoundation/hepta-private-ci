"""Verify the selected V5 public originals without a host connection.

This checks stored evidence, not a new scientific execution. Private process
receipts and setup records are intentionally not required. The historical
102-check private readback is distinct from this public verification.
"""
from __future__ import annotations
import argparse, hashlib, io, json, math, stat, statistics, zipfile
from pathlib import Path, PurePosixPath

EXPECTED_ARCHIVE_SHA256 = "69f55de51f04dc6bb2fd1efdc0f9a26f89e21c4c1bd9f5664d715765ba5f7900"
EXPECTED_ARCHIVE_BYTES = 108724
EXPECTED_PARENT_SHA256 = "d5d9a29ba38ce8ecda6dfdc0a98371f9dc496b7ed19cfd4cfe8a8b30fa11b4d5"
EXPECTED_BUNDLE_SHA256 = "4d583654756b94b379319b1e012a8278a2d1e11924831e7c6b952af51ee981ab"
EXPECTED_FEEDBACK_SHA256 = "8a4b7079a7075e6a89c6da577c862827231e41d4b23bb13781c634f06e2300c9"
EXPECTED_ORIGINALS = {
 "SUMMARY.json", "CHECKS.json", "SMALL_CASES.json", "LARGE_CASES.json",
 "GUARDS.json", "ROOT_FITS.json", "BOUNDARIES.json", "BENCHMARK.json",
 "SOURCE_BEFORE.json", "SOURCE_AFTER.json", "SOURCE_FREEZE.json",
 "PROTOCOL.json", "REMOTE_WRAPPER_RECEIPT.json", "SOURCE_INPUT.zip",
 "QUALIFY_STDOUT.txt", "QUALIFY_STDERR.txt",
}
def sha256(raw):
    return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def unique(pairs):
        output = {}
        for key, value in pairs:
            if key in output:
                raise ValueError("duplicate JSON object key")
            output[key] = value
        return output
    def reject_constant(value):
        raise ValueError("non-standard JSON numeric constant: " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
def read_archive(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names=archive.namelist()
        if len(names)!=len(set(names)): raise ValueError("duplicate ZIP members")
        if archive.testzip() is not None: raise ValueError("ZIP CRC verification failed")
        output={}
        for entry in archive.infolist():
            name=PurePosixPath(entry.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in entry.filename: raise ValueError("unsafe ZIP member path")
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16): raise ValueError("unexpected directory or symbolic link")
            if entry.file_size>4*1024*1024: raise ValueError("member exceeds scientific single-file cap")
            output[entry.filename]=archive.read(entry)
        return output
def verify(archive_path):
    checks=[]
    def check(name,condition,detail=None):
        checks.append({"name":name,"passed":bool(condition),"detail":detail})
    raw=archive_path.read_bytes()
    if len(raw)!=EXPECTED_ARCHIVE_BYTES or sha256(raw)!=EXPECTED_ARCHIVE_SHA256:
        raise ValueError("public ZIP differs from its fixed published identity")
    check("archive.fixed_identity",True)
    files=read_archive(raw)
    check("archive.exact_member_set",set(files)==EXPECTED_ORIGINALS|{"PUBLIC_MANIFEST.json"})
    manifest=parse(files["PUBLIC_MANIFEST.json"])
    rows=manifest["members"]; member_map={row["path"]:row for row in rows}
    check("manifest.unique_member_paths",len(rows)==len(member_map))
    check("manifest.exact_original_set",set(member_map)==EXPECTED_ORIGINALS)
    check("manifest.parent_identity",manifest["parent_original_results"]["sha256"]==EXPECTED_PARENT_SHA256 and manifest["parent_original_results"]["bytes"]==153316)
    check("manifest.bundle_identity",manifest["source_bundle_sha256"]==EXPECTED_BUNDLE_SHA256)
    check("manifest.setup_excluded",manifest["excluded_setup"] is True and not any(name.startswith("setup/") for name in files) and "OUTPUTS_MANIFEST.json" not in files)
    check("manifest.member_bytes",manifest["member_bytes"]==sum(row["bytes"] for row in rows))
    for name in sorted(member_map):
        row,data=member_map[name],files[name]
        check(name+".size",len(data)==row["bytes"])
        check(name+".sha256",sha256(data)==row["sha256"])
        check(name+".original_byte_declaration",row["parent_member"]==name and row["transformation"]=="none; original bytes preserved")
    source_bytes=files["SOURCE_INPUT.zip"]
    check("source.bundle_identity",len(source_bytes)==34266 and sha256(source_bytes)==EXPECTED_BUNDLE_SHA256)
    source_files=read_archive(source_bytes)
    source_hashes={name:sha256(data) for name,data in source_files.items()}
    freeze=parse(files["SOURCE_FREEZE.json"])["sha256"]
    check("source.ten_files",len(source_files)==10)
    check("source.nine_frozen_inputs",len(freeze)==9 and all(source_hashes[name]==value for name,value in freeze.items()))
    check("source.feedback_identity",freeze["forest_budget_feedback.py"]==EXPECTED_FEEDBACK_SHA256)
    check("source.freeze_exact_bytes",source_files["forest_budget_20270102/SOURCE_FREEZE.json"]==files["SOURCE_FREEZE.json"])
    check("source.protocol_exact_bytes",source_files["forest_budget_20270102/PROTOCOL.json"]==files["PROTOCOL.json"])
    summary=parse(files["SUMMARY.json"]); protocol=parse(files["PROTOCOL.json"]); wrapper=parse(files["REMOTE_WRAPPER_RECEIPT.json"])
    science_checks=parse(files["CHECKS.json"])
    small,large,guards=(parse(files[name]) for name in ("SMALL_CASES.json","LARGE_CASES.json","GUARDS.json"))
    roots=parse(files["ROOT_FITS.json"]); benchmarks=parse(files["BENCHMARK.json"]); boundaries=parse(files["BOUNDARIES.json"])
    check("schema.frozen_v5",summary["schema"]==protocol["schema"]=="hcsn_forest_shared_budget_frozen_v5")
    check("summary.passed",summary["status"]=="passed" and summary["error"] is None)
    check("wrapper.passed",wrapper["status"]=="passed" and wrapper["qualifier_exit_code"]==0)
    check("wrapper.one_scientific_invocation",wrapper["scientific_invocations"]==1)
    check("source.before_after",wrapper["source_before"]==wrapper["source_after"]==summary["source_sha256"]==parse(files["SOURCE_BEFORE.json"])==parse(files["SOURCE_AFTER.json"])==freeze)
    check("source.all_bundle_files_before_after",wrapper["all_bundle_files_before"]==wrapper["all_bundle_files_after"]==source_hashes)
    check("source.unchanged_flag",wrapper["source_unchanged"] is True)
    check("environment.exact_dependency_versions",wrapper["versions"]=={"numpy":"2.3.5","scipy":"1.17.0","mpmath":"1.3.0"})
    check("environment.python_patch_difference",wrapper["python"]=="3.12.14" and wrapper["local_reference_python"]=="3.12.16" and wrapper["python_patch_identical"] is False)
    check("environment.single_thread",wrapper["thread_environment"]=={"MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"})
    check("environment.nice",wrapper["nice"]==10)
    check("environment.limits",wrapper["limits"]=={"as_bytes":1073741824,"cpu_seconds":120,"python_alarm_seconds":165,"single_file_bytes":4194304,"wall_seconds":180})
    check("measurements.within_limits",wrapper["cpu_seconds"]<120 and wrapper["wall_seconds"]<180 and wrapper["peak_rss_kib"]*1024<1073741824)
    check("checks.count",summary["counts"]["assertions"]==len(science_checks)==2110)
    failed_rows=[]; inconsistent_rows=[]; recomputed_errors=[]
    for row in science_checks:
        actual,expected=row["actual"],row["expected"]
        relative=".rare." in row["name"] or ".tiny_control." in row["name"] or row["name"].endswith((".tiny_original_value",".tiny_incremental_cost"))
        if type(expected) in (bool,str) or expected is None: error=0.0 if actual==expected else 1.0
        else:
            denominator=abs(expected) if relative else 1+abs(expected)
            error=(0.0 if actual==0 else math.inf) if denominator==0 else abs(actual-expected)/denominator
        passed=error<=row["tolerance"]; encoded=error if math.isfinite(error) else "nonfinite"
        if row["error"]!=encoded or row["passed"]!=passed: inconsistent_rows.append(row["name"])
        if not passed: failed_rows.append(row["name"])
        recomputed_errors.append(error)
    check("checks.recomputed_errors_and_decisions",not inconsistent_rows,inconsistent_rows)
    check("checks.all_stored_comparisons_pass",not failed_rows,failed_rows)
    scaled_errors=[error for row,error in zip(science_checks,recomputed_errors) if row["tolerance"]==protocol["limits"]["scaled_tolerance"]]
    check("checks.maximum_scaled_error_class",max(scaled_errors,default=0)==summary["maximum_scaled_error"])
    for field,records,key in (("small",small,"small_cases"),("large",large,"large_cases"),("guards",guards,"guards")):
        check(field+".coverage",[row["id"] for row in records]==[row["id"] for row in protocol[key]])
        check(field+".count",len(records)==summary["completed"][field])
    check("guards.actual_rejections",all(row["exception"] in ("ValueError","ArithmeticError") and row["message"] for row in guards))
    check("root_fits.coverage",[row["case"] for row in roots]==protocol["root_fits"])
    check("root_fits.count",len(roots)==summary["completed"]["root_fits"]==3)
    check("boundaries.coverage",[row["kind"] for row in boundaries]==["hit","release"])
    check("benchmarks.count",len(benchmarks)==summary["completed"]["benchmarks"]==protocol["benchmark"]["paired_repeats"]==5)
    check("benchmarks.alternating_order",all(row["order"]==(["candidate","old_enumerator"] if i%2==0 else ["old_enumerator","candidate"]) for i,row in enumerate(benchmarks)))
    medians={name:statistics.median(row["seconds"][name] for row in benchmarks) for name in ("candidate","old_enumerator")}
    check("benchmarks.reported_medians",medians==summary["benchmark_medians"])
    check("large.path_sizes",[len(row["candidate"]["cells"]) for row in large]==[16,64,128])
    check("candidate.no_joint_materialization",all(row["candidate"]["counters"]["joint_rows_materialized"]==0 for row in small+large))
    check("reference.enumerations_count",summary["counts"]["independent_enumerations"]==len(small)==32)
    check("reference.transfers_count",summary["counts"]["independent_uncapped_transfers"]==len(large)==3)
    check("scope.no_training_or_episodes",summary["counts"]["training_updates"]==summary["counts"]["task_episodes"]==0)
    check("scope.no_model_calls",wrapper["model_calls"]==0)
    failed=[row for row in checks if not row["passed"]]
    return dict(schema="hcsn.v5.public-science-verification.v1",passed=not failed,
      archive_bytes=len(raw),archive_sha256=sha256(raw),public_members=len(files),preserved_scientific_originals=len(EXPECTED_ORIGINALS),
      verification_checks=len(checks),failed_verification_checks=failed,stored_scientific_comparisons_recomputed=len(science_checks),
      stored_scientific_comparisons_failed=len(failed_rows),maximum_scaled_error=summary["maximum_scaled_error"],
      maximum_recorded_error_all_tolerance_classes=max(recomputed_errors),counts=summary["counts"],completed=summary["completed"],
      benchmark_medians=medians,paired_benchmark_median_ratio=medians["old_enumerator"]/medians["candidate"],
      scope="Local integrity and stored-comparison verification only; no science rerun or remote terminal lookup.",
      private_parent_limit="The private parent digest binds the declared source archive; byte-subset equality and the original 102-check terminal readback require the retained private originals.",
      checks=checks)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path,help="Path to PUBLIC_SCIENCE.zip")
    parser.add_argument("--output",type=Path,help="Write verification JSON to this new file")
    args=parser.parse_args(); result=verify(args.archive)
    text=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.output:
        with args.output.open("x",encoding="utf-8") as handle: handle.write(text)
    print(json.dumps({key:value for key,value in result.items() if key!="checks"},ensure_ascii=False,indent=2))
    return 0 if result["passed"] else 1
if __name__=="__main__":
    raise SystemExit(main())
