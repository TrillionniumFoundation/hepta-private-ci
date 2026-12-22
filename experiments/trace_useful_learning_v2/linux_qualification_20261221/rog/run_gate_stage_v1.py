import hashlib,json,os,resource,shutil,stat,subprocess,sys,time
import xml.etree.ElementTree as ET
from pathlib import Path
BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1")
SOURCE=BASE/"source";PLAN=BASE/"GATE_PLAN_V1.json"
MANIFEST_SHA="c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3"
LOCK_SHA="6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,value):
    with p.open("x") as f:
        json.dump(value,f,ensure_ascii=False,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
def verify_source():
    p=BASE/"input/combined-source-manifest.json"
    if sha(p)!=MANIFEST_SHA:raise RuntimeError("manifest changed")
    expected=json.loads(p.read_text())["entries"];seen=set()
    for directory,dirs,files in os.walk(SOURCE,followlinks=False):
        for name in list(dirs):
            q=Path(directory)/name
            if q.is_symlink():seen.add(q.relative_to(SOURCE).as_posix());dirs.remove(name)
        for name in files:seen.add((Path(directory)/name).relative_to(SOURCE).as_posix())
    if seen!={e["path"] for e in expected}:raise RuntimeError("source path set changed")
    for e in expected:
        q=SOURCE/e["path"];s=q.lstat()
        if stat.S_ISLNK(s.st_mode):data=os.readlink(q).encode();mode="120000"
        elif stat.S_ISREG(s.st_mode):data=q.read_bytes();mode="100755" if s.st_mode&stat.S_IXUSR else "100644"
        else:raise RuntimeError("unexpected source type")
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if mode!=e["mode"] or len(data)!=e["bytes"] or hashlib.sha256(data).hexdigest()!=e["sha256"] or blob!=e["git_blob_sha1"]:
            raise RuntimeError("source entry changed: "+e["path"])
    return len(expected)
if len(sys.argv)!=2:raise SystemExit("usage: run_gate_stage_v1.py STAGE")
stage=sys.argv[1];plan=json.loads(PLAN.read_text());commands=plan["commands"]
idx=next((i for i,c in enumerate(commands) if c["id"]==stage),None)
if idx is None:raise SystemExit("unknown stage")
command=commands[idx];logs=BASE/"logs";logs.mkdir(exist_ok=True);prefix=stage+"-attempt1"
if any((logs/(prefix+s)).exists() for s in ["-start.json",".log",".json"]):
    raise SystemExit("attempt has evidence; no automatic replay")
if idx:
    prior=logs/(commands[idx-1]["id"]+"-attempt1.json")
    if not prior.is_file():raise SystemExit("preceding final receipt absent")
    prev=json.loads(prior.read_text())
    if prev["exit_code"]!=0 or not prev["nextest_summary_observed"]:raise SystemExit("preceding stage incomplete")
ready=json.loads((BASE/"TOOLS_DEPENDENCIES_READY_V1.json").read_text())
if not ready["completed"] or not ready["all_registry_checksums_match"] or not ready["all_git_revisions_present"]:
    raise SystemExit("dependencies not verified")
preflight_start=time.time();entries=verify_source()
if sha(SOURCE/"codex-rs/Cargo.lock")!=LOCK_SHA:raise SystemExit("Cargo.lock changed")
for name,key in [("just","just_sha256"),("cargo-nextest","nextest_sha256")]:
    if sha(Path(plan["tool_bin"])/name)!=plan["tool_pins"][key]:raise SystemExit("test tool changed")
cli=Path(plan["cli_path"]);cli_sha=sha(cli)
if cli_sha!=plan["cli_origin"]["sha256"]:raise SystemExit("real CLI changed")
env=os.environ.copy()
env.update({"PATH":plan["tool_bin"]+":"+str(Path.home()/".cargo/bin")+":/usr/local/bin:/usr/bin:/bin",
"RUSTUP_TOOLCHAIN":plan["rust_toolchain"],"CARGO_HOME":plan["cargo_home"],
"CARGO_TARGET_DIR":plan["cargo_target"],"CARGO_BUILD_JOBS":str(plan["cargo_build_jobs"]),
"TMPDIR":plan["temporary_root"],"HEPTA_COGNITIVE_TEST_CODEX_EXE":str(cli)})
tmp=Path(plan["temporary_root"]);tmp.mkdir(mode=0o700,parents=True,exist_ok=True)
if tmp.resolve()!=tmp:raise SystemExit("TMPDIR must be canonical")
target=Path(plan["cargo_target"]);target_existed=target.exists();target.mkdir(exist_ok=True)
record={"schema":"rog_independent_linux_gate_stage_v1","host":"rog","stage":stage,"attempt":1,
"argv":command["argv"],"cwd":str(SOURCE/"codex-rs"),"parent_pid":os.getpid(),
"source_tree":plan["source_tree"],"manifest_sha256":MANIFEST_SHA,"verified_source_entries_before":entries,
"cargo_lock_sha256_before":LOCK_SHA,"gate_plan_sha256":sha(PLAN),"runner_sha256":sha(Path(__file__)),
"preflight_wall_seconds":time.time()-preflight_start,"target_existed_before_stage":target_existed,
"explicit_environment":{k:env[k] for k in ["PATH","RUSTUP_TOOLCHAIN","CARGO_HOME","CARGO_TARGET_DIR","CARGO_BUILD_JOBS","TMPDIR","HEPTA_COGNITIVE_TEST_CODEX_EXE"]},
"inherited_build_overrides":{k:env.get(k) for k in ["RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","RUSTUP_HOME"]},
"sandbox_marker_presence":{k:k in env for k in ["CODEX_SANDBOX_NETWORK_DISABLED","CODEX_SANDBOX"]},
"cli_binding":{"path":str(cli),"bytes":cli.stat().st_size,"sha256":cli_sha,"origin":plan["cli_origin"]},
"normal_entry":"Unchanged repository just test. Desktop-built exact-source real CLI explicitly bound, not a harness. No cargo test.",
"previous_cancelled_attempt":plan["previous_attempt"]}
log=logs/(prefix+".log");started=time.time();usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
record["started_unix_s"]=started;record["log_path"]=str(log)
write(logs/(prefix+"-start.json"),record)
print(json.dumps({"event":"stage_start","host":"rog","stage":stage,"argv":command["argv"],"log":str(log)}),flush=True)
with log.open("xb") as output:
    child=subprocess.Popen(command["argv"],cwd=SOURCE/"codex-rs",env=env,stdout=output,stderr=subprocess.STDOUT)
    record["child_pid"]=child.pid;exit_code=child.wait();output.flush();os.fsync(output.fileno())
usage=resource.getrusage(resource.RUSAGE_CHILDREN);text=log.read_text(errors="replace")
record.update({"exit_code":exit_code,"ended_unix_s":time.time(),"wall_seconds":time.time()-started,
"child_user_cpu_seconds":usage.ru_utime-usage0.ru_utime,"child_system_cpu_seconds":usage.ru_stime-usage0.ru_stime,
"child_max_rss_kib":usage.ru_maxrss,"log_bytes":log.stat().st_size,"log_sha256":sha(log),
"cargo_lock_sha256_after":sha(SOURCE/"codex-rs/Cargo.lock"),
"nextest_summary_observed":"Summary [" in text or "Summary " in text,
"evidence_marker_lines":[line for line in text.splitlines() if any(s in line for s in [
"HEPTA_SEQUENCE_PROVIDER_EVIDENCE","HEPTA_ASYNC_HOST_EVIDENCE","HEPTA_CELL_ASYNC_INPUT",
"RESTORE_PROCESS_EVIDENCE","CIRCUIT_RESTORE_PROCESS_EVIDENCE"])],"log_tail":text.splitlines()[-30:]})
junit=target/"nextest/local/junit.xml"
if junit.is_file() and junit.stat().st_mtime>=started:
    saved=logs/(prefix+".junit.xml")
    with junit.open("rb") as a,saved.open("xb") as b:shutil.copyfileobj(a,b)
    record["junit_artifact"]={"path":str(saved),"bytes":saved.stat().st_size,"sha256":sha(saved)}
    try:
        xml=ET.parse(saved)
        cases=[{"name":e.attrib.get("name"),"classname":e.attrib.get("classname"),
        "skipped":e.find("skipped") is not None,
        "failed":e.find("failure") is not None or e.find("error") is not None} for e in xml.iter("testcase")]
        record["junit_summary"]={"tests":len(cases),"failed":sum(c["failed"] for c in cases),
        "skipped":sum(c["skipped"] for c in cases),"cases":cases}
    except Exception as error:record["junit_parse_error"]=repr(error)
write(logs/(prefix+".json"),record)
print(json.dumps({"event":"stage_finish","stage":stage,"exit_code":exit_code,
"wall_seconds":record["wall_seconds"],"log_bytes":record["log_bytes"],"log_sha256":record["log_sha256"],
"nextest_summary_observed":record["nextest_summary_observed"],
"junit_counts":{k:v for k,v in record.get("junit_summary",{}).items() if k!="cases"}},indent=2),flush=True)
sys.exit(exit_code)
