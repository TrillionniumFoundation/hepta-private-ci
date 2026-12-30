from pathlib import Path
import os,subprocess,time,datetime,json,hashlib,zipfile,platform
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985-review")
run=out/"full_tests_v1";run.mkdir(exist_ok=False)
expected=[{"path":"codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs","size":17116,"sha256":"bf91232168675751c060218c92f6c007535f52ffd983969dbde2f04fe271c87c","git_blob":"ac023d0a7e90ce2bd2a54187382e6f12c92beb81"},{"path":"codex-rs/hepta-neuron/src/cell_head.rs","size":12394,"sha256":"864228d56261c3b5f7a96ee39329f619d0890f130d299e57de224839b1588604","git_blob":"da1df404c04d6967f070272797e180768331fcd8"},{"path":"codex-rs/hepta-neuron/src/cell_head_analysis.rs","size":7878,"sha256":"5cd5ec0d8fdd4d0d81d8e3d22c3cf1ce7f17f993be1c515432a3e27d4c75e461","git_blob":"57b8f34bfbced6b379a7bd3e71b10ca3d343f5e6"},{"path":"codex-rs/hepta-neuron/src/cell_head_analysis_tests.rs","size":12077,"sha256":"e4639f32388b5f8e1e833a5cfce71fb0561862ca2dd86c6778e34bc1368f271d","git_blob":"a24925973ba58c71d085241c7b88f9d2535b76a5"},{"path":"codex-rs/hepta-neuron/src/lib.rs","size":18447,"sha256":"7a8f23651294665d7f07aea5e108ddd3e72ba9f1b6c5675919823ce9bd88adc1","git_blob":"b604c2ce37a58920c7d7cc322a76c644888a2d5f"},{"path":"codex-rs/hepta-neuron/src/shared_encoder.rs","size":11157,"sha256":"5e3e2e179fa5dab20dbc19e4789580b9eca11ddb2281dc6f2a6aac32d9e30095","git_blob":"be0b3f9702ae6362df97235196f04edc4ea0bcea"}]
for item in expected:
 assert hashlib.sha256((root/item["path"]).read_bytes()).hexdigest()==item["sha256"]
paths=[item["path"] for item in expected]+["codex-rs/hepta-neuron/src/cell_head_codec.rs","codex-rs/hepta-intelligence/src/cell_head_candidate.rs"]
records=[]
with zipfile.ZipFile(run/"TESTED_SOURCE.zip","w",zipfile.ZIP_DEFLATED) as z:
 for path in paths:
  blob=(root/path).read_bytes()
  records.append({"path":path,"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()})
  z.writestr(path,blob)
env=os.environ.copy()
settings={"PATH":"/home/qian-qi/.cargo/bin:"+env.get("PATH",""),"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"2","CARGO_PROFILE_DEV_DEBUG":"0","CARGO_PROFILE_TEST_DEBUG":"0","CARGO_TARGET_DIR":"/var/tmp/hepta-rsi-1596-recovery/production-handoff-4cafa-validation/target"}
env.update(settings)
command=["just","test","-p","codex-hepta-neuron","-p","codex-hepta-intelligence","--success-output","immediate"]
record={"schema":"hepta.cell-head-analysis.test-run.v1","base_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"host":"rog","platform":platform.platform(),"cwd":str(root/"codex-rs"),"command":command,"settings":{k:v for k,v in settings.items() if k!="PATH"},"path_prefix":"/home/qian-qi/.cargo/bin","started_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source_records":records}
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
