"""Only the public token arrays and the pinned pipeline enter the T4 source."""

import base64
import hashlib
import lzma
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
data = Path(sys.argv[1]).read_bytes()
tag = "d2425123a15d90eeb9f35b36c8610ec9133094768e774387a27bf2086d555cff"
if hashlib.sha256(data).hexdigest() != tag:
    raise ValueError("input mismatch")
modules = {
    "paired": "CENTER, SCALE = 0.121, 0.086\nRHO=0.85\n",
    "quotes": (root.parent / "quotes.py").read_text().split("def velocity(")[0],
    "abandonment": (root / "abandonment.py").read_text(),
    "large_core": (root / "large_core.py").read_text(),
    "large_device": (root / "large_device.py").read_text(),
}
loader = """from pathlib import Path
import types,torch,sys,base64,lzma,json,hashlib,time,tempfile,urllib.request,shutil
torch.set_num_threads(1)
def install(name,code):
    if name in sys.modules:
        raise ValueError(name)
    mod=types.ModuleType(name)
    sys.modules[name]=mod
    exec(compile(code,name+'.py','exec'),mod.__dict__)
"""
for key, code in modules.items():
    compile(code, key + ".py", "exec")
    loader += f"install({key!r},{code!r})\n"
loader += (
    "payload=lzma.decompress(base64.b85decode("
    + repr(base64.b85encode(lzma.compress(data)))
    + "))\n"
)
loader += f"assert hashlib.sha256(payload).hexdigest()=={tag!r}\n"
loader += """
from large_core import RELEASE,WEIGHTS
from large_device import benchmark
model=torch.cuda.get_device_name(0)
if "T4" not in model:raise ValueError(model)
check=int(torch.arange(631,device="cuda",dtype=torch.int64).square().sum())
assert check==sum(i*i for i in range(631))
torch.backends.cuda.matmul.allow_tf32=False
with tempfile.TemporaryDirectory() as temp:
    file=Path(temp)/"model.safetensors"
    url="https://huggingface.co/EleutherAI/pythia-160m/resolve/"+RELEASE+"/model.safetensors"
    start=time.perf_counter()
    with urllib.request.urlopen(url,timeout=125) as f,file.open("xb") as g:
        shutil.copyfileobj(f,g,1024*1024)
    assert file.stat().st_size==374998696
    download=time.perf_counter()-start
    data=json.loads(payload)
    out=benchmark(file,data,"cuda")
    torch.cuda.synchronize()
    out.update(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),device="cuda",model=model,
               torch=str(torch.__version__),peak=int(torch.cuda.max_memory_allocated()),weights=WEIGHTS,
               inputs=hashlib.sha256(payload).hexdigest(),check=check,revision=RELEASE,download=download)
    Path("larger_cuda.json").write_text(json.dumps(out,allow_nan=False,separators=(",",":"))+"\\n")
"""
compile(loader, "larger.py", "exec")
if len(loader.encode()) >= 256 * 1024:
    raise ValueError(len(loader))
print(loader, end="")
