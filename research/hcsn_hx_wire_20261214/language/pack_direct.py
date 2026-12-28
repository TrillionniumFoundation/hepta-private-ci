from pathlib import Path
here=Path(__file__).resolve().parent
for name in ("hx_reference","flow"):
    code=(here.parent/(name+".py")).read_text()
    print("import sys, types")
    print(f"mod=sys.modules[{name!r}]=types.ModuleType({name!r})")
    print(f"exec(compile({code!r}, {name!r}, 'exec'),mod.__dict__)")
print((here/"data.py").read_text())
print("SOURCE="+repr((here/"coder.cc").read_text()))
print((here/"direct.py").read_text())
