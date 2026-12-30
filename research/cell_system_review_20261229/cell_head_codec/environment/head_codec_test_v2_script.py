from pathlib import Path
import os,subprocess,time,datetime,json,hashlib,zipfile,platform
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-codec-db82-review")
run=out/"full_tests_v2";run.mkdir(exist_ok=False)
expected=[{"path":"codex-rs/hepta-intelligence/src/cell_head_candidate_tests.rs","size":15987,"sha256":"2a49d363e215a6a09de219280ca3c2f2c8ff40241f2c98595dafa73e8b27f834","git_blob":"30902d05fefa6f3e4af89676e5951d9dd8767767"},{"path":"codex-rs/hepta-neuron/src/cell_head_codec.rs","size":5101,"sha256":"834c9b0bb527f408b7442c40fbb27774b1a6f0e438768a93cb93d9b11c5b546f","git_blob":"d496e8fc13341cb843a99da0c459910a2f337ba8"},{"path":"codex-rs/hepta-neuron/src/cell_head_codec_tests.rs","size":6438,"sha256":"e70ea9192dcd3895628f3660fece11ff9162340a04d302bfa3ed9c60d3a91126","git_blob":"52c0ab61f913270351d8f35cc47537490ad600bf"},{"path":"codex-rs/hepta-neuron/src/lib.rs","size":18216,"sha256":"d27274f3b4b99a4f1fc9c0659d27c262545560183339c255c8cccbeb767bcfaf","git_blob":"460151dbc2521105b5242473e028296b9d4b5c02"},{"path":"codex-rs/hepta-neuron/tests/cell_head_codec_allocation_probe.rs","size":5572,"sha256":"7b634163f336c12a6c7f813b8f7e260d3fd49d0c63b2b62ee19d03ff77efd105","git_blob":"f1cf47828e9fc735b8ac0293db2d92f6f4b37734"}]
for item in expected:
 assert hashlib.sha256((root/item["path"]).read_bytes()).hexdigest()==item["sha256"]
paths=[item["path"] for item in expected]+["codex-rs/hepta-neuron/src/cell_head.rs","codex-rs/hepta-intelligence/src/cell_head_candidate.rs"]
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
record={"schema":"hepta.cell-head-codec.test-run.v1","base_commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"host":"rog","platform":platform.platform(),"cwd":str(root/"codex-rs"),"command":command,"settings":{k:v for k,v in settings.items() if k!="PATH"},"path_prefix":"/home/qian-qi/.cargo/bin","started_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source_records":records}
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
