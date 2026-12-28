"""标准输出为可在只有 numpy 的独立 Python 工作目录运行的单个脚本。"""
from pathlib import Path

here = Path(__file__).resolve().parent
control = here.parent / "control"
print("""import sys, types
def install(name, source):
    module = types.ModuleType(name)
    module.__file__ = '/virtual/recursive/' + name + '.py'
    sys.modules[name] = module
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
""")
for path in [control / "recourse.py", control / "train_exact.py",
             here / "nested.py", here / "fit_nested.py"]:
    print(f"install({path.stem!r}, {path.read_text()!r})")
print((here / "replicate.py").read_text())
