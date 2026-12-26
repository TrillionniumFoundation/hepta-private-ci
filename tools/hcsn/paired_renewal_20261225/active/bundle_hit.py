"""Source for independent accelerator verification. Only deterministic generated inputs."""

from pathlib import Path
import sys, json, hashlib
from hit_precision import run


def build():
    modules = {
        "paired": "CENTER, SCALE = 0.121, 0.086\nRHO=0.85\n",
        "quotes": Path("../quotes.py").read_text().split("def velocity(")[0],
        "abandonment": Path("abandonment.py")
        .read_text()
        .split("def causal_inverse(")[0],
        "dual_hit": Path("dual_hit.py").read_text(),
        "hit_precision": Path("hit_precision.py").read_text(),
    }
    source = """import sys,types,torch,json,hashlib
from pathlib import Path
def install(name,code):
    if name in sys.modules:raise ValueError(name)
    p=types.ModuleType(name)
    sys.modules[name]=p
    p.__file__=name+'.py'
    exec(compile(code,p.__file__,'exec'),p.__dict__)
"""
    for k, code in modules.items():
        source += f"install({k!r},{code!r})\n"
    source += """from hit_precision import run
model=torch.cuda.get_device_name(0)
assert 'T4' in model
test=int(torch.arange(853,device='cuda',dtype=torch.int64).square().sum())
assert test==sum(i*i for i in range(853))
out=run('cuda')
torch.cuda.synchronize()
out.update(model=model,check=test,peak=int(torch.cuda.max_memory_allocated()),source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
assert 0<out['peak']<8*1024**3
Path('pairhit_cuda.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\\n')
"""
    compile(source, "hit.py", "exec")
    return source


if __name__ == "__main__":
    source = build()
    if len(sys.argv) == 1:
        print(source, end="")
    else:
        assert sys.argv[1] in ("128", "4096")
        data = run("cpu", int(sys.argv[1]))
        data.update(
            model="CPU",
            source=hashlib.sha256(source.encode()).hexdigest(),
            generator=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        )
        with open(sys.argv[2], "x") as f:
            print(json.dumps(data, separators=(",", ":"), allow_nan=False), file=f)
