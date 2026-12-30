import json,os,platform,resource,signal,sys,time
from pathlib import Path
os.umask(0o077)
began=time.monotonic()
record={"schema":"hepta.content-gradient-cloud-environment.v1","scope":"Environment metadata only; no model, scalar qualifier, native binary, optimizer, or Tensor input decoding","model_calls":0,"native_calls":0,"training_updates":0,"qualification_calls":0,"python":platform.python_version(),"python_executable":sys.executable,"pid":os.getpid(),"affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),"aggregate_memory_claim":False,"expected_torch_version":"2.9.1+cpu","expected_torch_cuda":None,"environment_compatible":False}
def expired(signum,frame):raise TimeoutError("thirty-second environment observation deadline")
signal.signal(signal.SIGALRM,expired);signal.alarm(30)
try:
 if len(record["affinity"])!=1 or record["rlimit_as"]!=[17179869184,17179869184]:raise ValueError("installed private CPU600 resource identity")
 import torch
 record.update(status="OBSERVED",torch_version=str(torch.__version__),torch_cuda=torch.version.cuda,torch_git_version=torch.version.git_version,torch_build_config=torch.__config__.show(),torch_origin=torch.__file__)
 record["environment_compatible"]=str(torch.__version__)=="2.9.1+cpu" and torch.version.cuda is None
except BaseException as error:
 record.update(status="OBSERVATION_FAILED",error_type=type(error).__name__,error=str(error)[:1024])
finally:
 signal.alarm(0);record["elapsed_seconds"]=time.monotonic()-began
 with Path("CONTENT_ENVIRONMENT.json").open("x") as stream:json.dump(record,stream,sort_keys=True,indent=2);stream.write("\n");stream.flush();os.fsync(stream.fileno())
 print(json.dumps({key:record.get(key) for key in ("status","torch_version","torch_cuda","environment_compatible","elapsed_seconds")}),flush=True)
