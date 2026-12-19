"""Emit a single-file CUDA sweep for a stateless Python worker."""
from pathlib import Path

for name in ("hx_reference", "flow", "torch_check", "baselines", "torch_compare", "cuda_hx"):
    text = Path(name + ".py").read_text()
    print("import sys, types")
    print(f"mod = sys.modules[{name!r}] = types.ModuleType({name!r})")
    print(f"exec(compile({text!r}, {name!r}, 'exec'), mod.__dict__)")
print(Path("sweep_cuda.py").read_text())
