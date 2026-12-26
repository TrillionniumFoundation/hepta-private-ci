"""Assemble a network-free T4 program with frozen anonymized relation token arrays."""

from pathlib import Path
import base64
import hashlib
import lzma
import sys

root = Path(__file__).resolve().parent
data = Path(sys.argv[1]).read_bytes()
tag = "26b31f768c16fa70ee0ef45d0d945f59224b7c7ae3c80d12bf242572439e3eb8"
if hashlib.sha256(data).hexdigest() != tag:
    raise ValueError("input mismatch")
modules = {
    "paired": "CENTER, SCALE = 0.121, 0.086\nRHO=0.85\n",
    "quotes": (root.parent / "quotes.py").read_text().split("def velocity(")[0],
    "abandonment": (root / "abandonment.py").read_text(),
    "amount_pair": (root / "amount_pair.py").read_text().split("def encode_amount(")[0],
    "contract_table": (root / "contract_table.py")
    .read_text()
    .split("def validate(")[0],
    "relation_net": (root / "relation_net.py").read_text(),
}
loader = """from pathlib import Path
import types,torch,sys,base64,lzma,json,hashlib
torch.set_num_threads(1)
def install(name,code):
    if name in sys.modules:
        raise ValueError(name)
    mod=types.ModuleType(name)
    sys.modules[name]=mod
    mod.__file__=name+'.py'
    exec(compile(code,mod.__file__,'exec'),mod.__dict__)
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
from relation_net import experiment
model=torch.cuda.get_device_name(0)
if 'T4' not in model:raise ValueError(model)
check=int(torch.arange(747,device='cuda',dtype=torch.int64).square().sum())
assert check==sum(i*i for i in range(747))
result=experiment(payload,'cuda')
torch.cuda.synchronize()
result.update(check=check,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              peak=int(torch.cuda.max_memory_allocated()),model=model)
assert result['peak']<8*1024**3
Path('relation_cuda.json').write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\\n')
"""
if len(loader.encode()) >= 256 * 1024:
    raise ValueError(len(loader))
compile(loader, "relation.py", "exec")
print(loader, end="")
