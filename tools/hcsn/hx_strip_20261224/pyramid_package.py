"""Build one portable T4 job with exactly the repository UCI HAR parser."""

import ast
from pathlib import Path
import sys
from adjoint_suite import source


def build_temporal():
    common = source().split("def write_rbf(")[0].rsplit("@torch.no_grad()", 1)[0]
    local = Path(__file__).with_name("pyramid.py").read_text()
    ref = Path(__file__).with_name("quality.py").read_text()
    parser = next(
        obj
        for obj in ast.parse(ref).body
        if isinstance(obj, ast.FunctionDef) and obj.name == "sensors"
    )
    s = (
        common
        + local.split("# LOCAL")[0]
        + ast.get_source_segment(ref, parser)
        + "\n"
        + local.split("# PYRAMID")[1]
    )
    compile(s, "temporal.py", "exec")
    return s


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build_temporal())
