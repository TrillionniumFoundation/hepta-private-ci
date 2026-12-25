"""Construct a single Python script for the HeptaRuntime Colab adapter."""
from pathlib import Path
import sys


def bundle():
    pieces = []
    for name in ("cell", "data", "study", "gpu"):
        s = Path(__file__).with_name(name+".py").read_text()
        if name == "study":
            s = s[:s.index('if __name__ == "__main__"')]
        pieces.append("\n".join(line for line in s.splitlines()
                                 if not line.startswith(("from study import", "from cell import", "from data import"))))
    return "\n\n".join(pieces)+"\n"


if __name__ == "__main__":
    sys.stdout.write(bundle())
