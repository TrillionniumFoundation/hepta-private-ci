"""One-file execution with the pinned terminal law from the first experiment."""

from pathlib import Path
import sys


def build():
    p = Path(__file__).parent
    s = (p / "renewal_control.py").read_text()
    old = (p / "renewal_job.py").read_text()
    prelude = old[old.index("from time import") : old.index("T = (")]
    a = old[old.index("def fields") : old.index("def drive")]
    b = old[old.index("def last") : old.index("@torch.no_grad()")]
    d = old[old.index("def tagged") : old.index("@torch.no_grad()\ndef run")]
    code = s.replace(
        next(x for x in s.splitlines() if x.startswith("from renewal_job import")),
        prelude + a + b + d,
    )
    compile(code, "fluct_job.py", "exec")
    return code


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
