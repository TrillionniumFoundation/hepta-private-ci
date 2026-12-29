import json,os,platform,resource,sys
from pathlib import Path
allowed=sorted(os.sched_getaffinity(0))
if not allowed:raise RuntimeError("no allowed CPU")
os.sched_setaffinity(0,allowed[:1])
requested=16*1024**3
soft,hard=resource.getrlimit(resource.RLIMIT_AS)
if (hard!=resource.RLIM_INFINITY and hard<requested) or (soft!=resource.RLIM_INFINITY and soft<requested):
 raise RuntimeError("inherited AS cannot provide frozen 16-GiB child contract")
resource.setrlimit(resource.RLIMIT_AS,(requested,requested))
import torch
torch.set_num_threads(1);torch.set_num_interop_threads(1)
record=dict(schema="hepta.implicit-autograd-prior-environment.v1",python=sys.version,python_executable=sys.executable,platform=platform.system(),machine=platform.machine(),torch_version=str(torch.__version__),torch_git_version=torch.version.git_version,torch_build_config=torch.__config__.show(),affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),resource_scope="one owned OS process; inherited descendants",aggregate_cgroup_cap_established=False,model_calls=0,operator_forward_calls=0,operator_backward_calls=0,training_updates=0,qualification_source_imports=0)
raw=(json.dumps(record,sort_keys=True,indent=2)+"\n").encode()
with Path(sys.argv[1]).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
print(json.dumps(dict(environment_observation_complete=True,torch_version=record["torch_version"],affinity=record["affinity"],rlimit_as=record["rlimit_as"])))
