"""Read saved Git text/JSON only. No source import, AST, compiler, model or tests."""
from pathlib import Path
import json, hashlib, difflib, re
ROOT = Path("/workspace/scratch/722d298732ac/.audit_tmp/memory_consumer_closure_v1")
data = json.loads((ROOT / "REVIEW_INPUT.json").read_text())
checks = []
def check(label, passed, detail=None):
    checks.append({"label":label,"passed":bool(passed),"detail":detail})
def ident(raw):
    b = raw.encode("utf-8")
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),"lines":raw.count("\n")}
sources = {x["path"]:x for x in data["sources"]}
ledger = []
for x in data["sources"]:
    v=ident(x["content"])
    check("source_git_identity:"+x["path"], v["git_blob_sha1"]==x["blob"],v)
    check("source_fixed_ref:"+x["path"],x["ref"]==data["fixed_ref"])
    for lo,hi in x["ranges"]:
        check("declared_range:"+x["path"]+":"+str(lo)+"-"+str(hi),1<=lo<=hi<=len(x["content"].splitlines()))
    ledger.append({k:v for k,v in x.items() if k!="content"}|v)
old=data["old_test"]
check("old_test_git_identity",ident(old["content"])["git_blob_sha1"]==old["blob"])
testpath=old["path"]
new=sources[testpath]["content"]
a=old["content"].splitlines(keepends=True); b=new.splitlines(keepends=True)
opcodes=difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_opcodes()
added=[];deleted=[];groups=[]
for tag,alo,ahi,blo,bhi in opcodes:
    if tag=="equal":continue
    added.extend((i+1,b[i]) for i in range(blo,bhi))
    deleted.extend((i+1,a[i]) for i in range(alo,ahi))
    groups.append({"operation":tag,"old_range_0based":[alo,ahi],"new_range_0based":[blo,bhi],"added_lines":bhi-blo,"removed_lines":ahi-alo})
check("exact_test_delta_284_added_0_removed",len(added)==284 and len(deleted)==0,groups)
newtext="".join(t for _,t in added)
for name in ["MemoryCellPopulationV2","realize_memory_cell_evidence_v1","AssociativeMemoryModelPortV1"]:
    check("added_tests_do_not_call:"+name,name not in newtext)
new_test_names=re.findall(r"^async fn ([a-z_0-9]+)",newtext,re.M)
check("two_added_test_functions",new_test_names==["revocation_before_async_effect_entry_keeps_target_entry_count_zero","active_async_effect_blocks_revocation_and_absence_cannot_terminalize_it"],new_test_names)
reconstructed=[];at=0
for tag,alo,ahi,blo,bhi in opcodes:
    check("text_delta_old_sequence:"+str(alo),at==alo)
    reconstructed.extend(a[alo:ahi] if tag=="equal" else b[blo:bhi])
    at=ahi
check("whole_test_forward_text_reconstruction","".join(reconstructed)==new)
back=[];at=0
for tag,alo,ahi,blo,bhi in opcodes:
    check("text_delta_new_sequence:"+str(blo),at==blo)
    back.extend(b[blo:bhi] if tag=="equal" else a[alo:ahi])
    at=bhi
check("whole_test_reverse_text_reconstruction","".join(back)==old["content"])
(ROOT/"ADDED_TEST_LINES.txt").write_text("".join(f"{ln}: {text}" for ln,text in added))
(ROOT/"TESTS_3377_TO_4E3.patch").write_text("".join(difflib.unified_diff(a,b,fromfile="3377/"+testpath,tofile="4e3/"+testpath,n=3)))
direct_production=[
"codex-rs/hepta-memory/src/production_cognitive_source_target.rs",
"codex-rs/hepta-memory/src/production_writer.rs",
"codex-rs/hepta-memory/src/memory_cell_source.rs",
"codex-rs/hepta-memory/src/memory_cell_invocation.rs",
"codex-rs/hepta-agentd/src/state_control.rs",
"codex-rs/hepta-agentd/src/control.rs",
"codex-rs/hepta-agentd/src/native_memory_control.rs",
"codex-rs/hepta-agentd/src/config.rs",
"codex-rs/hepta-agentd/src/runtime.rs",
"codex-rs/hepta-agentd/src/native_memory_registration.rs",
"codex-rs/hepta-agentd/src/native_memory.rs",
"codex-rs/hepta-agentd/src/native_memory_model.rs",
"codex-rs/hepta-agentd/src/native_memory_current.rs",
"codex-rs/hepta-agentd/src/native_memory_current_model.rs",
"codex-rs/hepta-agentd/src/native_memory_context_binding.rs",
"codex-rs/hepta-agentd/src/cognitive_context.rs",
"codex-rs/hepta-agentd/src/cognitive_context_core.rs",
"codex-rs/hepta-agentd/src/state.rs",
"codex-rs/hepta-agentd/src/lib.rs",
"codex-rs/hepta-memory/src/lib.rs"
]
symbols=["MemoryCellPopulationV2","AssociativeMemoryModelPortV1","realize_memory_cell_evidence_v1"]
literal_scope={}
for p in direct_production:
    hits={name:[i+1 for i,line in enumerate(sources[p]["content"].splitlines()) if name in line] for name in symbols}
    check("bounded_exact_text_absence:"+p,not any(hits.values()),hits)
    literal_scope[p]=hits
positive=[
("native_dispatch","codex-rs/hepta-agentd/src/state_control.rs","self.native_memory_control(NativeMemoryOperation::Start(request))"),
("native_callback","codex-rs/hepta-agentd/src/native_memory_control.rs","NativeMemoryOperation::Start(request) => owner.start(request).await"),
("native_concrete_port","codex-rs/hepta-agentd/src/native_memory.rs","let mut model = NativeMemoryModelPort::new("),
("native_existing_trait_call","codex-rs/hepta-agentd/src/native_memory.rs","NeuronModelPort::execute(&mut model, &request)"),
("native_process","codex-rs/hepta-agentd/src/native_memory_model.rs","native_memory_process::execute(&self.config, input, &self.cancellation)"),
("owner_finish","codex-rs/hepta-agentd/src/native_memory.rs","self.writer.finish_memory_cell(&admission, digest).await?"),
("ordinary_context_route","codex-rs/hepta-agentd/src/state_control.rs","crate::cognitive_context::read_with_retrieval_context_and_learning_and_execution("),
("ordinary_owner_observation","codex-rs/hepta-agentd/src/cognitive_context_core.rs",".observe_memory_retrieval(&access, &RetrievalRequest::new(query, now))"),
("ordinary_ranker","codex-rs/hepta-agentd/src/cognitive_context_core.rs","let observation = ranker.rank_with_execution("),
("ordinary_content","codex-rs/hepta-agentd/src/cognitive_context_core.rs","item.content = memory.content;"),
("ordinary_plan","codex-rs/hepta-agentd/src/cognitive_context_core.rs","let plan = plan_observed_context(ObservedContextV1 {"),
("native_default_none","codex-rs/hepta-agentd/src/config.rs","native_memory_cell: None,"),
("registration_default_none","codex-rs/hepta-agentd/src/config.rs","native_memory_registration: None,"),
("population_fixture_call","codex-rs/hepta-neuron/src/memory_population_tests.rs","MemoryCellPopulationV2::from_bytes(raw, Digest32::of_bytes(raw))"),
("evidence_fixture_call","codex-rs/hepta-context-compiler/src/memory_cell_tests.rs","let evidence = realize_memory_cell_evidence_v1(&request, &readout).unwrap();"),
("evidence_actual_elapsed_normalization","codex-rs/hepta-context-compiler/src/memory_cell.rs","normalized.elapsed_seconds = 0.0;"),
("population_cost_separate","codex-rs/hepta-neuron/src/memory_population_cache.rs","cost.read_wall_ns = cache.read_wall_ns;"),
("real_source_destination","codex-rs/hepta-memory/src/production_cognitive_source_target.rs",".append_source_tx(&mut transaction, &self.access, &draft)"),
]
for label,p,lit in positive:
    check(label,lit in sources[p]["content"])
compare=data["compare"]
check("normal_compare_reported_scope",compare["base"]==data["base_ref"] and compare["head"]==data["fixed_ref"] and compare["ahead_by"]==2 and compare["behind_by"]==0 and compare["too_large"] is None and len(compare["files"])==46,{"too_large":None,"interpretation":"wrapper reports null, not independently asserted false"})
changed={x["filename"] for x in compare["files"]}
check("production_callers_absent_from_listed_two_commit_diff",not changed.intersection(direct_production),sorted(changed.intersection(direct_production)))
runs=data["workflow_runs"]["workflow_runs"]
check("ten_runs_same_head",len(runs)==10 and all(x["head_sha"]==data["fixed_ref"] for x in runs))
check("snapshot_all_queued_null",all(x["status"]=="queued" and x["conclusion"] is None for x in runs))
check("evidence_tests_not_population", "MemoryCellPopulationV2" not in sources["codex-rs/hepta-context-compiler/src/memory_cell_tests.rs"]["content"])
check("population_tests_not_evidence", "realize_memory_cell_evidence_v1" not in sources["codex-rs/hepta-neuron/src/memory_population_tests.rs"]["content"])
artifact={"schema":"hepta.audit.memory-population-consumer-closure.checks.v1","fixed_ref":data["fixed_ref"],"base_ref":data["base_ref"],"checks":checks,"count":len(checks),"failures":[x for x in checks if not x["passed"]],"scope":{"candidate_execution":False,"AST":False,"compiler_or_tests":False,"H":False,"CI_dispatch":False,"ref_write":False,"local_actions":"JSON/text/hash/diff only","absence_is_limited_to_exact_listed_sources":True,"semantic_review_is_limited_to_ledger_ranges":True},"test_delta":{"groups":groups,"added":len(added),"deleted":len(deleted),"new_test_names":new_test_names},"bounded_literal_scan":literal_scope}
(ROOT/"PURE_DATA_CHECKS.json").write_text(json.dumps(artifact,ensure_ascii=False,indent=2)+"\n")
(ROOT/"SOURCE_COVERAGE.json").write_text(json.dumps({"schema":"hepta.audit.memory-population-consumer-closure.coverage.v1","fixed_ref":data["fixed_ref"],"sources":ledger,"old_test_identity":ident(old["content"])|{"path":old["path"],"ref":old["ref"]},"not_full_repository_semantic_audit":True},ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"checks":len(checks),"failures":artifact["failures"],"source_count":len(sources),"added":len(added),"deleted":len(deleted)},ensure_ascii=False))
