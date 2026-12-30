"""Offline UCI PenDigits evaluation. Extract only coordinates before prediction."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import numpy as np
import hepta
from tools.hcsn.theta_memory_20261229 import memory
from pen_cell import run, THETA, READOUT, SCALES
from pen_shapes import bank, SHAPES

HERE = Path(__file__).resolve().parent
N = 3498
INPUT_SHA = "6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81"
PRIMARY = "renewal_theta_hia"


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def verify_lock():
    lock = HERE / "pen_frozen.sha256"
    for path, root in ((lock, HERE), (HERE / "hia-vm-sources.sha256",
                                      Path(hepta.__file__).resolve().parents[1])):
        for row in path.read_text().splitlines():
            digest, name = row.split()
            source = Path(memory.__file__) if name == "theta_memory/memory.py" else root/name
            if sha(source.read_bytes()) != digest:
                raise ValueError("source changed: " + name)
    return sha(lock.read_bytes())


def packet(lines):
    data = bytearray(b"PEN8RAW1" + struct.pack("<I", N))
    if len(lines) != N:
        raise ValueError("expected 3,498 lines")
    for row in lines:
        values = [int(a) for a in row.rsplit(b",", 1)[0].split(b",")]
        if len(values) != 16 or not all(0 <= n <= 100 for n in values):
            raise ValueError("features")
        data.extend(values)
    if sha(data) != INPUT_SHA:
        raise ValueError("wrong eight-point data")
    return bytes(data)


def metrics(y, pred, primary):
    mat = np.zeros((10, 11), dtype=int)
    if pred.shape != y.shape or not np.all((-1 <= pred) & (pred < 10)):
        raise ValueError("prediction range")
    np.add.at(mat, (y, np.where(pred < 0, 10, pred)), 1)
    correct = pred == y
    main = primary == y
    return {
        "n": len(y), "correct": int(correct.sum()), "accuracy": float(correct.mean()),
        "recall": (mat.diagonal()/mat.sum(1)).tolist(),
        "balanced_accuracy": float((mat.diagonal()/mat.sum(1)).mean()),
        "abstained": int(mat[:, 10].sum()), "truth_by_pred_0to9_then_abstain": mat.tolist(),
        "primary_right_arm_wrong": int((main & ~correct).sum()),
        "arm_right_primary_wrong": int((~main & correct).sum()),
        "prediction_diff_from_primary": int((pred != primary).sum()),
    }


def evaluate(path):
    pin = verify_lock()
    raw = Path(path).read_bytes()
    lines = raw.splitlines()
    # No class or identifier is passed. Do not parse class codes until all
    # predictions and their hashes for all arms have been committed in memory.
    packet_bytes = packet(lines)
    predictions, vm = run(packet_bytes)
    digests = {k: sha(v.astype("i1").tobytes()) for k, v in predictions.items()}
    y = np.array([int(row.rsplit(b",", 1)[1]) for row in lines])
    if not np.all((0 <= y) & (y < 10)) or len(set(y)) != 10:
        raise ValueError("invalid labels")
    return {
        "freeze_sha256": pin, "pen8raw1_sha256": sha(packet_bytes),
        "pendigits_tes_sha256": sha(raw), "primary": PRIMARY,
        "hand_shapes": list(map(len, SHAPES)), "expanded": len(bank()[0]),
        "prototype_float64_le_sha256": sha(bank()[0].astype("<f8").tobytes()),
        "theta_modes": THETA.size, "readout": READOUT, "scales": SCALES, "hia": vm,
        "predictions_int8_sha256": digests,
        "arms": {k: metrics(y, v, predictions[PRIMARY]) for k, v in predictions.items()},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(sys.argv[1]), indent=2, sort_keys=True, allow_nan=False))
