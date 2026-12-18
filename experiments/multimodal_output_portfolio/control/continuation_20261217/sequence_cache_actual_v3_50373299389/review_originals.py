import pathlib,json,hashlib,zipfile,xml.etree.ElementTree as ET,collections
root=pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/cache_v3_actual_50373299389");r=root/"originals";gate=r/"gate"
checks=[]
def ck(label,ok):
 checks.append({"label":label,"passed":bool(ok)})
def ident(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
def read(p):return p.read_bytes()
def pin(label,b,expected):
 got=ident(b);ck(label,all(got[k]==expected[k] for k in ("bytes","sha256","git_blob")));return got
zipraw=read(root/"original_artifact.zip")
ck("exact platform ZIP bytes/SHA",len(zipraw)==1461857 and ident(zipraw)["sha256"]=="33c88aafaa4994989a9b620f2df54063310734eba88799c2ada4290469772109")
inventory={}
with zipfile.ZipFile(root/"original_artifact.zip") as z:
 ck("unique ZIP names",len(z.namelist())==len(set(z.namelist())))
 for i in z.infolist():
  if i.is_dir():continue
  b=z.read(i);ck("original ZIP vs extracted "+i.filename,b==read(r/i.filename));inventory[i.filename]=ident(b)
 ck("complete ZIP CRC",z.testzip() is None)
m=json.loads(read(gate/"artifact_manifest.json")); actual={n[5:] for n in inventory if n.startswith("gate/")} - {"artifact_manifest.json"}
ck("manifest covers every gate file excluding itself",set(m["files"])==actual)
for n,p in m["files"].items():pin("manifest "+n,read(gate/n),p)
outer={n for n in inventory if not n.startswith("gate/")}
ck("exact five outer originals",outer=={"workflow_steps.json","workflow_context.json","workflow_metadata.sha256","setup/rustup.stdout","setup/rustup.stderr"})
for line in read(r/"workflow_metadata.sha256").decode().splitlines():
 h,n=line.split(None,1);name=pathlib.PurePosixPath(n.lstrip("*")).name;ck("outer checksum "+name,hashlib.sha256(read(r/name)).hexdigest()==h)
context=json.loads(read(r/"workflow_context.json"));d=json.loads(read(gate/"execution_receipt.json"));cfgpath=next((gate/"engineering").rglob("RUN_ACTIONS.json"));cfg=json.loads(read(cfgpath))
ck("event source base run attempt",context=={"sha":"7c6aef7e557b5397e68ec01f46d9dca82f81df26","run_id":"50373299389","run_attempt":"1","source_commit":"f6c34307bdd884b577783bac6e5617779eaaaae9","format_base":"c3955df63675bcfdb759974d914d585e21980731"})
ck("source contract",cfg["source_commit"]==d["source_commit"]==context["source_commit"] and cfg["source_tree"]==d["source_tree"]=="d0f02b1772c101b8aea870df5e1fe3b1b362dfce" and cfg["base_commit"]==d["format_base"]==context["format_base"] and d["engineering_event_sha"]==context["sha"])
ck("whole two packages",cfg["packages"]==["codex-hepta-infer-core","codex-hepta-infer-worker-host"])
for p in cfg["pins"]:pin("source "+p["path"],read(gate/"source"/p["path"]),p)
for p in cfg["engineering_sources"]:pin("engineering "+p["path"],read(gate/"engineering"/p["path"]),p)
wanted=[dict(p,scope="source") for p in cfg["pins"]]+[dict(p,scope="engineering") for p in cfg["engineering_sources"]]
ck("all verified pins",d["verified_pins"]==wanted)
commands=[]
for i,c in enumerate(d["commands"]):
 raw=read(gate/"logs"/("%02d_%s.json"%(i,c["label"])));ck("command row "+str(i),json.loads(raw)==c)
 for stream in ("stdout","stderr"):pin("command "+str(i)+" "+stream,read(gate/c[stream]["path"]),c[stream])
 ck("owned group gone "+str(i),c.get("group_absent") is True)
 commands.append({k:c[k] for k in ("label","argv","exit_code","state","elapsed_seconds","timeout_seconds","group_absent") if k in c})
for name,s in d["snapshots"].items():
 sr=gate/"stages"/name;ck("snapshot object "+name,json.loads(read(sr/"snapshot.json"))==s)
 ck("snapshot coverage "+name,set(s["files"])=={p["path"] for p in cfg["pins"]})
 ck("empty tracked patch "+name,read(sr/"source.patch")==b"" and s["tracked_changed"]==[] and s["untracked"]==[] and s["pinned_bytes_unchanged"] is True and s["worktree_clean"] is True)
 pin("patch identity "+name,read(sr/"source.patch"),s["patch"])
 for p in cfg["pins"]:
  raw=read(sr/"files"/p["path"]);original=read(gate/"source"/p["path"]);ck("snapshot unchanged "+name+" "+p["path"],raw==original)
  pin("snapshot before "+name+" "+p["path"],original,s["files"][p["path"]]["before"]);pin("snapshot after "+name+" "+p["path"],raw,s["files"][p["path"]]["after"])
xml=read(gate/"junit.xml");pin("JUnit identity",xml,d["junit_original"]);pin("JUnit receipt identity",xml,d["junit"])
tree=ET.fromstring(xml);ts=list(tree.iter("testcase"));pairs=[(t.get("classname"),t.get("name")) for t in ts];ck("unique test identity",len(pairs)==len(set(pairs)))
bad=[t.attrib for t in ts if any(t.find(x) is not None for x in ("failure","error","skipped"))];ck("236 all non-skipped pass",len(ts)==236 and not bad)
suites=[]
for s in tree.iter("testsuite"):
 rows=list(s.findall("testcase"));ck("suite total "+s.get("name",""),int(s.get("tests"))==len(rows) and all(int(s.get(k,0))==0 for k in ("failures","errors","skipped")));suites.append(s.attrib)
required={}
for name in cfg["required_tests"]:
 leaf=name.split("::")[-1];hits=[t for t in ts if t.get("name","").split("::")[-1]==leaf];ck("required singleton "+name,len(hits)==1)
 if len(hits)==1:
  t=hits[0];required[name]={"attributes":t.attrib,"child_tags":[x.tag for x in t]};ck("required exact receipt "+name,required[name]==d["junit"]["required_tests"][name])
ck("seven required cases",len(required)==7)
phase=d["phases"]
ck("CLI and tests completed",all(phase[n]["state"]=="completed" and phase[n]["exit_code"]==0 for n in ("build_codex","just_test")))
ck("test argv exact",phase["just_test"]["argv"][1:]==["test","--locked","-p","codex-hepta-infer-core","-p","codex-hepta-infer-worker-host"])
ck("fix timeout exact",phase["just_fix"]["state"]=="timed_out" and phase["just_fix"]["exit_code"]==143 and phase["just_fix"]["timeout_seconds"]==600 and phase["just_fix"]["timed_out"] is True and phase["just_fix"]["group_absent"] is True)
ck("fmt never started",phase["just_fmt"]=={"exit_code":None,"state":"not_started"})
ck("correct failed overall scope",d["tests_passed"] is True and d["gate_passed"] is False and d["fix_exit_zero"] is False and d["fmt_exit_zero"] is False and d["postprocessed_content_tested"] is False and d["gate_command_replays"]==0)
ck("CLI identity unchanged",d["codex_binary"]["before_test"]==d["codex_binary"]["final"] and d["codex_binary_unchanged"] is True)
stderr=read(gate/"logs/36_just_fix.stderr").decode();errs=[x for x in stderr.splitlines() if x.startswith("error")];ck("only recorded fix error is termination",errs==["error: recipe `fix` was terminated on line 58 by signal 15"])
summary={"schema":"hepta.cache-v3.actual-full-original-review.v1","evidence_consistent":all(x["passed"] for x in checks),"checks":checks,"failed_checks":[x for x in checks if not x["passed"]],"zip":ident(zipraw),"member_count":len(inventory),"uncompressed_bytes":sum(x["bytes"] for x in inventory.values()),"gate_manifest_entries":len(m["files"]),"outer_files":sorted(outer),"member_identities":inventory,"source_commit":d["source_commit"],"source_tree":d["source_tree"],"engineering_event_sha":d["engineering_event_sha"],"source_pin_count":len(cfg["pins"]),"engineering_pin_count":len(cfg["engineering_sources"]),"source_bytes":sum(x["bytes"] for x in cfg["pins"]),"commands":commands,"snapshots":list(d["snapshots"]),"junit":{"identity":ident(xml),"count":len(ts),"bad":bad,"suites":suites,"required":required,"nonstandard_tags":dict(collections.Counter(x.tag for t in ts for x in t if x.tag not in ("system-out","system-err","properties")))},"phases":phase,"limits":d["limits"],"codex_binary":d["codex_binary"],"tests_passed":True,"engineering_gate_passed":False,"fix_completed":False,"fmt_started":False,"source_changes":False,"postprocessed_content_tested":False,"final_capture_complete":d["final_capture_complete"],"resource_observations":{"aggregate_reaped_cpu_seconds":d["aggregate_reaped_cpu_seconds"],"pre_publication_elapsed_seconds":d["pre_publication_elapsed_seconds"],"usage_before_publication":d["usage_before_publication"],"physical_memory_or_aggregate_cpu_limit_claimed":False},"candidate_science_AST_tests_reexecuted_by_receiver":False}
(root/"FULL_REVIEW.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:summary[k] for k in ("evidence_consistent","failed_checks","zip","member_count","uncompressed_bytes","gate_manifest_entries","source_pin_count","engineering_pin_count","source_bytes","tests_passed","engineering_gate_passed","fix_completed","fmt_started","source_changes")}|{"checks":len(checks),"commands":len(commands),"JUnit":len(ts),"required":len(required),"report_identity":ident(read(root/"FULL_REVIEW.json"))}))
if not summary["evidence_consistent"]:raise SystemExit(1)
