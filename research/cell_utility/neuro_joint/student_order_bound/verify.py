"""Arithmetic and code pins before the deterministic read-only replay."""
from hashlib import sha256
import json
from pathlib import Path

from . import solver

HERE = Path(__file__).parent
FILES = ("PLAN.md", "solver.py", "verify.py", "../student_multiorder/lock.json",
         "../student_multiorder/seed.txt", "../student_multiorder/search.py", "../student_multiorder/study.py",
         "../student_multiorder/freeze.py", "../student_multiorder/scenario.py")


def proof():
    return dict(solver.validate(), sources={k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__ == "__main__":
    print(json.dumps(proof(), sort_keys=True, indent=2))
