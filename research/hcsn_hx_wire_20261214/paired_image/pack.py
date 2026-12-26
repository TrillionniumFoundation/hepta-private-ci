"""Emit a self-contained script for a fresh Colab GPU notebook or python process."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent


def emit():
    print("import sys, types")
    print('''def _install(name, code):
    mod = sys.modules[name] = types.ModuleType(name)
    exec(compile(code, name + ".py", "exec"), mod.__dict__)
    return mod''')
    for folder, name in [(PARENT, s) for s in ("hx_reference", "flow", "torch_check", "cuda_hx")] + [
            (HERE, "corpus"), (HERE, "metrics")]:
        code = (folder / (name + ".py")).read_text(encoding="utf-8")
        print(f"_src = {code!r}")
        print(f"_install({name!r}, _src)")
        if name == "cuda_hx":
            # Separate kernel cache. Tangent extrapolation is signed even below
            # contact. Derivatives in the exact reverse recurrence are constant.
            start = "            const R z = x < 0 ? R(0.) : x;"
            stop = "            const R regen = "
            if code.count(start) != 1 or code.count(stop) != 1:
                raise ValueError("cuda_hx layout changed, recheck tangent specialization")
            old = code[code.index(start):code.index(stop)]
            new = """            const R c = c0 + table[4] * (x - R(.32));
            const R p = p0 + table[5] * (x - R(.32));
            tape[i] = v;
            tape[stride+i] = table[4];
            tape[2*stride+i] = table[5];
"""
            print(f"_install('cuda_tangent', _src.replace({old!r}, {new!r}))")
    print((HERE / "train.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    emit()
