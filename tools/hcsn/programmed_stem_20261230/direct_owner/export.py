"""Independently replay the frozen direct editor and export the signed-test inputs.

Usage from the project directory, with an absent output directory:
    OPENBLAS_NUM_THREADS=1 python direct_owner/export.py DATA weights OUT
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
from pen_cell import PenHead, compile_head, read_rows, self_edit

def check(x):
    if not x:
        raise ValueError("inconsistent paired edit")


def dense(h):
    return np.column_stack([h.w, h.b]).astype('<f8').tobytes()


def main(data, weights, out):
    lock = json.loads((HERE / 'PEN_LOCK.json').read_text())
    for name, digest in lock["sources"].items():
        check(sha256((HERE / name).read_bytes()).hexdigest() == digest)
    locked = lock["heads"]["paired"]
    old = PenHead.load(weights / 'paired_literal.npz')
    new = PenHead.load(weights / 'paired.npz')
    x, _ = read_rows(data, 'fit')
    check(len(x) == 5999 and old.arm == new.arm == 'paired')
    check(old.digest() == locked['authored'] == compile_head('paired', True).digest())
    h, logs = self_edit(old, x)
    check(h.digest() == locked['deployed_research_copy'] == new.digest())
    check(logs == locked['edits'] and np.array_equal(old.labels, new.labels))
    check(old.w.shape == new.w.shape == (810, 192))
    a, b = dense(old), dense(new)
    hashes = [sha256(value).hexdigest() for value in (a, b)]
    width = 8 * 193
    changes = sum(a[i:i+width] != b[i:i+width] for i in range(0,len(a),width))
    check(changes == 398)
    # Evaluate both files as raw rows, without invoking the PenHead classifier.
    anchor = old.w * 0.5
    outputs = []
    for raw in (a, b):
        m = np.frombuffer(raw, '<f8').reshape(810, 193)
        score = anchor @ m[:,:-1].T + m[:,-1]
        result = np.stack([score[:,old.labels == j].max(1) for j in range(10)],1).argmax(1)
        check(np.array_equal(result, old.labels))
        outputs.append(sha256(result.astype('u1').tobytes()).hexdigest())
    receipt = dict(shape=[810,193], representation='f64le-bias-last', changed_rows=changes,
                   protected_examples=810, regressions=0, generations=logs,
                   anchor_predictions_sha256=outputs, base_sha256=hashes[0],child_sha256=hashes[1],
                   ordered_class_ids_sha256=sha256(old.labels.astype('u1').tobytes()).hexdigest(),
                   fit_sha256=sha256((data / 'fit_inputs.bin').read_bytes()).hexdigest(),
                   pen_lock_sha256=sha256((HERE / 'PEN_LOCK.json').read_bytes()).hexdigest())
    out.mkdir()
    (out / 'base.f64').write_bytes(a)
    (out / 'child.f64').write_bytes(b)
    (out / 'paired_replay.json').write_text(json.dumps(receipt,sort_keys=True,indent=1)+'\n')
    print(hashes, sha256((out / 'paired_replay.json').read_bytes()).hexdigest())


if __name__ == "__main__":
    main(*map(Path,sys.argv[1:]))
