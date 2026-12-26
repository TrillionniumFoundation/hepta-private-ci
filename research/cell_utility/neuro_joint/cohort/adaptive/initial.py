"""Bind the old 16-dialogue model archive. No new label access."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..novice.fit import ARMS as OLD_ARMS, HERE as PREVIOUS, LAMBDA, N, program as inherited
from ..samples import check
from ..support.fit import stamp
from .paths import ARMS, INNER, OUTER, REDUCED


HERE = Path(__file__).resolve().parent


def program():
    files = ("PLAN.md", "paths.py", "initial.py", "scoring.py", "../online/paths.py",
             "../novice/training.json", "../novice/results.json", "../support/panels.py")
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def load(work):
    old = json.loads((PREVIOUS/"training.json").read_text())
    check(old["program"] == inherited() and old["n"][-1] == N[-1] == 16 and
          old["penalties"] == list(LAMBDA) and old["arms"] == list(OLD_ARMS), "previous code")
    with np.load(Path(work)/"weights.npz", allow_pickle=False) as f:
        data = {k: f[k] for k in f.files}
    check(stamp(data) == old["archive"], "archive")
    ix = [OLD_ARMS.index(k) for k in ARMS[:5]]
    values = dict(beta=np.take(data["beta"][-1], ix, axis=3), gram=data["gram"], alpha=data["alpha"])
    check(values["beta"].shape == (2, 15, 64, 5, 321), "head layout")
    frozen = dict(program=program(), source=old["archive"], selected=stamp(values),
                  penalties=LAMBDA, arms=ARMS, inner=INNER.tolist(), outer=OUTER.tolist(),
                  reduced=REDUCED.tolist(), roster=old["roster"])
    return values, json.loads(json.dumps(frozen))


if __name__ == "__main__":
    print(json.dumps(load(sys.argv[1])[1], sort_keys=True, indent=1, allow_nan=False))
