import difflib,hashlib,json,os,pathlib,resource,subprocess,sys,time,traceback
ROOT=pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust")
CONT=ROOT/"continuation-20261229"
PUB=ROOT/"publication-main-20261229-v4"
MACRO=CONT/"rust_progress_tail_ndu_candidate_v1"
STOCH=CONT/"rust_stochastic_finite_ndu_candidate_v2"
OUT=CONT/"rust_macro_stochastic_integration_candidate_v1"
REPO=OUT/"repo"
BASE="28cb55193e2fb9373c293635dd464d9910f3790b"
assert not OUT.exists()
OUT.mkdir();(OUT/"command_logs").mkdir()
commands=[]
def identity(data):
 return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
def fileid(p):return {"path":str(p),**identity(p.read_bytes())}
def run(label,args,cwd=PUB,data=None,timeout=120):
 started=time.monotonic()
 p=subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,env={**os.environ,"GIT_TERMINAL_PROMPT":"0","PYTHONDONTWRITEBYTECODE":"1","CARGO_BUILD_JOBS":"3"})
 (OUT/"command_logs"/(label+".stdout.log")).write_bytes(p.stdout)
 (OUT/"command_logs"/(label+".stderr.log")).write_bytes(p.stderr)
 commands.append({"label":label,"argv":args,"cwd":str(cwd),"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-started,"stdout":identity(p.stdout),"stderr":identity(p.stderr)})
 assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors="replace")[-6000:])
 return p.stdout
def loadfreeze(candidate,name,sha):
 f=candidate/"repo/research/ndu_portfolio_continuation_20261229/rust_moment_ndu"/name
 assert fileid(f)["sha256"]==sha
 return json.loads(f.read_text()),fileid(f)
mf,mfi=loadfreeze(MACRO,"progress_tail_ndu_v1/SOURCE_FREEZE_V2.json","c83f28b583e166c15c06148aa7141050a07e82b9ff9772068b3ca66c985acddf")
sf,sfi=loadfreeze(STOCH,"stochastic_finite_ndu_v1/SOURCE_FREEZE_V1.json","7a6570cde3578b52daa0c821e11892f19a1e72f9edac1c14e2e70352cd57fc96")
expected={};origins={}
for name,source,f in [("stochastic",STOCH/"repo",sf),("macro",MACRO/"repo",mf)]:
 for field in ["build_dependencies","inherited_scientific_sources","stage_files"]:
  for rel,ident in f[field].items():
   b=(source/rel).read_bytes();actual=identity(b)
   assert actual["sha256"]==ident["sha256"] and actual["bytes"]==ident["bytes"],(name,rel)
   if rel=="codex-rs/hepta-bellman-operator/src/lib.rs":continue
   if rel in expected:assert expected[rel]["sha256"]==actual["sha256"],("overlap",rel)
   expected[rel]=actual;origins[rel]=str(source/rel)
source_before={p:fileid(pathlib.Path(p)) for p in sorted(set(origins.values()))}
pub_before={"head":run("publisher-head-before",["git","rev-parse","HEAD"]).decode().strip(),"status":run("publisher-status-before",["git","status","--porcelain=v1","-z"]).hex()}
assert not bytes.fromhex(pub_before["status"])
run("base-ancestor",["git","merge-base","--is-ancestor",BASE,pub_before["head"]])
base_lib=run("base-lib",["git","show",BASE+":codex-rs/hepta-bellman-operator/src/lib.rs"])
assert identity(base_lib)["sha256"]=="d4407edc783896e47b2d6cd742403731148693a45db3552577bd97320ba65ab9"
head_lib=run("publisher-lib",["git","show",pub_before["head"]+":codex-rs/hepta-bellman-operator/src/lib.rs"])
assert head_lib==base_lib
dependency_git_checks={}
for rel,ident in sf["build_dependencies"].items():
 b=run("dependency-"+str(len(dependency_git_checks)),["git","show",pub_before["head"]+":"+rel])
 assert identity(b)["sha256"]==ident["sha256"],("publication_dependency_changed",rel)
 dependency_git_checks[rel]=identity(b)
related=run("concurrent-related-delta",["git","diff","--name-status",BASE,pub_before["head"],"--","codex-rs","scripts","AGENTS.md","justfile"])
assert not related,("concurrent_related_changes",related.decode())
run("create-worktree",["git","worktree","add","--detach","--no-checkout",str(REPO),BASE])
run("read-tree",["git","read-tree","HEAD"],REPO)
tracked=run("tracked-paths",["git","ls-files","-z"],REPO).split(b"\0")
ref=run("macro-active-index",["git","ls-files","-v","-z"],MACRO/"repo").split(b"\0")
active={v[2:] for v in ref if v and v[:1].upper()!=b"S"}
keep={p for p in tracked if p and (p in active or p.startswith(b"codex-rs/") or p.startswith(b"scripts/"))}
skip=[p for p in tracked if p and p not in keep]
run("skip-unneeded",["git","update-index","--skip-worktree","-z","--stdin"],REPO,b"\0".join(skip)+b"\0")
run("materialize-baseline",["git","checkout-index","--all"],REPO,timeout=240)
for rel,ident in expected.items():
 target=REPO/rel
 if target.exists():
  assert identity(target.read_bytes())["sha256"]==ident["sha256"],("base_source_disagreement",rel)
 else:
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(pathlib.Path(origins[rel]).read_bytes())
assert (REPO/"codex-rs/hepta-bellman-operator/src/lib.rs").read_bytes()==base_lib
new=base_lib.decode()
assert new.count("mod owner_terminal;\n")==1
new=new.replace("mod owner_terminal;\n","mod owner_terminal;\nmod progress_tail_ndu;\n",1)
exports=["ProgressTailNduChoiceV1","ProgressTailNduErrorKindV1","ProgressTailNduErrorV1","ProgressTailNduNumericStatsV1","ProgressTailNduPlanV1","solve_progress_tail_ndu_tsv_controlled_v1"]
anchor="pub use reference::ApplicabilityDecisionV1;\n"
assert new.count(anchor)==1 and "pub use progress_tail_ndu::" not in new
new=new.replace(anchor,"".join("pub use progress_tail_ndu::"+x+";\n" for x in exports)+anchor,1)
lib=REPO/"codex-rs/hepta-bellman-operator/src/lib.rs"
lib.write_text(new)
(OUT/"before_integration_lib.rs").write_bytes(base_lib)
(OUT/"INTEGRATION.diff").write_text("".join(difflib.unified_diff(base_lib.decode().splitlines(True),new.splitlines(True),fromfile="before/lib.rs",tofile="after/lib.rs")))
rust_before={str(p.relative_to(REPO)):identity(p.read_bytes()) for p in REPO.rglob("*.rs") if p.is_file()}
before_lib=lib.read_bytes()
run("just-fmt",["/home/qian-qi/.cargo/bin/just","fmt"],REPO/"codex-rs",timeout=240)
rust_after={str(p.relative_to(REPO)):identity(p.read_bytes()) for p in REPO.rglob("*.rs") if p.is_file()}
assert set(rust_before)==set(rust_after)
changed=[p for p in rust_before if rust_before[p]!=rust_after[p]]
assert set(changed)<={"codex-rs/hepta-bellman-operator/src/lib.rs"},changed
(OUT/"FORMAT.diff").write_text("".join(difflib.unified_diff(before_lib.decode().splitlines(True),lib.read_text().splitlines(True),fromfile="before-format/lib.rs",tofile="after-format/lib.rs")))
for rel,ident in expected.items():assert identity((REPO/rel).read_bytes())==ident,("source_changed",rel)
for p,ident in source_before.items():assert fileid(pathlib.Path(p))==ident,("original_changed",p)
for line in base_lib.decode().splitlines():
 if "stochastic_finite_ndu" in line:assert line in lib.read_text()
pub_after={"head":run("publisher-head-after",["git","rev-parse","HEAD"]).decode().strip(),"status":run("publisher-status-after",["git","status","--porcelain=v1","-z"]).hex()}
assert pub_before==pub_after
expected["codex-rs/hepta-bellman-operator/src/lib.rs"]=identity(lib.read_bytes())
origins["codex-rs/hepta-bellman-operator/src/lib.rs"]="merged qualified stochastic base plus macro module and six exports; no algorithm edits"
freeze={"schema":"hepta.macro-stochastic-integration.source-freeze.v1","repository":str(REPO),"base_commit":BASE,"observed_publication_head":pub_before["head"],"source_parents":{"macro_v2":mfi,"stochastic_v1":sfi},"files":expected,"origins":origins,"original_source_inputs_unchanged":True,"scientific_execution_count":0,"native_qualification_repeat":False,"tests_pending_root_review":True,"expected_test_count":117,"allowed_gate_after_review":"just test --locked -p codex-hepta-bellman-operator; scoped fix only if required by repository gate; no scientific qualification rerun","mechanical_integration_only":True,"integration_diff":fileid(OUT/"INTEGRATION.diff"),"format_diff":fileid(OUT/"FORMAT.diff"),"independent_target_required":True}
fp=OUT/"INTEGRATION_SOURCE_FREEZE_V1.json";fp.write_text(json.dumps(freeze,indent=2,sort_keys=True)+"\n")
receipt={"schema":"hepta.macro-stochastic-integration.prepare-format.v1","all_passed":True,"base_commit":BASE,"publication_head":pub_before["head"],"repository":str(REPO),"commands":commands,"source_freeze":fileid(fp),"source_count":len(expected),"formatter_changed_paths":changed,"all_original_inputs_unchanged":True,"publisher_head_status_unchanged":True,"new_macro_rust_files":{k:v for k,v in expected.items() if "progress_tail_ndu" in k and k.endswith(".rs")},"lib":fileid(lib),"integration_diff":fileid(OUT/"INTEGRATION.diff"),"format_diff":fileid(OUT/"FORMAT.diff"),"rust_files_hashed":len(rust_before),"compile_count":0,"scientific_execution_count":0}
rp=OUT/"PREPARE_FORMAT_RECEIPT.json";rp.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:v for k,v in receipt.items() if k!="commands"}|{"receipt":fileid(rp)},sort_keys=True))
