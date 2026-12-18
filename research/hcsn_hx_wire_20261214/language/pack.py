"""Send only the research modules and script. The worker checks the public text."""
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
for name in ("hx_reference","flow","torch_check","cuda_hx"):
    code=(here.parent/(name+".py")).read_text()
    print("import sys, types")
    print(f"mod=sys.modules[{name!r}]=types.ModuleType({name!r})")
    print(f"exec(compile({code!r}, {name!r}, 'exec'),mod.__dict__)")
print((here/"data.py").read_text())
print((here/"train.py").read_text())
