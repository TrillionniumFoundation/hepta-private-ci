import ast,hashlib,json,os,pathlib,subprocess,sys,time,traceback
P=json.load(sys.stdin);S=P["spec"]
base=pathlib.Path(S["base"]);repo=base/"repo";out=base/S["gate_directory"]
assert base==pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_stochastic_finite_ndu_candidate_v2")
out.mkdir(exist_ok=False)
def ident(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for block in iter(lambda:f.read(1048576),b""):h.update(block)
 return {"bytes":p.stat().st_size,"sha256":h.hexdigest()}
def dump(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")
def required(p,x):assert ident(p)==x,str(p)
record={"schema":"hepta.stochastic-finite-scientific-runner.v1","started_unix":time.time(),"source_freeze_sha256":S["freeze_sha256"],"scientific_reexecution":False,"cargo_or_tests_executed":False,"source_files":148,"scientific_child_started":False}
def persist():dump(out/"FINAL_SCIENCE_RECEIPT.json",record)
try:
 fpath=repo/S["freeze"];assert ident(fpath)["sha256"]==S["freeze_sha256"]
 freeze=json.loads(fpath.read_bytes());expected={}
 for group in ("stage_files","inherited_scientific_sources","build_dependencies"):
  for rel,v in freeze[group].items():
   pin={k:v[k] for k in ("bytes","sha256")}
   assert rel not in expected or expected[rel]==pin
   expected[rel]=pin
 assert len(expected)==148
 before={rel:ident(repo/rel) for rel in expected};assert before==expected
 probe=pathlib.Path(P["binary"]["path"]);required(probe,{k:P["binary"][k] for k in ("bytes","sha256")})
 built=base/"build_gates_v1/FINAL_GATE_RECEIPT.json";required(built,P["build_receipt_identity"])
 br=json.loads(built.read_bytes())
 assert br["all_build_gates_passed"] and br["scientific_execution"] is False
 assert len(br["stages"])==3 and all(x["wrapper_exit_code"]==0 and x["child_exit_code"]==0 and not x["source_changed"] for x in br["stages"])
 helper=out/"RUN_STAGE.py";helper.write_text(P["helper"]);ast.parse(P["helper"]);assert ident(helper)==P["helper_identity"]
 own=out/"SCIENCE_PIPELINE.py";own.write_text(P["pipeline"]);ast.parse(P["pipeline"])
 qout=out/"qualification_v1";assert not qout.exists()
 argv=[str(probe) if x=="ABSOLUTE_RETAINED_BINARY" else str(qout) if x=="NEW_EMPTY_OUTPUT_DIRECTORY" else x for x in freeze["qualification_argv"]]
 assert argv==["/usr/bin/python3","-B",str(repo/freeze["qualifier"]),"--binary",str(probe),"--output",str(qout)]
 assert freeze["scientific_limits"]["external_qualification_seconds"]==120 and freeze["scientific_limits"]["address_space_bytes"]==536870912 and freeze["scientific_limits"]["cpu_affinity_count"]==1
 req={**S,"name":"scientific-qualification","argv":argv,"timeout":120,"science":True}
 dump(out/"scientific-qualification.request.json",req)
 dump(out/"SOURCE_IDENTITIES_BEFORE.json",before)
 record.update({"runner":ident(own),"stage_runner":ident(helper),"binary_before":ident(probe),"build_receipt":{"path":str(built),**ident(built)},"argv":argv,"external_scientific_seconds":120,"individual_native_outer_seconds":45,"native_internal_milliseconds":30000,"native_max_operations":10000000})
 relative=next(x.split(":",2)[2] for x in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
 cg=pathlib.Path("/sys/fs/cgroup")/relative.lstrip("/")
 record["outer_cgroup"]={"relative":relative,"memory_max":(cg/"memory.max").read_text().strip(),"cpu_max":(cg/"cpu.max").read_text().strip()}
 persist()
 record["scientific_child_started"]=True;persist()
 started=time.monotonic()
 child=subprocess.run(["/usr/bin/python3","-I","-S",str(helper)],input=json.dumps(req).encode(),capture_output=True,timeout=165)
 (out/"stage-wrapper.stdout.log").write_bytes(child.stdout);(out/"stage-wrapper.stderr.log").write_bytes(child.stderr)
 record.update({"stage_wrapper_exit_code":child.returncode,"stage_wall_seconds":time.monotonic()-started})
 receipt=out/"scientific-qualification.receipt.json"
 if receipt.exists():
  sr=json.loads(receipt.read_bytes())
  record["stage_receipt"]={"path":str(receipt),**ident(receipt)}
  record["scientific_child_exit_code"]=sr["exit_code"]
  assert sr["owned_group_cleanup"]["performed_before_artifact_reads"] and sr["owned_group_cleanup"]["live_descendants_after"]==[]
  assert not sr["source_changed"] and not sr["prior_input_changed"]
 else:raise RuntimeError("stage receipt absent; raw logs retained")
 after={rel:ident(repo/rel) for rel in expected};dump(out/"SOURCE_IDENTITIES_AFTER.json",after)
 record["sources_unchanged"]=after==before;record["binary_after"]=ident(probe)
 assert after==before and record["binary_after"]==record["binary_before"]
 files={str(p.relative_to(qout)):ident(p) for p in sorted(qout.rglob("*")) if p.is_file()} if qout.exists() else {}
 dump(out/"SCIENTIFIC_ARTIFACT_IDENTITIES.json",files);record["artifact_file_count"]=len(files)
 primary=qout/"QUALIFICATION.json"
 if primary.exists():
  q=json.loads(primary.read_bytes());record["primary_report"]={"path":str(primary),**ident(primary)};record["qualification_passed"]=q.get("passed") is True
  record["fixed_counts"]={k:q.get(k) for k in ("valid_cases","malformed_cases","exact_policy_evaluations","decimal_policy_evaluations")}
 else:q={};record["qualification_passed"]=False
 record["passed"]=child.returncode==0 and sr["exit_code"]==0 and q.get("passed") is True and record["fixed_counts"]=={"valid_cases":26,"malformed_cases":22,"exact_policy_evaluations":36,"decimal_policy_evaluations":139}
 record["finished_unix"]=time.time();persist()
 print(json.dumps({k:record[k] for k in ("passed","stage_wrapper_exit_code","scientific_child_exit_code","qualification_passed","fixed_counts","primary_report","artifact_file_count")},sort_keys=True))
 if not record["passed"]:raise SystemExit(1)
except BaseException as e:
 record.update({"passed":False,"exception_type":type(e).__name__,"exception":str(e),"finished_unix":time.time()});persist()
 (out/"exception.txt").write_text(traceback.format_exc())
 raise
