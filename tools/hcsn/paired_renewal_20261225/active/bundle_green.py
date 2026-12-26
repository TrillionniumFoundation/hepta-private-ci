"""Offline deterministic renewal task."""

from pathlib import Path
import json, hashlib, sys
from renewal_bench import run


def build():
    text = """from pathlib import Path
import hashlib,json,types,sys,torch
def attach(name,s):
    if name in sys.modules:raise ValueError(name)
    p=types.ModuleType(name)
    p.__file__=name+'.py'
    sys.modules[name]=p
    exec(compile(s,p.__file__,'exec'),p.__dict__)
"""
    for name in ("dual_hit", "renewal_hit", "renewal_bench"):
        s = Path(name + ".py").read_text()
        compile(s, name + ".py", "exec")
        text += f"attach({name!r},{s!r})\n"
    text += """from renewal_bench import run
model=torch.cuda.get_device_name(0)
assert 'T4' in model
check=int(torch.arange(1009,device='cuda',dtype=torch.int64).square().sum())
assert check==sum(j*j for j in range(1009))
out=run('cuda')
torch.cuda.synchronize()
out.update(check=check,model=model,peak=int(torch.cuda.max_memory_allocated()),source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
assert 0<out['peak']<8*1024**3
Path('green_cuda.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\\n')
"""
    compile(text, "green.py", "exec")
    assert len(text.encode()) < 256 * 1024
    return text


if __name__ == "__main__":
    program = build()
    if len(sys.argv) == 1:
        print(program, end="")
    else:
        assert sys.argv[1] in ("small", "standard")
        out = run("cpu", sys.argv[1] == "small")
        out["source"] = hashlib.sha256(program.encode()).hexdigest()
        with open(sys.argv[2], "x") as f:
            print(json.dumps(out, separators=(",", ":"), allow_nan=False), file=f)
