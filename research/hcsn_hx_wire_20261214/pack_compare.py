"""Bundle the training comparison with its sources for a stateless compute job."""
from pathlib import Path
for name in ("hx_reference","flow","baselines","torch_check"):
    code = Path(name+".py").read_text()
    print("import sys, types")
    print(f"mod = sys.modules[{name!r}] = types.ModuleType({name!r})")
    print(f"exec(compile({code!r}, {name!r}, 'exec'), mod.__dict__)")
print(Path("torch_compare.py").read_text())
