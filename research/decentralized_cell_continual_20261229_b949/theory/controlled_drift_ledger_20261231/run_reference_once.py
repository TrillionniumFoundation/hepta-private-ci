"""One bounded reference execution with immutable inputs and runtime pins."""
import argparse, hashlib, json, os, platform, resource, signal, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser()
p.add_argument("--source-commit",required=True)
p.add_argument("--output",type=Path,required=True)
a=p.parse_args()
if len(a.source_commit)!=40 or any(c not in "0123456789abcdef" for c in a.source_commit):
    raise ValueError("full source commit")
root=Path(__file__).resolve().parent
manifest_path=root/"SOURCE_MANIFEST.json"
manifest=json.loads(manifest_path.read_text())
runtime=json.loads((root/"RUNTIME_PIN.json").read_text())
names=[x["path"] for x in manifest["files"]]
if not names or len(names)!=len(set(names)) or any(Path(n).is_absolute() or ".." in Path(n).parts for n in names):
    raise ValueError("manifest scope")
before={x["path"]:sha(root/x["path"]) for x in manifest["files"]}
before["SOURCE_MANIFEST.json"]=sha(manifest_path)
if any(before[x["path"]]!=x["sha256"] for x in manifest["files"]):
    raise ValueError("source pin")
executable=Path(sys.executable).resolve()
runtime_before=sha(executable)
if str(executable)!=runtime["executable"] or runtime_before!=runtime["sha256"] or platform.python_version()!=runtime["python"]:
    raise ValueError("new runtime differs")
a.output.mkdir(parents=True,exist_ok=False)
started=time.perf_counter()
started_utc=datetime.now(timezone.utc).isoformat()
def limits():
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_FSIZE,(256*1024,256*1024))
command=[str(executable),"-E","-B",str(root/"check_reference.py")]
child=subprocess.Popen(command,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,preexec_fn=limits)
timed_out=False
try:
    out,err=child.communicate(timeout=30)
except subprocess.TimeoutExpired:
    timed_out=True
    os.killpg(child.pid,signal.SIGKILL)
    out,err=child.communicate()
(a.output/"stdout.log").write_bytes(out)
(a.output/"stderr.log").write_bytes(err)
after={name:sha(root/name) for name in before}
runtime_after=sha(executable)
child_result=None
parse_error=None
try:
    if child.returncode==0 and not timed_out:
        child_result=json.loads(out)
except (ValueError,UnicodeError) as error:
    parse_error=type(error).__name__
result={"source_commit":a.source_commit,"command":command,"started_at_utc":started_utc,
        "ended_at_utc":datetime.now(timezone.utc).isoformat(),
        "source_before":before,"source_after":after,"source_unchanged":before==after,
        "runtime":runtime,"runtime_binary_before":runtime_before,"runtime_binary_after":runtime_after,
        "returncode":child.returncode,"timed_out":timed_out,"output_bytes":len(out)+len(err),
        "output_limit_is_post_execution_check":True,"elapsed_seconds":time.perf_counter()-started,
        "child_result":child_result,"child_json_error":parse_error,
        "stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest(),
        "new_rust_tests":0,"new_models":0,"new_solvers":0,"tests_after_format":False}
result["accepted"]=(child.returncode==0 and not timed_out and before==after
                    and runtime_before==runtime_after and len(out)+len(err)<=256*1024
                    and isinstance(child_result,dict) and child_result.get("status")=="passed")
(a.output/"EXECUTION.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({"accepted":result["accepted"],"elapsed_seconds":result["elapsed_seconds"],"child":child_result}))
raise SystemExit(0 if result["accepted"] else 1)
