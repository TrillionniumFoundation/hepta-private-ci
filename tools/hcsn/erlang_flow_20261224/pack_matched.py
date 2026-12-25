"""Append the matched-budget study while retaining earlier byte-identical bundles."""

from pathlib import Path
from bundle import bundle


def pack():
    prefix = bundle(spatial=True).split('if __name__ == "__main__"')[0]
    s = Path(__file__).with_name("matched.py").read_text()
    keep = [
        line
        for line in s.splitlines()
        if not line.startswith(
            (
                "from gpu import",
                "from cell import",
                "from study import",
                "from data import",
                "from spatial import",
            )
        )
    ]
    return prefix + "\n" + "\n".join(keep) + "\n"


if __name__ == "__main__":
    print(pack(), end="")
