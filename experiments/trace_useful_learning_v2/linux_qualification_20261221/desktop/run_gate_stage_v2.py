import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import xml.etree.ElementTree as ET
import subprocess
import sys
import time

BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
SOURCE=BASE/"source"
PLAN=BASE/"GATE_PLAN_V1.json"
LOCK_SHA="6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c"
MANIFEST_SHA="c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3"

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def immutable_write(p,value):
    with p.open("x") as out:
        json.dump(value,out,ensure_ascii=False,indent=2)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())

if len(sys.argv) not in (2,3):
    raise SystemExit("usage: run_gate_stage_v1.py STAGE [ATTEMPT]")
stage=sys.argv[1]
attempt=int(sys.argv[2]) if len(sys.argv)==3 else 1
if attempt<1 or attempt>9:
    raise SystemExit("invalid bounded attempt")
plan=json.loads(PLAN.read_text())
command=next((x for x in plan["commands"] if x["id"]==stage),None)
if command is None:
    raise SystemExit("unknown stage")
if digest(BASE/"input/combined-source-manifest.json")!=MANIFEST_SHA:
    raise SystemExit("manifest identity changed")
if digest(SOURCE/"codex-rs/Cargo.lock")!=LOCK_SHA:
    raise SystemExit("Cargo.lock identity changed")
installed=json.loads((BASE/"source-installation-verification-v2.json").read_text())
if installed["actual_tree"]!=plan["source_tree"] or not installed["path_type_mode_blob_sha256_all_equal"]:
    raise SystemExit("source installation not verified")
env=os.environ.copy()
env.update({
"PATH":"/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin",
"RUSTUP_TOOLCHAIN":plan["rust_toolchain"],
"CARGO_TARGET_DIR":plan["cargo_target"],
"CARGO_BUILD_JOBS":str(plan["cargo_build_jobs"]),
"TMPDIR":plan["temporary_root"]
})
temporary=Path(plan["temporary_root"])
temporary.mkdir(mode=0o700,parents=True,exist_ok=True)
if temporary.resolve()!=temporary:
    raise SystemExit("temporary root must be canonical")
(Path(plan["cargo_target"])).mkdir(parents=True,exist_ok=True)
logs=BASE/"logs"
logs.mkdir(exist_ok=True)
prefix=f"{stage}-attempt{attempt}"
log_path=logs/(prefix+".log")
result_path=logs/(prefix+".json")
cli=Path(plan["cargo_target"])/"debug/codex"
cli_binding=None
if command["kind"]=="test":
    receipts=sorted(logs.glob("cli-build-attempt*.json"))
    if not receipts:
        raise SystemExit("source CLI build receipt missing")
    build=json.loads(receipts[-1].read_text())
    if build["exit_code"]!=0 or not build.get("cli_artifact") or not cli.is_file():
        raise SystemExit("source CLI build did not succeed")
    if digest(cli)!=build["cli_artifact"]["sha256"]:
        raise SystemExit("built CLI changed")
    cli_binding=build["cli_artifact"]
    env["HEPTA_COGNITIVE_TEST_CODEX_EXE"]=str(cli)
started=time.time()
resource_before=resource.getrusage(resource.RUSAGE_CHILDREN)
record={
"schema":"hepta_linux_combination_gate_stage_v1","stage":stage,"attempt":attempt,
"kind":command["kind"],"argv":command["argv"],"cwd":str(SOURCE/"codex-rs"),
"source_tree":plan["source_tree"],"manifest_sha256":MANIFEST_SHA,"cargo_lock_sha256_before":LOCK_SHA,
"gate_plan_sha256":digest(PLAN),"runner_sha256":digest(Path(__file__)),
"parent_pid":os.getpid(),"started_unix_s":started,"log_path":str(log_path),
"explicit_environment":{k:env[k] for k in ["PATH","RUSTUP_TOOLCHAIN","CARGO_TARGET_DIR","CARGO_BUILD_JOBS","TMPDIR"]},
"inherited_build_overrides":{k:env.get(k) for k in ["RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","CARGO_HOME","RUSTUP_HOME"]},
"sandbox_marker_presence":{k:k in env for k in ["CODEX_SANDBOX_NETWORK_DISABLED","CODEX_SANDBOX"]},
"cli_binding":cli_binding,
"normal_entry":"cargo build for the real CLI; repository just test for all tests; no cargo test"}
immutable_write(logs/(prefix+"-start.json"),record)
print(json.dumps({"event":"stage_start","stage":stage,"attempt":attempt,"argv":command["argv"],"log":str(log_path)}),flush=True)
with log_path.open("xb") as log:
    child=subprocess.Popen(command["argv"],cwd=SOURCE/"codex-rs",env=env,stdout=log,stderr=subprocess.STDOUT)
    record["child_pid"]=child.pid
    exit_code=child.wait()
    log.flush()
    os.fsync(log.fileno())
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
record.update({
"exit_code":exit_code,"ended_unix_s":time.time(),"wall_seconds":time.time()-started,
"child_user_cpu_seconds":usage.ru_utime-resource_before.ru_utime,
"child_system_cpu_seconds":usage.ru_stime-resource_before.ru_stime,
"log_bytes":log_path.stat().st_size,"log_sha256":digest(log_path),
"cargo_lock_sha256_after":digest(SOURCE/"codex-rs/Cargo.lock")
})
if stage=="cli-build" and exit_code==0:
    record["cli_artifact"]={"path":str(cli),"bytes":cli.stat().st_size,"sha256":digest(cli),"elf_magic":cli.open("rb").read(4).hex(),"source_tree":plan["source_tree"]}
if command["kind"]=="test":
    junit=Path(plan["cargo_target"])/"nextest/local/junit.xml"
    if junit.is_file() and junit.stat().st_mtime>=started:
        saved=logs/(prefix+".junit.xml")
        with junit.open("rb") as source_junit, saved.open("xb") as output:
            shutil.copyfileobj(source_junit,output)
            output.flush()
            os.fsync(output.fileno())
        record["junit_artifact"]={"path":str(saved),"bytes":saved.stat().st_size,"sha256":digest(saved)}
        try:
            xml=ET.parse(saved)
            suites=[{"name":e.attrib.get("name"),"tests":e.attrib.get("tests"),"failures":e.attrib.get("failures"),"errors":e.attrib.get("errors"),"skipped":e.attrib.get("skipped")} for e in xml.iter("testsuite")]
            cases=[{"name":e.attrib.get("name"),"classname":e.attrib.get("classname"),"skipped":e.find("skipped") is not None,"failed":e.find("failure") is not None or e.find("error") is not None} for e in xml.iter("testcase")]
            record["junit_summary"]={"suites":suites,"cases":cases}
        except Exception as error:
            record["junit_parse_error"]=str(error)
    else:
        record["junit_artifact"]=None
        record["junit_note"]="No fresh JUnit produced by this attempt; compile failures are not reported as test results."
immutable_write(result_path,record)
print(json.dumps({"event":"stage_complete","stage":stage,"attempt":attempt,"exit_code":exit_code,"wall_seconds":record["wall_seconds"],"result":str(result_path),"log_sha256":record["log_sha256"]}),flush=True)
if record["cargo_lock_sha256_after"]!=LOCK_SHA:
    raise SystemExit("Cargo.lock changed during stage")
raise SystemExit(exit_code)

