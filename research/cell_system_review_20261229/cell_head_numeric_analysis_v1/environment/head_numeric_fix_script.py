from pathlib import Path
import os,subprocess,time,json,hashlib,datetime
root=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985")
out=Path("/var/tmp/hepta-rsi-1596-recovery/head-numeric-76985-review")/"fix_v1";out.mkdir(exist_ok=False)
env=os.environ.copy();env.update({"PATH":"/home/qian-qi/.cargo/bin:"+env.get("PATH",""),"RUSTUP_TOOLCHAIN":"1.96.0","CARGO_BUILD_JOBS":"2","CARGO_PROFILE_DEV_DEBUG":"0","CARGO_PROFILE_TEST_DEBUG":"0","CARGO_TARGET_DIR":"/var/tmp/hepta-rsi-1596-recovery/production-handoff-4cafa-validation/target"})
command=["just","fix","-p","codex-hepta-neuron","-p","codex-hepta-intelligence","--lib"]
show=subprocess.run(["just","--show","fix"],cwd=root/"codex-rs",env=env,capture_output=True)
(out/"recipe.txt").write_bytes(show.stdout+show.stderr)
start=time.monotonic()
with (out/"stdout.txt").open("wb") as stdout,(out/"stderr.txt").open("wb") as stderr:
 p=subprocess.run(command,cwd=root/"codex-rs",env=env,stdout=stdout,stderr=stderr)
record={"command":command,"cwd":str(root/"codex-rs"),"exit_code":p.returncode,"elapsed_seconds":time.monotonic()-start,"finished_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"files":{}}
for name in ["recipe.txt","stdout.txt","stderr.txt"]:
 blob=(out/name).read_bytes();record["files"][name]={"size":len(blob),"sha256":hashlib.sha256(blob).hexdigest()}
record["status"]=subprocess.check_output(["git","status","--short"],cwd=root,text=True)
(out/"RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record))
raise SystemExit(p.returncode)
