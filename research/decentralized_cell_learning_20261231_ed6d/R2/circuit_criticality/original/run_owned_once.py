import hashlib,json,os,resource,shutil,subprocess,sys,time
from pathlib import Path
root=Path("/workspace/scratch/ed6d7ac40131/criticality_switching")
owned=root/"owned-001";owned.mkdir(exist_ok=False)
receipt=json.loads((root/"CONTROLS_AUTHORING_RECEIPT.json").read_text())
pins={}
for item in receipt["files"]:
 data=(root/item["path"]).read_bytes()
 assert len(data)==item["bytes"] and hashlib.sha256(data).hexdigest()==item["sha256"], item["path"]
 pins[item["path"]]=item["sha256"]
assert sys.platform=="linux"
assert shutil.disk_usage(root).free>=32*1024**2
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
args=[sys.executable,"-I",str(root/"fraction_controls.py"),"--output",str(root/"run-001")]
started=time.monotonic_ns()
record={"schema":"hepta.circuit-memory-switching.owned-execution.v1","args":args,"source_pins":pins,"attempt":1,"automatic_retry":False}
try:
 p=subprocess.run(args,cwd=root,capture_output=True,stdin=subprocess.DEVNULL,timeout=40,start_new_session=True)
 (owned/"stdout.log").write_bytes(p.stdout);(owned/"stderr.log").write_bytes(p.stderr)
 record.update(exit_code=p.returncode,reaped=True)
except subprocess.TimeoutExpired as error:
 (owned/"stdout.log").write_bytes(error.stdout or b"");(owned/"stderr.log").write_bytes(error.stderr or b"")
 record.update(status="outer_timeout",outer_timeout_seconds=40,reaped=True)
record["wall_ns"]=time.monotonic_ns()-started
record["source_unchanged"]=all(hashlib.sha256((root/name).read_bytes()).hexdigest()==digest for name,digest in pins.items())
record["result_exists"]=(root/"run-001/RESULTS.json").exists()
(owned/"WRAPPER_STATUS.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record,sort_keys=True),flush=True)
raise SystemExit(0 if record.get("exit_code")==0 and record["source_unchanged"] and record["result_exists"] else 1)
