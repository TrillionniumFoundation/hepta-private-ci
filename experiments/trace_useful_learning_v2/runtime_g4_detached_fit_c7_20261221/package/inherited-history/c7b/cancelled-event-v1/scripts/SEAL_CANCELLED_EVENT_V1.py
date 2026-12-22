import pathlib,json,hashlib,os,subprocess,re,time,shutil
root=pathlib.Path("/private/tmp/hepta-readout-g4-authorization-d01ae8c518bc-v1");src=root/"source";out=root/"cancelled-event-v1";out.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
job="1a29d0a8499-d253-9241";jobdir=pathlib.Path("/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs")/job
origins={}
def cp(path,rel):
 assert path.is_file() and not path.is_symlink(),str(path)
 raw=path.read_bytes();dest=out/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw);origins[rel]=str(path)
 return raw
for name in ["cancel-request.json","child.json","exit.json","exit.witness.json","launch.json","owner-intent.json","request.json","started.json","stderr.log","stdout.log"]:
 cp(jobdir/name,"authority/"+name)
exit_state=json.loads((out/"authority/exit.json").read_bytes());cancel=json.loads((out/"authority/cancel-request.json").read_bytes());started=json.loads((out/"authority/started.json").read_bytes())
assert exit_state["cancelled"] and exit_state["exit_code"]==-15 and not exit_state["timed_out"]
assert cancel["job_id"]==job and cancel["launch_nonce"]==exit_state["launch_nonce"]==started["launch_nonce"]
witness=json.loads((out/"authority/exit.witness.json").read_bytes());assert witness["exit_sha256"]==sha((out/"authority/exit.json").read_bytes())
for name in ["START.json","FULL_SOURCE_MANIFEST.json","OBSERVED_C6_TARGET_RETIREMENT.json","gate.log"]:
 cp(root/"gate-attempt2"/name,"gate/"+name)
log=(out/"gate/gate.log").read_bytes();stdout=(out/"authority/stdout.log").read_bytes()
assert log in stdout and stdout.endswith(log)
assert not (root/"gate-attempt2/RESULT.json").exists()
mb=cp(root/"candidate-v1/FULL_SOURCE_MANIFEST.json","source/FULL_SOURCE_MANIFEST.json");assert sha(mb)=="04ae84f8d979d78de913f02ffb2012ed4f273980a96147eafd88db07a8d7f09f"
full=json.loads(mb);changes=[];mode_changes=[]
for e in full["files"]:
 p=src/e["path"];raw=os.fsencode(os.readlink(p)) if e["mode"]=="120000" else p.read_bytes()
 if sha(raw)!=e["sha256"] or len(raw)!=e["bytes"]:changes.append(e["path"])
 if e["mode"]!="120000" and bool(p.stat().st_mode&0o111)!=(e["mode"]=="100755"):mode_changes.append(e["path"])
assert not changes and not mode_changes,(changes,mode_changes)
env=dict(os.environ,GIT_NO_LAZY_FETCH="1")
def git(*args):
 p=subprocess.run(["/usr/bin/git",*args],cwd=src,env=env,capture_output=True,timeout=120);assert p.returncode==0,(args,p.stderr);return p.stdout
assert git("write-tree").decode().strip()==full["tree"]
assert git("rev-parse",full["tree"]+":codex-rs").decode().strip()==full["codex_tree"]
assert set(git("ls-files","-z").decode().split("\0"))-{""}=={e["path"] for e in full["files"]}
assert not git("diff","--name-only")
untracked=git("ls-files","--others","--exclude-standard","-z").decode().split("\0");assert untracked==[""],untracked
cp(root/"candidate-v1/MANIFEST.json","source/MANIFEST.json")
cp(root/"candidate-v1/candidate.patch","source/candidate.patch")
for e in json.loads((root/"candidate-v1/MANIFEST.json").read_bytes())["files"]:
 cp(root/"candidate-v1/source"/e["path"],"source/after/"+e["path"])
for name in ["C7B_PROTOCOL_DRAFT_V1.md","IMPLEMENTATION_BOUNDARIES_V1.md","GATE_ATTEMPT2.py"]:
 cp(root/name,"protocol/"+name)
for name in ["PROTOCOL.md","OBSERVATION.json"]:
 cp(root/"resource-recovery-v1"/name,"resource/"+name)

cases=[]
for i,line in enumerate(log.decode().splitlines()):
 m=re.match(r"\s*(?:TRY\s+(\d+)\s+)?(PASS|FAIL)\s+\[[^\]]+\]\s+\([^)]+\)\s+(\S+)\s+(\S+)\s*$",line)
 if m:cases.append({"line":i+1,"try":int(m.group(1)) if m.group(1) else 1,"outcome":m.group(2),"binary":m.group(3),"case":m.group(4)})
last={e["case"]:e["outcome"] for e in cases}
assert len(last)==47 and set(last.values())=={"PASS"}
assert not re.search(r"^\s*Summary\s+\[",log.decode(),re.M)
assert not any("::source_admission::" in name for name in last)
header=next(line for line in log.decode().splitlines() if "Starting " in line and " tests across " in line)
assert "95 tests across 1 binary (4 tests skipped)" in header,header
junit=src/"codex-rs/target/nextest/local/junit.xml"
if junit.exists():cp(junit,"gate/junit.observed.xml")
target=root/"target-c7b-rust196-main"
markers=[str(p) for base in [root,src,target,target/"debug"] if base.is_dir() for p in base.glob("GENERATED*")]
ps=subprocess.run(["/bin/ps","-axo","pid=,ppid=,pgid=,comm="],capture_output=True,text=True,timeout=20)
assert ps.returncode==0,ps.stderr
rows=[]
for line in ps.stdout.splitlines():
 parts=line.split(maxsplit=3)
 if len(parts)==4:rows.append({"pid":int(parts[0]),"ppid":int(parts[1]),"pgid":int(parts[2]),"name":parts[3]})
known={started["supervisor_pid"],json.loads((jobdir/"child.json").read_bytes())["pid"]}
found=[]
for row in rows:
 if row["pid"] in known or row["ppid"] in known or row["pgid"] in known:
  found.append(row);known.add(row["pid"])
rust=[r for r in rows if pathlib.Path(r["name"]).name in ["cargo","rustc","cargo-nextest","rustdoc","clippy-driver","rustfmt"]]
report={
"schema":"hepta.c7b.cancelled-event.v1","job_id":job,"exit_code":-15,"cancelled":True,"timed_out":False,
"cancel_request_present":True,"cancel_request_keys":sorted(cancel),"requester_or_reason_not_recorded":True,
"reported_cancel_cause":"native matching cancel-request exists; no actor/reason attribution",
"source_tree":full["tree"],"codex_tree":full["codex_tree"],"source_count":full["count"],"source_bytes":full["bytes"],
"all_source_bytes_and_modes_unchanged":True,"git_index_and_manifest_path_sets_equal":True,"unexpected_untracked_source_paths":[],
"completed_last_outcome_by_case":last,"raw_case_records":cases,"active_tests_declared":95,"completed_pass":47,
"remaining_active_without_completed_outcome":48,"new_c7b_completed_cases":0,"default_ignored_helpers":4,"actual_start_header":header,
"no_complete_summary":True,"runner_RESULT_missing":True,"junit_observed":junit.exists(),
"stdout_bytes":len(stdout),"stdout_sha256":sha(stdout),"gate_log_bytes":len(log),"gate_log_sha256":sha(log),
"supervisor_interval_seconds":(exit_state["at_unix_ms"]-started["at_unix_ms"])/1000,
"supervisor_interval_scope":"authoritative supervisor lifetime, includes preflight/build/partial tests; not isolated test wall",
"child_cpu_and_peak_memory_not_persisted":True,
"target_exists_at_observation":target.is_dir(),"current_generated_markers":markers,
"observed_survivors_of_known_job_process_group":found,"other_current_rust_names":rust,
"observed_unix_ns":time.time_ns(),"no_restart_or_signal_or_fix_fmt":True,"qualification":"incomplete, not PASS"}
raw=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode();(out/"REPORT.json").write_bytes(raw)
(root/"SEAL_CANCELLED_EVENT_V1.py").write_text(__source__);cp(root/"SEAL_CANCELLED_EVENT_V1.py","scripts/SEAL_CANCELLED_EVENT_V1.py")
entries=[]
for p in sorted(out.rglob("*")):
 if p.is_file():
  b=p.read_bytes();rel=p.relative_to(out).as_posix()
  entries.append({"path":rel,"bytes":len(b),"sha256":sha(b),"origin":origins.get(rel,"derived readonly index, no new test")})
manifest={"schema":"hepta.c7b.cancelled-evidence-manifest.v1","count":len(entries),"files":entries}
raw_manifest=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode();(out/"MANIFEST.json").write_bytes(raw_manifest)
print(json.dumps({"path":str(out),"report_sha256":sha(raw),"manifest_sha256":sha(raw_manifest),"source_count":full["count"],"passed":len(last),"target_exists":target.is_dir(),"markers":markers,"survivors":found,"current_rust_names":rust},sort_keys=True))
