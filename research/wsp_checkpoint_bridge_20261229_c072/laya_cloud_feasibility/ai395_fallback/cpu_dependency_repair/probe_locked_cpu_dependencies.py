import hashlib,importlib,importlib.metadata,json,os,pathlib,resource,sys,time
ROOT=pathlib.Path("/home/qq/c072-wsp-laya-cpu-20261229-v1")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def memory():
 for line in pathlib.Path("/proc/self/cgroup").read_text().splitlines():
  if line.startswith("0::"):
   p=pathlib.Path("/sys/fs/cgroup")/line[3:].lstrip("/")
   return {k:(p/k).read_text().strip() for k in ("memory.max","memory.peak","memory.events","cpu.max")}
 raise RuntimeError("MISSING_SELF_CGROUP")
start=time.monotonic();dst=ROOT/"dependency_import_probe_v2";dst.mkdir(mode=0o700,exist_ok=False)
assert pathlib.Path(sys.prefix)==ROOT/"venv"
assert memory()["memory.max"]==str(2**31)
lock_raw=(ROOT/"dependency_lock_v2/LOCK.json").read_bytes();assert sha(lock_raw)=="ed756f84df6a3a5079c7c8b56f57a8cd500971fb4132645d7bcf9811522217b2"
lock=json.loads(lock_raw)
versions={x["name"]:importlib.metadata.version(x["name"]) for x in lock["packages"]}
assert all(versions[x["name"]]==x["version"] for x in lock["packages"])
import torch,numpy,transformers,tokenizers,safetensors
from transformers.models.modernbert.modeling_modernbert import ModernBertModel
from safetensors.torch import load_file
assert torch.__version__=="2.13.0+cpu" and torch.version.cuda is None and torch.version.hip is None
assert (numpy.__version__,transformers.__version__,tokenizers.__version__,safetensors.__version__)==("2.4.1","5.20.2","0.23.1","0.8.0")
torch.set_num_threads(1);torch.set_num_interop_threads(1)
with torch.inference_mode():
 value=torch.tensor([1.,2.],device="cpu").sum()
assert value.device.type=="cpu" and float(value)==3.0 and not torch.cuda.is_initialized()
module_hashes={}
for module in (torch,numpy,transformers,tokenizers,safetensors,importlib.import_module(ModernBertModel.__module__)):
 p=pathlib.Path(module.__file__);assert p.is_relative_to(ROOT/"venv")
 module_hashes[module.__name__]=sha(p.read_bytes())
mem=memory();events=dict(x.split() for x in mem["memory.events"].splitlines())
assert int(events["oom"])==int(events["oom_kill"])==0 and int(mem["memory.peak"])<=2**31
result={"schema":"hepta.wsp.official-cpu-import-probe.v2","status":"PASS_CPU_DEPENDENCY_IMPORT_ONLY","torch":str(torch.__version__),"numpy":numpy.__version__,"transformers":transformers.__version__,"tokenizers":tokenizers.__version__,"safetensors":safetensors.__version__,"python":sys.version,"package_versions":versions,"module_source_sha256":module_hashes,"cpu_arithmetic":float(value),"cuda_backend":torch.version.cuda,"hip_backend":torch.version.hip,"cuda_initialized":torch.cuda.is_initialized(),"torch_threads":torch.get_num_threads(),"torch_interop_threads":torch.get_num_interop_threads(),"cgroup":mem,"rss_peak_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"wall_seconds":time.monotonic()-start,"full_model_constructed":False,"model_downloads":0,"model_forwards":0,"original_ROCm_environment_changed":False}
raw=(json.dumps(result,sort_keys=True)+"\n").encode();(dst/"RESULT.json").write_bytes(raw);sys.stdout.buffer.write(raw)
