"""Download exact public source blobs, then run one bounded structural control."""
import base64,hashlib,json,os,platform,resource,signal,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
START=time.monotonic();CPU=time.process_time()
def canon(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
protocol=json.loads((ROOT/"PROTOCOL.json").read_bytes())
for name,expected in protocol["source_files"].items():
 if pin((ROOT/name).read_bytes())!=expected:raise ValueError("qualification source identity "+name)
manifest_raw=(ROOT/"SOURCES.json").read_bytes()
if pin(manifest_raw)!=protocol["original_source_manifest"]:raise ValueError("original manifest identity")
manifest=json.loads(manifest_raw);bundle=ROOT/"original_bundle";bundle.mkdir(exist_ok=False)
with (bundle/"SOURCES.json").open("xb") as h:h.write(manifest_raw)
sources={};readbacks=[]
for role in protocol["structural_source_roles"]:
 member=next(p for p in manifest["original_files"] if Path(p["path"]).stem==role)
 url="https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/"+member["git_blob_sha"]
 request=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"hepta-source-structural-qualification"})
 with urllib.request.urlopen(request,timeout=30) as response:payload=response.read(1<<20)
 document=json.loads(payload)
 if document["sha"]!=member["git_blob_sha"] or document["encoding"]!="base64":raise ValueError("public Git blob identity")
 raw=base64.b64decode(document["content"])
 if pin(raw)!={k:member[k] for k in ("bytes","sha256")}:raise ValueError("public source complete bytes")
 path=bundle/member["path"];path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb") as h:h.write(raw)
 sources[role]={"path":str(path),**pin(raw)}
 readbacks.append({"role":role,"git_blob_sha":member["git_blob_sha"],**pin(raw)})
bindings={"schema":"hepta-structural-source-ci-bindings-v1","sources":sources,
 "original_manifest":{"path":str(bundle/"SOURCES.json"),**pin(manifest_raw)},
 "numeric_receipt_mode":"EXPECTED_EXTERNAL_PIN_ONLY","numerical_certificate":protocol["expected_external_numeric_certificate"]}
with (ROOT/"INPUT_BINDINGS.json").open("xb") as h:h.write(canon(bindings))
with (ROOT/"PUBLIC_SOURCE_READBACKS.json").open("xb") as h:h.write(canon(readbacks))
before=resource.getrusage(resource.RUSAGE_CHILDREN);run_wall=time.monotonic();timed=False
def limits():
 resource.setrlimit(resource.RLIMIT_CPU,(20,21));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
with (ROOT/"CONTROL_STDOUT.log").open("xb") as out,(ROOT/"CONTROL_STDERR.log").open("xb") as err:
 child=subprocess.Popen([sys.executable,"-B",str(ROOT/"structural_totality_checker.py")],stdout=out,stderr=err,env=env,start_new_session=True,preexec_fn=limits)
 try:child.wait(timeout=30)
 except subprocess.TimeoutExpired:timed=True;os.killpg(child.pid,signal.SIGKILL);child.wait()
after=resource.getrusage(resource.RUSAGE_CHILDREN)
child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;child_wall=time.monotonic()-run_wall
result_path=ROOT/"control_execution_v1/PUBLIC_RESULT.json"
result=json.loads(result_path.read_bytes()) if result_path.is_file() else None
gate=not timed and child_cpu<=20 and child_wall<=30
qualified=child.returncode==0 and gate and result is not None and result["status"]=="PASS_SOURCE_PINNED_STRUCTURAL_CONTROLS"
receipt={"schema":"hepta-public-structural-ci-owner-v1","status":"STRUCTURAL_CONTROLS_QUALIFIED" if qualified else "FAILED_RETAINED_PREFIX",
 "commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"protocol":pin((ROOT/"PROTOCOL.json").read_bytes()),
 "full_child_cpu_seconds":child_cpu,"child_wall_seconds":child_wall,"cost_gate_pass":gate,"returncode":child.returncode,"timed_out":timed,
 "whole_runner_cpu_seconds":time.process_time()-CPU+child_cpu,"whole_runner_wall_seconds":time.monotonic()-START,
 "python":platform.python_version(),"machine":platform.machine(),"result":pin(result_path.read_bytes()) if result_path.is_file() else None,
 "numeric_receipt_read":False,"actual_checkpoints_read":0,"scientific_worlds":0,"entropy_draws":0,"model_forwards":0}
for name,expected in protocol["source_files"].items():
 if pin((ROOT/name).read_bytes())!=expected:raise ValueError("qualification source changed "+name)
with (ROOT/"PUBLIC_CI_RECEIPT.json").open("xb") as h:h.write(canon(receipt))
print(json.dumps(receipt,sort_keys=True),flush=True)
print((ROOT/"CONTROL_STDOUT.log").read_text(),end="",flush=True)
if (ROOT/"CONTROL_STDERR.log").stat().st_size:print((ROOT/"CONTROL_STDERR.log").read_text()[-12000:],file=sys.stderr,flush=True)
sys.exit(0 if qualified else 2)
