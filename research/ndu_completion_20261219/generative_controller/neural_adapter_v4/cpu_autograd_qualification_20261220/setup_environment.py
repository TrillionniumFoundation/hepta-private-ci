"""Install only an isolated CPU environment; no tensor/model execution."""
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

started=time.perf_counter()
root=Path.home()/"HeptaRuntimeTasks"/"ndu-v4-cpu-qualification-20261220-cbdf"
assert sys.version_info[:2]==(3,12),"observed Desktop Python version changed"
assert importlib.util.find_spec("venv") and importlib.util.find_spec("ensurepip")
assert not root.exists(),"refuse to replace an existing environment"
assert shutil.disk_usage(Path.home()).free>=4*1024**3,"need at least 4 GiB free"
root.mkdir(parents=True,exist_ok=False)
receipt={"schema":"hepta.ndu.v4.cpu-environment-setup.v1","complete":False,
 "started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
 "python":sys.version,"python_executable":sys.executable,
 "source_sha256":hashlib.sha256(sys.orig_argv[2].encode()).hexdigest(),
 "private_root":str(root),"steps":[],"torch_imported":False,
 "qualification_executed":False,"model_weights_downloaded":False,
 "original_cloud_request_touched":False}
environment=dict(os.environ)
for key in tuple(environment):
 if key.startswith("PIP_") or key in ("PYTHONPATH","PYTHONHOME"):environment.pop(key,None)
environment.update(PIP_CONFIG_FILE=os.devnull,PIP_NO_CACHE_DIR="1",PYTHONDONTWRITEBYTECODE="1",CUDA_VISIBLE_DEVICES="")
log_path=root/"SETUP.log"

def retain():
 raw=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
 temp=root/"SETUP_RECEIPT.json.tmp"
 temp.write_bytes(raw)
 os.replace(temp,root/"SETUP_RECEIPT.json")

def run_step(name,argv,timeout):
 row={"name":name,"argv":argv,"completed":False}
 receipt["steps"].append(row);retain()
 print(json.dumps({"event":"setup_step_started","name":name}),flush=True)
 before=time.perf_counter()
 try:
  with log_path.open("ab") as log:
   log.write((json.dumps({"step":name,"argv":argv})+"\n").encode());log.flush()
   done=subprocess.run(argv,stdout=log,stderr=subprocess.STDOUT,env=environment,timeout=timeout,check=False)
  row["exit_code"]=done.returncode
  if done.returncode:raise RuntimeError("setup step failed: "+name)
  row["completed"]=True
 finally:
  row["wall_seconds"]=time.perf_counter()-before;retain()

try:
 run_step("create_new_venv",[sys.executable,"-m","venv",str(root/"venv")],90)
 python=str(root/"venv"/"bin"/"python")
 common=[python,"-m","pip","install","--disable-pip-version-check","--no-input","--no-cache-dir","--retries","0","--timeout","30"]
 run_step("install_official_cpu_torch",common+["--index-url","https://download.pytorch.org/whl/cpu","--report",str(root/"TORCH_INSTALL_REPORT.json"),"torch==2.14.1"],300)
 run_step("install_required_numpy",common+["--index-url","https://pypi.org/simple","--report",str(root/"NUMPY_INSTALL_REPORT.json"),"numpy==2.4.6"],120)
 probe="import importlib.metadata as m,json,sys;print(json.dumps({'python':sys.version,'executable':sys.executable,'torch':m.version('torch'),'numpy':m.version('numpy'),'pip':m.version('pip'),'torch_imported':False}))"
 observed=subprocess.run([python,"-c",probe],capture_output=True,text=True,env=environment,timeout=20,check=True)
 receipt["installed_metadata"]=json.loads(observed.stdout)
 assert receipt["installed_metadata"]["torch"] in ("2.14.1","2.14.1+cpu")
 assert receipt["installed_metadata"]["numpy"]=="2.4.6"
 receipt["complete"]=True
except BaseException as exc:
 receipt["error"]={"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
finally:
 receipt["elapsed_seconds"]=time.perf_counter()-started
 receipt["finished_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
 receipt["artifacts"]={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in (log_path,root/"TORCH_INSTALL_REPORT.json",root/"NUMPY_INSTALL_REPORT.json") if p.exists()}
 receipt["actual_currency_cost"]=None;receipt["download_wire_bytes"]=None
 retain()
 if log_path.exists():sys.stdout.buffer.write(log_path.read_bytes());sys.stdout.buffer.flush()
 print(json.dumps({"event":"setup_finished","receipt":receipt}),flush=True)
raise SystemExit(0 if receipt["complete"] else 1)
