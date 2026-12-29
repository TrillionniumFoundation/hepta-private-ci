import ast,hashlib,json,pathlib,subprocess,sys,time,traceback
P=json.load(sys.stdin);S=P["spec"]
base=pathlib.Path(S["base"]);repo=base/"repo";out=base/S["gate_directory"]
assert base==pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_progress_tail_ndu_candidate_v1")
out.mkdir(exist_ok=False)
def ident(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for block in iter(lambda:f.read(1048576),b""):h.update(block)
 return {"bytes":p.stat().st_size,"sha256":h.hexdigest()}
def dump(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")
def required(p,x):assert ident(p)==x,str(p)
record={"schema":"hepta.progress-tail-native-scientific-runner.v1","started_unix":time.time(),"source_freeze_sha256":S["freeze_sha256"],"scientific_reexecution":False,"cargo_or_tests_executed":False,"source_files":151,"scientific_wrapper_launch_attempted":False}
def persist():dump(out/"FINAL_SCIENCE_RECEIPT.json",record)
try:
 fpath=repo/S["freeze"];assert ident(fpath)["sha256"]==S["freeze_sha256"]
 freeze=json.loads(fpath.read_bytes());expected={}
 for group in ("stage_files","inherited_scientific_sources","build_dependencies"):
  for rel,v in freeze[group].items():
   pin={k:v[k] for k in ("bytes","sha256")}
   assert rel not in expected or expected[rel]==pin
   expected[rel]=pin
 assert len(expected)==151
 before={rel:ident(repo/rel) for rel in expected};assert before==expected
 probe=pathlib.Path(P["binary"]["path"]);required(probe,{k:P["binary"][k] for k in ("bytes","sha256")})
 built=base/"build_after_fix_v2/FINAL_BUILD_CONTINUATION_RECEIPT.json";required(built,P["build_receipt_identity"])
 br=json.loads(built.read_bytes())
 assert br["passed"] and br["child_exit_code"]==0 and br["wrapper_exit_code"]==0 and not br["source_changed"]
 assert br["tests_passed_before_fix"]==112 and not br["tests_repeated"] and not br["just_fix_repeated"] and not br["scientific_execution"]
 for key in ("prior_failed_gate","root_clippy_review"):
  prior=pathlib.Path(br[key]["path"]);required(prior,{k:br[key][k] for k in ("bytes","sha256")})
 assert br["retained_binary"]==P["binary"]
 helper=out/"RUN_STAGE.py";helper.write_text(P["helper"]);ast.parse(P["helper"]);assert ident(helper)==P["helper_identity"]
 own=out/"SCIENCE_PIPELINE.py";own.write_text(P["pipeline"]);ast.parse(P["pipeline"])
 qout=out/"qualification_v1";assert not qout.exists()
 argv=[str(probe) if x=="ABS_RETAINED_PROGRESS_TAIL_PROBE" else str(qout) if x=="NEW_EMPTY_OUTPUT_DIRECTORY" else x for x in freeze["qualification_argv"]]
 prior_root=pathlib.Path(P["prior_root"])
 assert argv==["/usr/bin/python3","-B",str(fpath.parent/"qualify_tail.py"),"--binary",str(probe),"--prior-root",str(prior_root),"--output",str(qout)]
 declaration=fpath.parent/"PRIOR_HOLDING_IDENTITIES.json";required(declaration,P["prior_declaration_identity"])
 prior_doc=json.loads(declaration.read_bytes());assert prior_doc["root"]==str(prior_root) and prior_doc["old_native_reruns"]==0 and len(prior_doc["files"])==12
 prior_pins=prior_doc["files"]
 prior_before={rel:ident(prior_root/rel) for rel in prior_pins};assert prior_before==prior_pins
 contract={"cpu_affinity_count":1,"per_process_rlimit_as_bytes":536870912,"whole_tree_seconds":240,"per_native_host_seconds":45,"native_internal_milliseconds":30000,"native_max_operations":10000000}
 assert freeze["scientific_resource_contract"]==contract
 assert freeze["fixed_cases"]=={"four_modal_capacity":1,"old_holding_reductions":3,"rejected":24,"small_cases":35,"small_full_policy_decimal":87,"small_full_policy_fraction":85,"valid":39}
 req={**S,"name":"scientific-qualification","argv":argv,"timeout":240,"science":True}
 dump(out/"scientific-qualification.request.json",req);dump(out/"SOURCE_IDENTITIES_BEFORE.json",before);dump(out/"PRIOR_IDENTITIES_BEFORE.json",prior_before)
 record.update({"runner":ident(own),"stage_runner":ident(helper),"binary_before":ident(probe),"build_receipt":{"path":str(built),**ident(built)},"prior_failed_gate_retained":br["prior_failed_gate"],"root_clippy_review":br["root_clippy_review"],"argv":argv,"scientific_resource_contract":contract,"prior_identity_scope":"Only byte hashes before new native output seal; no prior numerical output fields parsed by this wrapper."})
 relative=next(x.split(":",2)[2] for x in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
 cg=pathlib.Path("/sys/fs/cgroup")/relative.lstrip("/")
 record["outer_cgroup_observation"]={"relative":relative,"memory_max":(cg/"memory.max").read_text().strip(),"cpu_max":(cg/"cpu.max").read_text().strip(),"not_inferred_from_per_process_rlimit":True}
 persist();record["scientific_wrapper_launch_attempted"]=True;persist();started=time.monotonic()
 child=subprocess.run(["/usr/bin/python3","-I","-S",str(helper)],input=json.dumps(req).encode(),capture_output=True,timeout=285)
 (out/"stage-wrapper.stdout.log").write_bytes(child.stdout);(out/"stage-wrapper.stderr.log").write_bytes(child.stderr)
 record.update({"stage_wrapper_exit_code":child.returncode,"stage_wall_seconds":time.monotonic()-started})
 receipt=out/"scientific-qualification.receipt.json"
 if not receipt.exists():raise RuntimeError("stage receipt absent; no scientific artifacts read by outer wrapper")
 sr=json.loads(receipt.read_bytes());record["stage_receipt"]={"path":str(receipt),**ident(receipt)};record["scientific_child_exit_code"]=sr["exit_code"]
 assert sr["owned_group_cleanup"]["performed_before_artifact_reads"] and sr["owned_group_cleanup"]["live_descendants_after"]==[]
 assert not sr["source_changed"] and not sr["prior_input_changed"]
 after={rel:ident(repo/rel) for rel in expected};dump(out/"SOURCE_IDENTITIES_AFTER.json",after)
 prior_after={rel:ident(prior_root/rel) for rel in prior_pins};dump(out/"PRIOR_IDENTITIES_AFTER.json",prior_after)
 record["sources_unchanged"]=after==before;record["prior_inputs_unchanged"]=prior_after==prior_before;record["binary_after"]=ident(probe)
 assert after==before and prior_after==prior_before and record["binary_after"]==record["binary_before"]
 files={str(p.relative_to(qout)):ident(p) for p in sorted(qout.rglob("*")) if p.is_file()} if qout.exists() else {}
 dump(out/"SCIENTIFIC_ARTIFACT_IDENTITIES.json",files);record["artifact_file_count"]=len(files)
 primary=qout/"QUALIFICATION.json";q={}
 if primary.exists():
  q=json.loads(primary.read_bytes());record["primary_report"]={"path":str(primary),**ident(primary)};record["qualification_passed"]=q.get("passed") is True
  record["fixed_counts"]={k:q.get(k) for k in ("valid_cases","malformed_cases","exact_policies","decimal_policies")}
 else:record["qualification_passed"]=False;record["fixed_counts"]={}
 count_pass=record["fixed_counts"]=={"valid_cases":39,"malformed_cases":24,"exact_policies":85,"decimal_policies":87}
 record["passed"]=child.returncode==0 and sr["exit_code"]==0 and q.get("passed") is True and count_pass
 record["finished_unix"]=time.time();persist()
 print(json.dumps({k:record.get(k) for k in ("passed","stage_wrapper_exit_code","scientific_child_exit_code","qualification_passed","fixed_counts","primary_report","artifact_file_count")},sort_keys=True))
 if not record["passed"]:raise SystemExit(1)
except BaseException as error:
 record.update({"passed":False,"exception_type":type(error).__name__,"exception":str(error),"finished_unix":time.time()});persist()
 (out/"exception.txt").write_text(traceback.format_exc())
 raise
