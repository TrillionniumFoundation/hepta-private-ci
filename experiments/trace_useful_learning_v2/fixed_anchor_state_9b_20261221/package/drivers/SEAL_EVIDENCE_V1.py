import gzip,hashlib,io,json,os,pathlib,re,shutil,tarfile,time
B=pathlib.Path("/private/tmp/hepta-fixed-anchor-state-d01ae8c518bc");S=B/"source";O=B/"fixed-anchor-state-9b-evidence-v1"
A=B/"FIXED_ANCHOR_STATE_9B_EVIDENCE_20261221.tar.gz";R=B/"SEAL_RECEIPT_V1.json"
assert not O.exists() and not A.exists() and not R.exists(),"create-only seal"
plan={}
def sha(b):return hashlib.sha256(b).hexdigest()
def add(source,target,pin=None):
 source=pathlib.Path(source);assert source.is_file() and not source.is_symlink(),str(source)
 data=source.read_bytes()
 if pin:assert sha(data)==pin,str(source)
 assert target not in plan,target
 plan[target]=(data,str(source))
def tree(source,target,skip_indexes=False):
 source=pathlib.Path(source);assert source.is_dir(),str(source)
 for p in sorted(source.rglob("*")):
  assert not p.is_symlink(),str(p)
  if not p.is_file() or p.name.startswith(".hepta-lock-"):continue
  if skip_indexes and p.name.endswith(".index"):continue
  add(p,str(pathlib.PurePosixPath(target)/p.relative_to(source).as_posix()))
final=json.loads((B/"final-source-v1/MANIFEST.json").read_text())
assert final["final_tree"]=="8a93482db2f40823ed85ddbdb7a16adedb122411"
assert final["final_codex_tree"]=="0c6ac7368da92e1b0d6964357a185526cdf1ad88" and final["full_path_count"]==13594
assert final["independent_index_patch_application_equal"]
normal=json.loads((B/"gate-initial-v1/RESULT.json").read_text())
fix=json.loads((B/"gate-fix-v1/RESULT.json").read_text());fmt=json.loads((B/"gate-fmt-v1/RESULT.json").read_text())
assert normal["exit_code"]==fix["exit_code"]==fmt["exit_code"]==0
assert normal["all_planned_commands_executed"] and normal["source_hashes_unchanged"]
assert fmt["changed_files"]==4 and not fmt["functional_tests_after_fix_or_fmt"]
for item in final["changed_paths"]:
 assert sha((S/item["path"]).read_bytes())==item["sha256"]
 add(B/"final-source-v1/source"/item["path"],"source/"+item["path"],item["sha256"])
add(B/"FIXED_ANCHOR_STATE_9B_REPORT_20261221.md","README.md","0526a7e445df9eee47fd127f0c16ad6ca802b50a497da5ae3ed70333b5c22cc0")
add(B/"BASE_SOURCE_MANIFEST.json","source_identity/BASE_SOURCE_MANIFEST.json","228ed3829f223e6ba63c590d6cf69fb7e6385e97f19aea488caae00158d25201")
add(B/"final-source-v1/FULL_SOURCE_MANIFEST.json","source_identity/FINAL_SOURCE_MANIFEST.json","11a9356ee2254a8b445de2142329eebde4c285c76e77bc8605bfed14ee793a94")
add(B/"final-source-v1/MANIFEST.json","source_identity/FINAL_CHANGE_MANIFEST.json","57117d4bce60819fa947d531b024adb743c6e21d5f7cbfa5aba20a50343bdec0")
add(B/"candidate-v1/MANIFEST.json","source_identity/TESTED_CANDIDATE_MANIFEST.json","a25bf96ee112dd39c8aab891213ddadb76820fc6c9c5d56632e4e51cdd795a67")
add(B/"candidate-v1/candidate.patch","source_identity/TESTED_CANDIDATE.patch","db61815fa4ff97ac59523994a57f13ce92d65b21d24652031901384bc866358c")
add(B/"final-source-v1/fixed-anchor-state-9b.patch","patches/fixed-anchor-state-9b.patch","f82744d62bc2d2af1be09a6f2e6210801766714e8262739b8343170eb274c8a3")
add(B/"STATE_BEFORE_SCOPE_FIX.rs","history/STATE_BEFORE_SCOPE_FIX.rs","1fb89e93cee4ae0926ff7a69c9993ce313aa96b33d1ab2cb47c5a823b50993c2")
for name,pin in {
"IMPLEMENTATION_SPEC.md":"bfc24e55d0aec593e108a080e103631b5c0e1ddc02b176b0721926703a960c5a",
"PROTOCOL_AND_G3_CONTRACT_DIFF_20261221.md":"0d14a8dae27a08fe36a3134c26499b3722276baac22b333147566e44f5700374",
"PRE_GATE_SCOPE_REVIEW_ADDENDUM_20261221.md":"9bc2537a76ee18b0779cae4d09ebbb2afbbccd61061d033cfddf1f675bc47d32"}.items():add(B/name,"protocol/"+name,pin)
tree(B/"independent-static-review-v1/fixed-anchor-9b-static-review-v1","review/implementation")
add("/private/tmp/hepta-fixed-anchor-independent-review-d01ae8c518bc-v1.tar.gz","review/implementation-original.tar.gz","6c1d4341aca80950ac5eae9a004adc2193b33372b1a37150fe210a1151536335")
ub=pathlib.Path("/private/tmp/hepta-joint-fixed-anchor-review-d01ae8c518bc/v1")
add(ub/"FIXED_ANCHOR_STATE_BOUNDARY_REVIEW_20261221.md","review/underlying/FIXED_ANCHOR_STATE_BOUNDARY_REVIEW_20261221.md","28b079576603292c6609c57505351322e0b878d3d186d9cadad07782ba973185")
add(ub/"SOURCE_MAP.json","review/underlying/SOURCE_MAP.json","ad170ac92cafa860fb77f75853a6744272aa2d8a90387d62835a649d5df06897")
tree(B/"gate-initial-v1","gates/normal",True);tree(B/"gate-fix-v1","gates/fix",True);tree(B/"gate-fmt-v1","gates/fmt",True)
add(B/"TEST_SUMMARY_V1.json","gates/TEST_SUMMARY_V1.json","78cfab9e1b8f1f7fb36ec86a012a920ad9fdb7cb7a94f9fa540c7a7fd5cf69a5")
for name in ["SOURCE_ISOLATION_RECEIPT.json","ISOLATED_CACHE_RECEIPT.json","GENERATED_BUILD_OUTPUT_RETIRED_795c.json","NINE_A_SOURCE_RECEIPT.json","PRIOR_9A_RUSTFMT_TOOLCHAIN_OBSERVATION.json","FIX_SCOPE_RECONCILIATION.json","JOB_STATUS_SNAPSHOT_V1.json","NUMERIC_SOURCE_DISCOVERY.txt","REAL_OWNER_SCOPE_DISCOVERY.txt"]:
 add(B/name,"provenance/"+name)
for name in ["FREEZE_CANDIDATE_V1.py","RUN_NORMAL_GATES_V1.py","POST_GATE_PREP_V1.py","RUN_SCOPED_FIX_V1.py","RECONCILE_SCOPED_FIX_V1.py","RUN_FMT_V1.py","FREEZE_FINAL_SOURCE_V1.py","SEAL_EVIDENCE_V1.py"]:
 add(B/name,"drivers/"+name)
for name in ["AGENTS.md","justfile","scripts/run-nextest.py","scripts/just-shell.py","scripts/format.py","codex-rs/rustfmt.toml"]:
 add(S/name,"build_tools/"+name)
statuses=json.loads((B/"JOB_STATUS_SNAPSHOT_V1.json").read_text())["statuses"]
runtime=pathlib.Path("/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs")
for row in statuses:
 job=row["job_id"];raw=row["query"];assert raw["status"]=="fulfilled"
 state=json.loads(raw["value"]["content"][0]["text"]);expected=1 if job=="1a29ba623a0-d253-761e" else 0
 assert state["exit_code"]==expected and state["state"]==("failed" if expected else "succeeded")
 assert state["output_complete"] and state["output_durable"] and not state["timed_out"] and not state["cancelled"]
 request=json.loads((runtime/job/"request.json").read_text());exit_record=json.loads((runtime/job/"exit.json").read_text())
 assert request["job_id"]==exit_record["job_id"]==job and exit_record["exit_code"]==expected
 for stream in ["stdout","stderr"]:
  assert (runtime/job/(stream+".log")).stat().st_size==state["log_bytes"][stream]["stored"]
 for name in ["request.json","exit.json","exit.witness.json","child.json","launch.json","started.json","stdout.log","stderr.log"]:
  add(runtime/job/name,"provenance/runtime/"+job+"/"+name)
root_review={
"schema":"hepta.fixed-anchor-state.root-static-review-scope.v1",
"source":"collaboration messages from /root, recorded by implementer; not a separate root-authored report file",
"candidate_manifest_sha256":"a25bf96ee112dd39c8aab891213ddadb76820fc6c9c5d56632e4e51cdd795a67",
"scope":"Root reported reading frozen core/codec/continuation and both new test modules, matching frozen SHAs; no additional static blocker in scope guard or canonical owner reconstruction.",
"qualification":"Static review only; actual execution uses separately preserved runtime records.",
"publication_owner":"/root",
"research_head_reported_by_root":"66c9ab16884ee4887a774aa61c5d40305de1f983",
"research_codex_reported_by_root":"c08390009d692f44e1f194abfd721649198aba5d",
"remaining_boundary":"Published g2 is not installed; no g3 fit or new grant."}
plan["review/ROOT_REVIEW_SCOPE.json"]=((json.dumps(root_review,indent=2,sort_keys=True)+"\n").encode(),"generated from retained root collaboration messages")
for entry in normal["results"]:
 raw=(B/"gate-initial-v1"/entry["gate"]/"combined.log").read_bytes()
 assert len(raw)==entry["log_bytes"] and sha(raw)==entry["log_sha256"]
for item in fmt["mapping"]:
 assert sha((B/"gate-fmt-v1/before"/item["path"]).read_bytes())==item["before_sha256"]
 assert sha((B/"gate-fmt-v1/after"/item["path"]).read_bytes())==item["after_sha256"]
 assert sha((S/item["path"]).read_bytes())==item["after_sha256"]
with tarfile.open("/private/tmp/hepta-fixed-anchor-independent-review-d01ae8c518bc-v1.tar.gz","r:gz") as t:
 review_count=0
 for m in t:
  if m.isdir():continue
  assert m.isfile() and m.name.startswith("fixed-anchor-9b-static-review-v1/")
  rel=m.name[len("fixed-anchor-9b-static-review-v1/"):]
  assert plan["review/implementation/"+rel][0]==t.extractfile(m).read(),rel
  review_count+=1
 assert review_count==33
O.mkdir()
for name,(data,origin) in sorted(plan.items()):
 p=O/name;p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
 os.chmod(p,0o644)
origins={name:{"origin":origin,"sha256":sha(data),"bytes":len(data)} for name,(data,origin) in sorted(plan.items())}
(O/"SOURCE_ORIGINS.json").write_text(json.dumps(origins,indent=2,sort_keys=True)+"\n")
checks=[]
for name in ["README.md","review/implementation/README.md"]:
 for ref in re.findall(r"\[[^\]]*\]\(([^)]+)\)",(O/name).read_text()):
  if "://" in ref or ref.startswith("#"):continue
  p=(O/name).parent/ref.split("#")[0];assert p.exists(),(name,ref)
  assert p.resolve().is_relative_to(O.resolve()),(name,ref)
  checks.append({"document":name,"target":ref,"exists":True})
(O/"LINK_CHECK.json").write_text(json.dumps({"scope":"Top-level report and independent implementation review Markdown links only","checks":checks},indent=2,sort_keys=True)+"\n")
files=[]
for p in sorted(O.rglob("*")):
 if p.is_file():
  data=p.read_bytes();files.append({"path":p.relative_to(O).as_posix(),"bytes":len(data),"sha256":sha(data)})
manifest={"schema":"hepta.fixed-anchor-state.evidence-bundle.v1","scope":"Bounded fixed original g1 pending state under actual current published g2; no g3 fit/install/new grant.","baseline_codex_tree":final["baseline_codex_tree"],"final_tree":final["final_tree"],"final_codex_tree":final["final_codex_tree"],"file_count_excluding_manifest":len(files),"files":files,"source_paths_verified":13594,"changed_source_paths":7,"new_integration_passed":7,"codec_unit_passed":2,"normal_integration_passed":44,"normal_integration_skipped":2,"normal_codec_filtered":267,"functional_tests_after_fix_or_fmt":False,"created_unix":time.time()}
mp=O/"MANIFEST.json";mp.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
with A.open("xb") as raw:
 with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as gz:
  with tarfile.open(fileobj=gz,mode="w",format=tarfile.PAX_FORMAT) as t:
   for p in sorted(O.rglob("*")):
    if not p.is_file():continue
    data=p.read_bytes();ti=tarfile.TarInfo(O.name+"/"+p.relative_to(O).as_posix())
    ti.size=len(data);ti.mode=0o644;ti.uid=ti.gid=ti.mtime=0;ti.uname=ti.gname="";t.addfile(ti,io.BytesIO(data))
 raw.flush();os.fsync(raw.fileno())
expected={x["path"]:x for x in files};expected["MANIFEST.json"]={"bytes":mp.stat().st_size,"sha256":sha(mp.read_bytes())}
seen=set()
with tarfile.open(A,"r:gz") as t:
 for m in t:
  assert m.isfile() and m.name.startswith(O.name+"/")
  name=m.name[len(O.name)+1:];assert name in expected and name not in seen;seen.add(name)
  data=t.extractfile(m).read();e=expected[name];assert len(data)==e["bytes"] and sha(data)==e["sha256"],name
assert seen==set(expected)
receipt={"schema":"hepta.fixed-anchor-state.evidence-seal.v1","archive_path":str(A),"archive_bytes":A.stat().st_size,"archive_sha256":sha(A.read_bytes()),"bundle_root":str(O),"manifest_path":str(mp),"manifest_sha256":sha(mp.read_bytes()),"files_excluding_manifest":len(files),"archive_regular_members":len(seen),"all_archive_members_read_back_and_sha_verified":True,"report_sha256":sha((O/"README.md").read_bytes()),"final_codex_tree":final["final_codex_tree"],"primary_patch_sha256":final["patch"]["sha256"],"no_compilation_or_tests_during_seal":True}
with R.open("x") as f:json.dump(receipt,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,indent=2))
