from pathlib import Path
import os,subprocess,time,datetime,json,hashlib,zipfile,platform
root=Path("/var/tmp/hepta-rsi-1596-recovery/materializer-e3a")
out=Path("/var/tmp/hepta-rsi-1596-recovery/materializer-e3a-review")
run=out/"full_tests_v1";run.mkdir(exist_ok=False)
paths=["codex-rs/hepta-intelligence/src/cell_head_candidate.rs","codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs","codex-rs/hepta-intelligence/src/lib.rs","codex-rs/hepta-neuron/src/cell_head.rs","codex-rs/hepta-neuron/src/cell_head_tests.rs"]
records=[]
with zipfile.ZipFile(run/"TESTED_SOURCE.zip","w",zipfile.ZIP_DEFLATED) as z:
 for path in paths:
  blob=(root/path).read_bytes()
  records.append({"path":path,"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()})
  z.writestr(path,blob)
env=os.environ.copy()
settings={"PATH":"/home/qian-qi/.cargo/bin:"+env.get("PATH",""),"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"2","CARGO_PROFILE_DEV_DEBUG":"0","CARGO_PROFILE_TEST_DEBUG":"0","CARGO_TARGET_DIR":"/var/tmp/hepta-rsi-1596-recovery/production-handoff-4cafa-validation/target"}
env.update(settings)
command=["just","test","-p","codex-hepta-neuron","-p","codex-hepta-intelligence"]
record={"schema":"hepta.cell_head_candidate.test_run.v1","base_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"host":"rog","platform":platform.platform(),"cwd":str(root/"codex-rs"),"command":command,"settings":{k:v for k,v in settings.items() if k!="PATH"},"path_prefix":"/home/qian-qi/.cargo/bin","started_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source_records":records}
for command_name,args in [("rustc",["rustc","--version"]),("just",["just","--version"])]:
 record[command_name]=subprocess.check_output(args,cwd=root/"codex-rs",env=env,text=True).strip()
(run/"STARTED.json").write_text(json.dumps(record,indent=2)+"\n")
start=time.monotonic()
with (run/"stdout.txt").open("wb") as stdout,(run/"stderr.txt").open("wb") as stderr:
 p=subprocess.run(command,cwd=root/"codex-rs",env=env,stdout=stdout,stderr=stderr)
record.update({"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-start,"finished_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
for name in ["stdout.txt","stderr.txt","TESTED_SOURCE.zip"]:
 b=(run/name).read_bytes();record[name]={"size":len(b),"sha256":hashlib.sha256(b).hexdigest()}
(run/"RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
raise SystemExit(p.returncode)
