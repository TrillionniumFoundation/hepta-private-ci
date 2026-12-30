"""UCI 80 official test. No training data or single-example labels in the model."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
import hepta
from tools.hcsn.theta_memory_20261229 import memory

from optical_bank import bank
from optical_cell import MAIN, SAFE, run, MEM

HERE = Path(__file__).resolve().parent
SOURCE = "https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.tes"
DISTRIBUTION = [178, 182, 177, 183, 181, 182, 181, 179, 174, 180]


def lock():
    top = HERE/"optical_frozen.sha256"
    for path, root in ((top, HERE), (HERE/"hia-vm-sources.sha256",
                                     Path(hepta.__file__).resolve().parents[1])):
        for line in path.read_text().splitlines():
            expected, file = line.split()
            actual = Path(memory.__file__) if file == "theta_memory/memory.py" else root/file
            if sha256(actual.read_bytes()).hexdigest() != expected:
                raise ValueError("source changed: "+file)
    return sha256(top.read_bytes()).hexdigest()


def pixels(lines):
    if len(lines) != sum(DISTRIBUTION):
        raise ValueError("expected 1797 lines")
    data = np.empty((len(lines), 64), dtype="u1")
    for idx, line in enumerate(lines):
        z = [int(w) for w in line.rsplit(b",", 1)[0].split(b",")]
        if len(z) != 64 or min(z) < 0 or max(z) > 16:
            raise ValueError("optical input")
        data[idx] = z
    return data.reshape(-1, 8, 8)


def report(y, v, main):
    m = np.zeros((10, 11), dtype=int)
    np.add.at(m, (y, v), 1)
    hit, right = y == v, y == main
    n, accepted = len(y), int((v >= 0).sum())
    return {
        "n": n, "correct": int(hit.sum()), "accuracy": float(hit.mean()),
        "balanced_accuracy": float((m.diagonal()/m.sum(1)).mean()),
        "wrong": accepted-int(hit.sum()), "abstained": n-accepted,
        "accuracy_if_accepted": float(hit.sum()/accepted) if accepted else None,
        "primary_only_right": int((right & ~hit).sum()),
        "comparator_only_right": int((~right & hit).sum()),
        "different": int((v != main).sum()), "true_by_pred_then_reject": m.tolist(),
    }


def evaluate(path):
    pin = lock()
    raw = Path(path).read_bytes()
    lines = raw.splitlines()
    x = pixels(lines)
    pred, vm = run(x)
    seals = {k: sha256(a.astype("i1").tobytes()).hexdigest() for k, a in pred.items()}
    # Decode teacher targets only after predictions for all heads are available.
    y = np.array([int(line.rsplit(b",", 1)[1]) for line in lines])
    if np.bincount(y).tolist() != DISTRIBUTION:
        raise ValueError("wrong split or label histogram")
    if not np.all((pred[SAFE] == -1) | (pred[MAIN] == pred[SAFE])):
        raise ValueError("cautious version changed accepted winner")
    proto, starts = bank()
    return {
        "freeze_sha256": pin, "source": SOURCE, "file_sha256": sha256(raw).hexdigest(),
        "pixel_bytes_sha256": sha256(x.tobytes()).hexdigest(), "primary": MAIN,
        "bank_sha256": sha256(proto.tobytes()).hexdigest(),
        "templates_by_class": np.diff(np.r_[starts, len(proto)]).tolist(),
        "theta_modes": MEM.size, "vm": vm, "prediction_i8_sha256": seals,
        "arms": {k: report(y, v, pred[MAIN]) for k, v in pred.items()},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
