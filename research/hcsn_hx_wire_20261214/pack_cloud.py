"""Print a single UTF-8 source payload. No external upload or automatic dispatch."""
from pathlib import Path

for name in ["hx_reference", "flow"]:
    code = Path(name + ".py").read_text()
    print("import sys, types")
    print(f"mod = sys.modules[{name!r}] = types.ModuleType({name!r})")
    print(f"exec(compile({code!r}, {name!r}, 'exec'), mod.__dict__)")
print(Path("torch_check.py").read_text())
