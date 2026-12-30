"""After-the-fact L-infinity certificates for the two large-stem readout checks.

This checks perturbations of the recorded features, with exact integer
comparisons. No labels are used and the body is not re-evaluated.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pen_cell
from trace804 import require, digest

Q = 1 << 24


def margins(m, h, report, reference):
    W = np.rint(m.w*Q).astype(np.int64)
    B = np.rint(m.b*Q).astype(np.int64)
    H = np.rint(h*Q).astype(np.int64)
    require(H.shape == (3498,192) and W.shape == (810,192), "shape")
    require(abs(W).max() <= 4*Q and abs(H).max() <= 8*Q and abs(B).max() <= 64*Q, "arithmetic range")
    I = H@W.T + B*Q
    k = I.argmax(axis=1)
    pred = m.labels[k]
    l1 = np.empty((len(W),len(W)),np.int64)
    for i in range(0,len(W),16):
        l1[i:i+16] = np.abs(W[i:i+16,None,:]-W[None,:,:]).sum(axis=2)
    own = I[np.arange(len(h)),k]
    gap = own[:,None]-I
    others = m.labels[None,:] != pred[:,None]
    baseline = m.logits_h(h).argmax(axis=1)
    require(digest(baseline.astype("u1").tobytes()) ==
            reference["bypass"]["predictions_sha256"], "different classifier")
    out = {}
    for test, key in (("projection","max_abs_only_projection"),("full","max_abs_full")):
        eps = float(report[key])
        radius = 1+math.ceil(math.nextafter(eps,math.inf)*Q)
        require(0 < radius <= Q, "error out of profile")
        penalty = radius*l1[k]+(np.abs(H).sum(axis=1)+192*radius+Q)[:,None]
        lower = np.where(others,gap-penalty,np.iinfo(np.int64).max).min(axis=1)
        certified = int(np.count_nonzero(lower>0))
        require(np.all(pred[lower>0] == baseline[lower>0]), "decision error")
        require(certified <= len(H)-reference[test]["flips"], "inconsistent count")
        out[test] = dict(error_sup=eps, radius_q24=radius, certified_rows=certified,
                         unknown_rows=len(H)-certified, worst_numerator=int(lower.min()),
                         denominator=Q*Q)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    parser.add_argument("checkpoint",type=Path)
    args = parser.parse_args()
    raw = (HERE/"RESULTS.json").read_bytes()
    record = json.loads(raw)
    require(record["source"] == digest((HERE/"run.py").read_bytes()), "program changed")
    xy, _ = pen_cell.read_rows(args.data,"test")
    h = pen_cell.encode(xy, "paired")
    result = {"report":digest(raw),"script":digest(Path(__file__).read_bytes())}
    for name, checkpoint in (("paired","paired.npz"),("literal","paired_literal.npz")):
        m = pen_cell.PenHead.load(args.checkpoint/checkpoint)
        require(m.digest() == record[name]["head"],"head mismatch")
        result[name] = margins(m,h,record["observations"],record[name]["observations"])
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
