"""Independent source/retained-file review of the bounded A4b durable path.
No Rust tests, learner, credit routine, fit, native kernels, or model updates are run.
Only this review directory receives new files.
"""
from pathlib import Path
from collections import Counter
import difflib,gzip,hashlib,json,re,time,tarfile,io
OUT=Path(__file__).resolve().parent
START=time.perf_counter();SEEN={};COUNTS=Counter()
def ok(v,k):
    if not v:raise AssertionError(k)
    COUNTS[k]+=1
def digest(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw(path):
    p=Path(path);b=p.read_bytes();h=digest(b)
    if p in SEEN:ok(SEEN[p]==h,"same_bytes_on_repeated_read")
    else:SEEN[p]=h
    return b
def read(path):
    p=Path(path);b=raw(p)
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def checked(path,item):
    b=raw(path)
    ok(digest(b)==item["sha256"] and len(b)==item["bytes"],"retained_exact_bytes")
    if "git_blob" in item:ok(blob(b)==item["git_blob"],"retained_Git_blob")
    return b
refs=read(OUT/"REFERENCE_INPUTS.json")
BASE=Path(refs["base"]);D=Path(refs["delivery"]);PREV=Path(refs["previous_base"])
ok(digest(raw(D/"PROVENANCE.json"))==refs["provenance_sha256"],"fixed_delivery_provenance")
p=read(D/"PROVENANCE.json")
ok(p["contract_commit"]==refs["contract_commit"] and p["parent_commit"]==refs["parent_commit"] and p["parent_temporal_tree"]==refs["parent_temporal_tree"],"fixed_contract_and_parent")
ok(set(p["files"])|{"PROVENANCE.json"}=={str(q.relative_to(D)) for q in D.rglob("*") if q.is_file()} and len(p["files"])+1==45,"complete_45_file_delivery")
for n,v in p["files"].items():checked(D/n,v)
fmt=read(D/"FORMAT_RESULT.json");pre=read(D/"PREFORMAT_SOURCES.json.gz");parents=read(D/"PARENT_SOURCES.json.gz")
initial=read(D/"PREPARE_INPUTS.json.gz")["files"];r2=read(D/"REVISION2_INPUTS.json.gz");r3=read(D/"REVISION3_INPUTS.json.gz")
oldp=read(PREV/"delivery_stage2b_completion/PROVENANCE.json")
oldm=read(PREV/"delivery_stage2b_completion/SOURCE_MANIFEST.json.gz")
ok(digest(raw(PREV/"delivery_stage2b_completion/PROVENANCE.json"))==refs["previous_provenance_sha256"],"previous_completion_delivery_unchanged")
ok(len(parents)==11 and set(parents)=={q.name for q in (PREV/"temporal").iterdir() if q.is_file()},"eleven_exact_parent_sources")
for n,t in parents.items():ok(raw(PREV/"temporal"/n)==t.encode(),"actual_parent_source_bytes")
for n in oldm["files"]:
    if n!="temporal/lib.rs":ok(raw(BASE/n)==raw(PREV/n),"unchanged_316_previous_product_A2_A3_and_material_inputs")
ok(set(r2)=={"training_wire.rs","training_fixture.rs"},"exact_two_compile_corrections")
ok(r2["training_wire.rs"]["after"]==r2["training_wire.rs"]["before"].replace("let b = o.budget;","let b = &o.budget;",1),"budget_codec_borrow_only")
old_call='fixture.operation(), id(&format!("controlled.typed.{name}")), budget, NOW)'
new_call='fixture.operation(), id(&format!("controlled.typed.{name}")), budget.clone(), NOW)'
ok(r2["training_fixture.rs"]["after"]==r2["training_fixture.rs"]["before"].replace(old_call,new_call,1),"fixture_budget_clone_only")
v1=dict(initial);v2=dict(v1)
for n,x in r2.items():
    ok(v1[n]==x["before"],"compile_failure_original_source_preserved")
    v2[n]=x["after"]
ok(v2["lib.rs"]==r3["old_lib"] and r3["new_lib"]==r3["old_lib"]+"\n#[cfg(test)]\nmod training_cold_tests;\n","cold_probe_only_lib_registration")
v3=dict(v2);v3.update({"lib.rs":r3["new_lib"],"training_cold_tests.rs":r3["cold"]})
ok(v3==pre and set(pre)==set(fmt["before_sha256"])==set(fmt["after_sha256"]) and len(pre)==10,"all_ten_preformat_sources_reconstructed")
phases={};phase_sources={}
for label,source,count in [("durable_round1",v1,325),("durable_round2",v2,325),("cold_round1",v3,326)]:
    mb=gzip.decompress(raw(D/("evidence/"+label+"/SOURCE_MANIFEST.json.gz")));m=json.loads(mb)
    ok(digest(mb)==refs["phase_source_pins"][label] and len(m["files"])==count,"exact_phase_source_manifest")
    ok(mb==raw(BASE/("evidence/"+label+"/SOURCE_MANIFEST.json")),"archived_manifest_same_as_original")
    for n,it in m["files"].items():
        name=n.removeprefix("temporal/")
        b=source[name].encode() if n.startswith("temporal/") and name in source else raw(BASE/n)
        ok(digest(b)==it["sha256"] and len(b)==it["bytes"],"whole_actual_test_input_snapshot")
    phase_sources[label]=m
    for fn in ("TEST_RESULT.json","TEST_STDOUT.txt","TEST_STDERR.txt"):
        ok(raw(D/("evidence/"+label+"/"+fn))==raw(BASE/("evidence/"+label+"/"+fn)),"unaltered_original_execution_logs")
    phases[label]=read(D/("evidence/"+label+"/TEST_RESULT.json"))
ok(read(D/"SOURCE_MANIFEST.json.gz")==phase_sources["cold_round1"],"global_test_snapshot_is_cold_snapshot")
finalm=read(D/"FINAL_SOURCE_MANIFEST.json.gz")
ok(len(finalm["files"])==326 and finalm["tested_as_this_whole_snapshot"] is False,"final_snapshot_not_mislabelled_as_tested")
for n,v in finalm["files"].items():checked(BASE/n,v)
ok(set(finalm["files"])==set(phase_sources["cold_round1"]["files"]),"final_same_326_source_paths")
final={};diff_added=diff_removed=0;max_lines=0
for e in p["code_elements"]:
    n=e["path"];b=checked(BASE/"temporal"/n,e);t=b.decode();final[n]=t
    ok(blob(b)==e["sha"] and digest(b)==refs["final_readback_pins"][n],"final_readback_and_Git_object_pin")
    ok(digest(pre[n].encode())==fmt["before_sha256"][n]==refs["preformat_readback_pins"][n] and digest(b)==fmt["after_sha256"][n],"actual_tested_and_formatted_byte_pins")
    diff=list(difflib.unified_diff(parents.get(n,"").splitlines(True),t.splitlines(True),fromfile="a/temporal/"+n,tofile="b/temporal/"+n))
    added=sum(x.startswith("+") and not x.startswith("+++") for x in diff);removed=sum(x.startswith("-") and not x.startswith("---") for x in diff)
    ok(added==e["added"] and removed==e["removed"] and len(t.splitlines())==e["lines"],"exact_final_source_diff_counts")
    diff_added+=added;diff_removed+=removed;max_lines=max(max_lines,e["lines"])
ok(diff_added==1405 and diff_removed==0 and max_lines==257,"bounded_new_source_diff")
ok(fmt["exit_code"]==0 and fmt["source_drift"]==p["source_drift"]==[] and not fmt["tests_rerun_after_fmt"] and not p["tests_rerun_after_fmt"],"format_receipt_and_no_retest_claim")
ok(final["training_run.rs"]==refs["github_training_run_text"] and blob(final["training_run.rs"].encode())==refs["github_training_run_blob"],"directly_fetched_fixed_Git_run_source")
for label,exit_code in [("durable_round1",101),("durable_round2",0),("cold_round1",0)]:
    q=phases[label]
    ok(q["exit_code"]==exit_code and q["source_changes"]==[] and q["tests_rerun_after_fmt"] is False,"original_phase_exit_and_no_drift")
    ok(q["source_manifest_sha256"]==refs["phase_source_pins"][label],"actual_execution_bound_to_exact_source")
    ok(digest(raw(D/("evidence/"+label+"/TEST_RESULT.json")))==refs["phase_result_pins"][label],"independently_read_execution_result_pin")
    ok(q["command"][:3]==["/home/qian-qi/.cargo/bin/just","test","-p"] and q["cwd"]==str(BASE),"actual_scoped_command")
    ok(len(q["legacy_fixture_files"])==8,"old_raw_fixtures_only_not_a_new_compatibility_test")
    for n,pin in q["legacy_fixture_files"].items():checked(Path(refs["legacy_fixture_root"])/n,pin)
    ok(q["wall_seconds"]>=0 and q["child_user_seconds"]>=0 and q["child_system_seconds"]>=0,"finite_reported_scope_costs")
failed=raw(D/"evidence/durable_round1/TEST_STDERR.txt").decode()
live=raw(D/"evidence/durable_round2/TEST_STDOUT.txt").decode()
cold=raw(D/"evidence/cold_round1/TEST_STDOUT.txt").decode()
ok(not raw(D/"evidence/durable_round1/TEST_STDOUT.txt") and "error[E0507]" in failed and "error[E0382]" in failed and phases["durable_round1"]["retained_files"]==0,"compile_failure_not_counted_as_execution")
ok("test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 7 filtered out;" in live,"six_live_tests_with_seven_other_tests_filtered")
ok("test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 13 filtered out;" in cold,"one_separate_cold_test_with_live_tests_filtered")
ok(phases["durable_round2"]["retained_files"]==404 and phases["durable_round2"]["retained_manifest_sha256"]==refs["retained_manifest_sha256"],"live_retained_manifest_matches")
ok(phases["cold_round1"]["retained_files"]==0 and phases["cold_round1"]["retained_input_files"]==404 and phases["cold_round1"]["retained_input_changes"]==[] and phases["cold_round1"]["retained_input_manifest_sha256"]==refs["retained_manifest_sha256"],"cold_uses_original_404_files_without_new_retained_cases")
cold_rows=re.findall(r"^COLD_ORIGINAL_READ case=(\S+) frames=(\d) original_calls=(Some\(1\)|None) new_credit_calls=(\d)$",cold,re.M)
ok(len(cold_rows)==9 and len({x[0] for x in cold_rows})==9,"nine_distinct_cold_readback_rows")
ok(sum(x[2]=="Some(1)" for x in cold_rows)==4 and all(x[3]=="0" for x in cold_rows),"four_historical_calls_and_zero_new_credit_in_cold_path")
publication_counts=Counter(re.findall(r"^ARTIFACT_PUBLISHED (base|adapter|head) ",live,re.M))
ok(dict(publication_counts)=={"base":9,"adapter":9,"head":9},"three_actual_artifact_publications_per_case")
ok(len(re.findall(r"^BUNDLE_APPENDED ",live,re.M))==9 and len(re.findall(r"^DURABLE_COMPLETED ",live,re.M))==3 and len(re.findall(r"^RETAINED ",live,re.M))==18,"actual_bundle_and_retained_case_counts")
cold_source=final["training_cold_tests.rs"]
for token in ("Fixture::","ControlledQualificationAuthority::","ScalarCreditUpdatePortV1::",".propose(",".admit(","with_admitted_scalar_credit_v1("):
    ok(token not in cold_source,"cold_probe_has_no_live_source_or_learner_entry")
ok(raw(BASE/"Cargo.lock")==raw(PREV/"Cargo.lock")==raw(D/"Cargo.lock") and raw(BASE/"Cargo.toml")==raw(PREV/"Cargo.toml")==raw(D/"Workspace.toml") and raw(BASE/"justfile")==raw(PREV/"justfile")==raw(D/"justfile"),"same_isolated_lock_workspace_and_just_recipe")
toolchain=read(D/"TOOLCHAIN.json")
ok(toolchain["rustc"].startswith("rustc 1.100.0 ") and toolchain["cargo"].startswith("cargo 1.100.0 ") and "cargo test --offline --locked {{args}}" in raw(D/"justfile").decode(),"scoped_Rust_1_100_cargo_test_not_original_Rust_1_96_nextest")
R=BASE/"evidence/durable_round2/retained"
rm_path=BASE/"evidence/durable_round2/RETAINED_MANIFEST.json"
rm=read(rm_path);crm=read(BASE/"evidence/cold_round1/INPUT_RETAINED_MANIFEST.json")
ok(digest(raw(rm_path))==refs["retained_manifest_sha256"] and crm==rm,"exact_live_and_cold_404_manifest")
ok(len(rm["files"])==404 and set(rm["files"])=={str(p.relative_to(R)) for p in R.rglob("*") if p.is_file()},"complete_404_retained_file_set")
for n,item in rm["files"].items():checked(R/n,item)
expected={"candidate":(2,"Candidate"),"no-update":(2,"NoUpdate"),"credit-error":(2,"InvalidInput"),
"completion-ack":(2,"Candidate"),"precheck-source":(1,None),"precheck-model":(1,None),
"precheck-current":(1,None),"admission-ack":(1,None),"cold-empty":(0,None)}
ok({p.name for p in R.iterdir() if p.is_dir()}==set(expected),"exact_nine_controlled_cases")
def frames(b):
    ok(len(b)>=40 and b[:8]==b"HPTXFR01","original_extension_profile_header")
    off=40;out=[]
    while off<len(b):
        ok(off+4<=len(b),"frame_length_present")
        n=int.from_bytes(b[off:off+4],"big");end=off+4+n
        ok(n<=1048576 and end+32<=len(b),"bounded_complete_retained_frame")
        out.append(b[off+4:end]);off=end+32
    ok(off==len(b) and len(out)<=2,"exact_bounded_two_frame_layout")
    return out
case_results={};snapshot_count=0;historical_calls=0
for name,(nframes,outcome) in expected.items():
    c=R/name;mraw=raw(c/"frozen-material.json");m=json.loads(mraw)
    ok(m[0]=="hepta.scalar-credit.material.v1" and m[1][0][0]=="controlled.typed."+name,"frozen_material_case_identity")
    heads=list((c/"source-artifacts/payloads").glob("head-*.bin"))
    ok(len(heads)==1 and raw(heads[0])==bytes(m[3]) and bytes(m[3]).startswith(b"HEPTACH1"),"actual_published_source_head_equals_frozen_payload")
    rootj=raw(c/"training");rootw=raw(c/"training-witness");rf=frames(rootj)
    ok(len(rf)==nframes and len(rootw)==112*(nframes+1),"root_original_journal_and_witness_frame_counts")
    observed=None;root_completion=None
    if nframes:
        a=json.loads(rf[0]);ok(a["domain"]=="hepta.scalar-credit.admission.v1" and bytes(a["material"])==mraw,"admission_full_original_material_bytes")
        sa=a["source_use"];ma=a["model_update"]
        ok(sa[:3]==["controlled.rows.owner","controlled.rows.permission",1] and ma[:3]==["controlled.model.owner","controlled.model.permission",1],"original_distinct_owner_authorizations")
        ok(sa[3][0]==m[1][1][2] and ma[3][0]==m[2][0][6] and sa[3][2]==ma[3][2]==a["use_digest"],"authority_use_and_distinct_frontier_binding")
        policy=read(c/"controlled-authority-policy.json")
        ok(policy["use_digest"]==a["use_digest"] and policy["expires_at"]==10000,"retained_actual_controlled_policy_for_complete_use")
    if nframes==2:
        t=json.loads(rf[1]);root_completion=t
        ok(t["domain"]=="hepta.scalar-credit.completion.v1" and t["request"]==m[1] and t["credit_calls"]==1,"original_attempt_request_and_one_actual_credit")
        actual=list(t["outcome"])[0] if isinstance(t["outcome"],dict) else t["outcome"]
        ok(actual==outcome,"exact_original_learner_outcome")
        nanos=t["elapsed_nanos"][0]*(1<<64)+t["elapsed_nanos"][1]
        ok(0<=nanos and nanos//1000<=m[1][2][5],"original_elapsed_within_declared_budget")
        if outcome=="Candidate":
            ok(t["candidate_payload"] is not None and t["credit"][1]==4194304 and t["credit_error"] is None and t["head_error"] is None,"candidate_original_payload_and_credit")
        elif outcome=="NoUpdate":
            ok(t["candidate_payload"] is None and t["credit"][1]==0 and t["credit_error"] is None and t["head_error"] is None,"no_update_not_candidate")
        else:
            ok(t["candidate_payload"] is None and t["credit"] is None and t["credit_error"]==[7,None] and t["head_error"] is None,"original_FutureFeedback_error_not_head_error")
        historical_calls+=t["credit_calls"]
    snapshots=[]
    for s in sorted(p for p in c.iterdir() if p.is_dir() and (p/"ARCHIVE.json").is_file()):
        ar=read(s/"ARCHIVE.json");sj=raw(s/"training");sw=raw(s/"training-witness");sf=frames(sj)
        ok(len(sf)==ar["frames"] and ar["recovery_issues_no_permission"] is True,"archive_matches_original_frame_count")
        ok(sj==rootj[:len(sj)] and sw==rootw[:len(sw)],"saved_admission_is_original_completion_prefix")
        if sf:
            ok(raw(s/"admission.json")==sf[0] and raw(s/"material.json")==mraw,"snapshot_canonical_admission_and_material_bytes")
        if len(sf)==2:
            st=json.loads(sf[1]);ok(raw(s/"completion.json")==sf[1] and st==root_completion and ar["historical_credit_calls"]==1,"snapshot_exact_original_completion")
            if st["candidate_payload"] is not None:ok(raw(s/"candidate.bin")==bytes(st["candidate_payload"]),"snapshot_exact_original_candidate_bytes")
            else:ok(not(s/"candidate.bin").exists(),"no_invented_candidate_payload")
        else:ok(ar["historical_credit_calls"] is None,"Unknown_or_Empty_does_not_infer_zero_history")
        snapshots.append({"name":s.name,"frames":len(sf),"journal_sha256":digest(sj),"witness_sha256":digest(sw)})
        snapshot_count+=1
    obs_path=c/"CURRENT_RUN_OBSERVATION.json"
    if obs_path.exists():
        observed=read(obs_path)
        exp=(1,1,1) if name=="completion-ack" else (int(name=="precheck-current"),0,0)
        ok(tuple(observed[k] for k in ("model_consumer_entries","source_consumer_entries","proposal_entries"))==exp,"exact_this_run_entry_counters")
        ok(observed["unknown_history_is_not_zero"] is True and observed["original_credit_calls"]==(1 if name=="completion-ack" else None),"error_facts_do_not_fabricate_attempt")
        if name=="precheck-current":ok(observed["error"]=="Source(Manifest(ManifestTimeWindow))","actual_time_gate_is_manifest_not_CURRENT_branch")
    case_results[name]={"frames":nframes,"historical_credit_calls":1 if nframes==2 else None,"outcome":outcome,"observed_failure":observed,"snapshots":snapshots,"journal_bytes":len(rootj),"witness_bytes":len(rootw)}
ok(historical_calls==4 and snapshot_count==18,"four_actual_credit_calls_not_duplicate_snapshot_count")
ok(read(D/"RETAINED_MANIFEST.json.gz")==rm,"delivery_manifest_same_original_404_files")
archive_bytes=raw(D/"RETAINED_BYTES.tar.gz")
ok(len(archive_bytes)==95474 and digest(archive_bytes)==refs["retained_archive_sha256"],"fixed_complete_retained_archive")
with tarfile.open(fileobj=io.BytesIO(archive_bytes),mode="r:gz") as tar:
    members=tar.getmembers()
    ok(len(members)==404 and {m.name for m in members}==set(rm["files"]) and all(m.isfile() for m in members),"archive_exact_404_regular_file_members")
    for member in members:
        b=tar.extractfile(member).read();item=rm["files"][member.name]
        ok(len(b)==item["bytes"] and digest(b)==item["sha256"] and b==raw(R/member.name),"archive_equals_original_retained_bytes")
summary=read(D/"CASE_SUMMARY.json")
ok(set(summary)==set(expected),"summary_exact_nine_cases")
for name,snapshots in summary.items():
    ok(set(snapshots)=={x["name"] for x in case_results[name]["snapshots"]},"summary_exact_snapshot_set")
    for n,v in snapshots.items():ok(v==read(R/name/n/"ARCHIVE.json"),"summary_matches_original_archive_observations")
for name,(nframes,outcome) in expected.items():
    row=next(x for x in cold_rows if x[0]==name)
    ok(int(row[1])==nframes and row[2]==("Some(1)" if nframes==2 else "None"),"cold_log_matches_original_case_files")
ok(read(D/"ARCHIVE_CHECK.json")=={"verified_regular_files":404,"bytes_unchanged":True,"live_permits_reconstructed":False},"author_archive_check_consistent_with_independent_read")
unchanged=all(digest(path.read_bytes())==pin for path,pin in SEEN.items())
ok(unchanged,"all_read_inputs_unchanged_after_independent_review")
execution={k:{q:phases[k][q] for q in ("exit_code","wall_seconds","child_user_seconds","child_system_seconds","child_max_rss_kib","source_manifest_sha256","retained_files")} for k in phases}
result={
"schema":"hepta.a4b.durable.independent-review.v1",
"status":"PASS_LIMITED_CONTROLLED_DURABLE_QUALIFICATION",
"method":"Read-only source, retained canonical bytes, original logs and archive verification; no Rust tests, credit, fitting, native execution, or candidate generation.",
"provenance_sha256":refs["provenance_sha256"],"contract_commit":refs["contract_commit"],
"parent_commit":refs["parent_commit"],"final_temporal_tree":refs["final_temporal_tree"],
"source_counts":{"first_compile":325,"live":325,"cold":326,"final_formatted":326,"unchanged_previous_inputs":316,"changed_source_files":10,"new_source_files":9,"added_lines":diff_added,"removed_lines":diff_removed,"maximum_changed_file_lines":max_lines},
"qualification":{"live_tests_passed":6,"controlled_cases":9,"separate_cold_tests_passed":1,"actual_credit_calls_in_live_stage":historical_calls,"new_credit_calls_in_cold_path":0,"cold_zero_basis":"Restricted cold test code path has no learner/authority creation or credit entry; this is not a separate process-wide instrumented counter.","cold_cases":9,"retained_files":404,"retained_snapshots":snapshot_count,"delivery_files":45,"archive_member_files":404,"tests_rerun_after_final_format":False},
"execution":execution,"toolchain":toolchain,"cases":case_results,
"closed_scope":[
"Original accepted source and controlled actual rows/policy are frozen as full material and rechecked before A2 proposal.",
"Successful original Store admission alone returns a private single-use live permit; cold open/recover never restores one.",
"Original A2 attempt, receipt/error, elapsed value and optional candidate bytes are persisted by the existing two-frame Store.",
"Both admission and completion lost-ACK cases preserve original byte history and never use recovery to reissue computation.",
"Independent process reconstructs historical data from retained originals without learner or authority objects."
],
"limitations":[
"ControlledQualificationAuthority and the new TemporalCreditAuthorizationOwnerV1 are research adapters, not production Memory or user authority integration.",
"The source frontier remains the frozen declared controlled frontier; production CellPartitionOwner trajectory/provenance routing is open.",
"Fresh source/model observations and later persistence are sequential, not a cross-owner atomic revocation/adoption transaction.",
"The host owns original unique file routing, independent witness scope and directory durability; metadata and borrows do not establish a global lease.",
"Pure profile/authority implementations are trusted contracts, not arbitrary third-party-code isolation proofs.",
"The precheck-current case actually rejects at ManifestTimeWindow before the CURRENT/cache consumer; it does not independently exercise a CURRENT cache expiry branch.",
"AdmittedUnknown does not prove zero historical calls; zero current-run preproposal observations are kept separate.",
"Cold data-only means no live permission or credit; original Store open/recover can perform storage operations in general. The nine retained files were observed byte-unchanged.",
"All four live attempts in this stage have one credit call. Pre-attempt A2 rejection and a computed zero-credit deadline branch are not additional executed Stage3 cases.",
"The first round is a preserved compile failure; only the second live round and separate cold probe execute. Old raw gates are not recounted.",
"Final rustfmt bytes were not retested; source and preformat/final pins are distinct.",
"This uses the isolated Rust 1.100.0 Cargo lock and custom just-to-cargo-test recipe, not original monorepo Rust 1.96/lock/nextest qualification.",
"Owner/codec/storage/RSS costs are host costs outside the A2 numeric budget; no whole-chain hard deadline or memory isolation is established.",
"Candidate adoption, EVAL/selection, production replay/model-update permission, measured learning gains and RSI remain open."
],
"all_read_inputs_unchanged":unchanged,"distinct_read_files":len(SEEN),
"check_counts":dict(sorted(COUNTS.items())),"independent_review_seconds":time.perf_counter()-START,
"check_py_sha256":digest(Path(__file__).read_bytes()),"reference_inputs_sha256":digest((OUT/"REFERENCE_INPUTS.json").read_bytes())
}
target=OUT/"REVIEW_RESULT.json"
target.open("x").write(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"status":result["status"],"result_sha256":digest(target.read_bytes()),"read_files":len(SEEN),"live_credit_calls":historical_calls,"cold_new_credit_calls":0,"retained_files":404,"checks":sum(COUNTS.values())}))
