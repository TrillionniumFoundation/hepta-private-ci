"""Bounded one-shot read-only public-evidence arithmetic audit."""
import hashlib,json,os,resource,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parent
freeze=json.loads((root/"SOURCE_FREEZE_V1.json").read_text())
source=root/"audit_public.py"
raw=source.read_bytes()
assert {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==freeze["audit_source"]
receipt=root/"AUDIT_RUN_RECEIPT.json"
assert not receipt.exists()
allowed=os.sched_getaffinity(0);cpu=min(allowed)
def before():
    os.sched_setaffinity(0,{cpu})
    resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
started=time.monotonic()
p=subprocess.Popen([sys.executable,"-I","-S","-B",str(source)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=before,env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
timed_out=False
try:out,err=p.communicate(timeout=20)
except subprocess.TimeoutExpired:
    timed_out=True;p.kill();out,err=p.communicate()
for name,b in (("audit.stdout.log",out),("audit.stderr.log",err)):
    with (root/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
after=source.read_bytes()
record={"schema":"hepta.persistent-context-public-audit-run.v1","audit_launches":1,"exit_code":p.returncode,"timeout":timed_out,"elapsed_seconds":time.monotonic()-started,"requested_child_limits":{"cpu_affinity":[cpu],"RLIMIT_AS":[134217728,134217728],"wall_seconds":20},"source_unchanged":raw==after,"source_identity":freeze["audit_source"],"new_model_calls":0,"new_root_solves":0,"tensor_deserializations":0,"stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest()}
with receipt.open("x") as f:json.dump(record,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(record,sort_keys=True));print(out.decode());print(err.decode())
sys.exit(0 if p.returncode==0 and not timed_out and raw==after else 1)
