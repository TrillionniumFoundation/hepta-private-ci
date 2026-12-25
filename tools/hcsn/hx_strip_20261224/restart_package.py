"""Build the same local CPU emulation and Colab source from the audited functions."""

import json
import re
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def read(name):
    return (ROOT / name).read_text()


def cpp():
    s = read("restart_native.cpp")
    s = s[s.index("constexpr double") : s.index("static inline bool layout")].strip()
    s = s.replace("explicit Params", "INLINE explicit Params").replace("static inline", "INLINE")
    s = s.replace("std::clamp(static_cast<int>(x), 0, 95)", "x >= 96 ? 95 : int(x)")
    s = re.sub(r"std::([a-z0-9]+)\(", r"\1f(", s)
    s = (
        s.replace("double", "float")
        .replace("d > -5 ?", "d > -0.5 ?")
        .replace("d < 5 ?", "d < 0.5 ?")
    )
    s = re.sub(r"(?<![a-zA-Z_0-9])(\d*\.\d+)(?![\w.])", r"\1f", s)
    assert "std::" not in s and "double" not in s and "INLINE explicit" in s
    return read("restart_path.cu").replace("// @@PRICE@@", s)


def launcher():
    adj = read("adjoint.py")
    code = adj[
        adj.index("PTR = ct.c_void_p") : adj.index(
            "    def __call__(self, x, table, anchor, grad=None)"
        )
    ]
    code = code.replace(
        "ct.c_int, ct.c_int, self.scalar]", "ct.c_int, ct.c_int, ct.c_int, ct.c_int]"
    )
    assert "self.sig = " in code and "self.scalar]" not in code
    call = adj[
        adj.index('        if x.device.type == "cpu":') : adj.index(
            "        return out\n\n\n@lru_cache(4)"
        )
    ]
    return code, call


def build():
    table = json.loads(read("restart_table.json"))
    assert table["unit"] == 1 << 32 and len(table["table"]) == 97
    ks = [
        0.4343652480372817,
        0.008839626601177354,
        0.017679253202354712,
        4.3246777795711266e-05,
        0.0010187848973640464,
        0.49755381195683346,
        0.00939380851177631,
    ]
    code, call = launcher()
    data = read("restart_experiment.py")
    data = data.replace(
        "# SOURCE_STUB",
        "CPP = "
        + repr(cpp())
        + "\nCONTRACT = "
        + repr(ks)
        + "\nTABLE = "
        + repr(table["table"])
        + "\n"
        + code,
    )
    data = data.replace("        # INVOKE_STUB", call.rstrip())
    assert "_STUB" not in data
    compile(data, "restart_job.py", "exec")
    return data


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
