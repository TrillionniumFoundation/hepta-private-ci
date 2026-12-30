from pathlib import Path
import os,subprocess,time,datetime,json,hashlib,zipfile,platform
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-coordinate-511")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-coordinate-511-review")
run=out/"full_tests_v1";run.mkdir(exist_ok=False)
expected=[{"path":"codex-rs/hepta-intelligence/src/cell_head_coordinate.rs","size":13122,"sha256":"74f4659df75500158902535e0d55a7380ed090d7a3a9bfbdb4643c58667d6166","git_blob":"b308f376f41f8d7b45d53c2fcc3499617616702d"},{"path":"codex-rs/hepta-intelligence/src/cell_head_coordinate_evaluation.rs","size":3143,"sha256":"74abf9a1434f4739addd48efce202a7727447640e88d3ae816b50a51b2593b73","git_blob":"bb4a1418dfc0e2ed5e4aff1d3c79648725a681ba"},{"path":"codex-rs/hepta-intelligence/src/cell_head_coordinate_tests.rs","size":15436,"sha256":"77e102f8f4265051de781819f36ce04c087bc73b3e042494af575640b22692d6","git_blob":"3820adf1bcd257e723fd40082f9779a1facb0c90"},{"path":"codex-rs/hepta-intelligence/src/lib.rs","size":14648,"sha256":"7dd8d4ff37b95a76b44def6b6d086d0c5138735a2ea3aef8382007c3a422a070","git_blob":"ac671a01d5dc3008475a416d9c3bb720d4b34999"}]
for item in expected:
 assert hashlib.sha256((root/item["path"]).read_bytes()).hexdigest()==item["sha256"]
paths=[item["path"] for item in expected]+["codex-rs/hepta-neuron/src/head_learning_contract.rs","codex-rs/hepta-neuron/src/cell_head_codec.rs","codex-rs/hepta-neuron/src/cell_head_analysis.rs","codex-rs/hepta-neuron/src/cell_head.rs","codex-rs/hepta-neuron/src/shared_encoder.rs","codex-rs/hepta-intelligence/src/cell_head_candidate.rs"]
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
record={"schema":"hepta.cell-head-coordinate.test-run.v1","base_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"host":"rog","platform":platform.platform(),"cwd":str(root/"codex-rs"),"command":command,"settings":{k:v for k,v in settings.items() if k!="PATH"},"path_prefix":"/home/qian-qi/.cargo/bin","started_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source_records":records}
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
