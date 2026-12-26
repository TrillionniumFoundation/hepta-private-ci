"""Print the self-contained Colab worker, without embedding any private data."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
print("import sys, types")
for mod in ("hx_reference", "flow", "torch_check", "baselines", "torch_compare",
            "cuda_hx", "sweep_cuda"):
    code = (HERE.parent / (mod + ".py")).read_text(encoding="utf8")
    print(f"obj = sys.modules[{mod!r}] = types.ModuleType({mod!r})")
    print(f"exec(compile({code!r}, {mod!r}, 'exec'), obj.__dict__)")
print((HERE / "measure.py").read_text(encoding="utf8"))
