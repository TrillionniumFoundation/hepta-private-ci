"""Aggregate-only, deterministic evaluation for the pinned isolated-digit test."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import numpy as np
from scipy.io import wavfile
import hepta

from tools.hcsn.theta_memory_20261229 import memory
from voice_source import catalog, verify, PIN, SET
from voice_cell import classify, MAIN, MEMORY

HERE = Path(__file__).resolve().parent


def lock():
    top = HERE/"voice_frozen.sha256"
    for path, root in ((top, HERE), (HERE/"hia-vm-sources.sha256",
                                     Path(hepta.__file__).resolve().parents[1])):
        for line in path.read_text().splitlines():
            expected, file = line.split()
            actual = Path(memory.__file__) if file == "theta_memory/memory.py" else root/file
            if sha256(actual.read_bytes()).hexdigest() != expected:
                raise ValueError("source changed: "+file)
    return sha256(top.read_bytes()).hexdigest()


def decode(blob):
    rate, x = wavfile.read(io.BytesIO(blob))
    if rate != 8000 or x.ndim != 1:
        raise ValueError("expected mono 8 kHz")
    return x.astype("f8")


def summary(y, guess, groups, ref):
    mat = np.zeros((10, 11), dtype=int)
    np.add.at(mat, (y, np.where(guess == -1, 10, guess)), 1)
    hit = y == guess
    ok = y == ref
    recall = mat.diagonal()/mat.sum(axis=1)
    return {
        "n": len(y), "correct": int(hit.sum()), "accuracy": float(hit.mean()),
        "rejects": int(mat[:, -1].sum()), "balanced_accuracy": float(recall.mean()),
        "true_by_pred_then_reject": mat.tolist(),
        "primary_correct_only": int((ok & ~hit).sum()),
        "arm_correct_only": int((hit & ~ok).sum()),
        "different_from_primary": int((guess != ref).sum()),
        "sorted_group_accuracy": sorted(float(hit[groups == g].mean()) for g in range(6)),
    }


def evaluate(root):
    frozen = lock()
    rows = catalog(root)
    preds, receipt_hash, program = [], sha256(), None
    for oid, *_, item in rows:
        raw = verify((root/(oid+".wav")).read_bytes(), oid, item["size"])
        pred, vm = classify(decode(raw))
        if program is not None and vm["program_sha256"] != program:
            raise ArithmeticError("HIA program changed")
        program = vm["program_sha256"]
        receipt_hash.update(bytes.fromhex(vm["input_sha256"]))
        receipt_hash.update(np.array(vm["values"], dtype="<i8").tobytes())
        preds.append(pred)
    arms = {k: np.array([v[k] for v in preds]) for k in sorted(preds[0])}
    seals = {k: sha256(g.astype("i1").tobytes()).hexdigest() for k, g in arms.items()}
    # Labels are public in the filenames. No names, paths, IDs or prior
    # results are passed to the scoring model. Score only after all predictions.
    y = np.array([r[1] for r in rows])
    groups = np.array([r[2] for r in rows])
    outside = np.array([r[4] for r in rows])
    result = {"freeze_sha256": frozen, "git_pin": PIN, "blob_set_sha256": SET,
              "prediction_sha256": seals, "primary": MAIN, "theta_modes": MEMORY.size,
              "vm": {"calls": len(rows), "output_integers_checked": 11*len(rows),
                     "program_sha256": program, "input_and_output_sha256": receipt_hash.hexdigest()}}
    for key, idx in (("official_test", np.ones(len(y), bool)), ("history_screen", outside)):
        result[key] = {k: summary(y[idx], g[idx], groups[idx], arms[MAIN][idx])
                       for k, g in arms.items()}
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])), indent=2, allow_nan=False, sort_keys=True))
