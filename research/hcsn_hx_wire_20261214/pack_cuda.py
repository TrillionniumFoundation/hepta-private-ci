"""Bundle the CUDA research kernel, its reference and on-device controls."""
from pathlib import Path
for name in ("hx_reference","flow","torch_check","baselines","torch_compare","cuda_hx"):
    code = Path(name+".py").read_text()
    print("import sys, types")
    print(f"mod = sys.modules[{name!r}] = types.ModuleType({name!r})")
    print(f"exec(compile({code!r}, {name!r}, 'exec'), mod.__dict__)")
print(Path("paired_cuda.py").read_text())
