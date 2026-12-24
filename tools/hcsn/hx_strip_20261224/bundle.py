"""Create a single plain Python source accepted by the runtime. No repository paths at run time."""

import ast
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def part(name, names=None):
    source = (HERE / (name + ".py")).read_text()
    module = ast.parse(source)
    lines = source.splitlines(keepends=True)
    selected = []
    for e in module.body:
        if isinstance(e, (ast.If, ast.Expr)):
            continue
        if isinstance(e, ast.ImportFrom) and e.module in (
            "strip",
            "killed",
            "model",
            "cohort",
            "cohort_fit",
            "quality",
            "datasets",
            "write",
            "balance",
        ):
            continue
        if (
            names
            and not isinstance(e, (ast.Import, ast.ImportFrom))
            and getattr(e, "name", "") not in names
        ):
            continue
        begin = min([e.lineno] + [s.lineno for s in getattr(e, "decorator_list", [])])
        selected.append("".join(lines[begin - 1 : e.end_lineno]))
    return "\n".join(selected)


def build():
    prefix, task = (HERE / "cuda_task.py").read_text().split("# BUNDLE\n")
    source = (
        prefix
        + "\n".join(
            [
                part("strip"),
                part("killed", {"Killed"}),
                part("model"),
                part("cohort"),
                part("cohort_fit", {"Cascade"}),
                part("balance", {"basis", "Innovations", "Balanced"}),
            ]
        )
        + "\n"
        + task[task.index("def sync") :]
    )
    compile(source, "hcsn_cuda.py", "exec")
    return source


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
