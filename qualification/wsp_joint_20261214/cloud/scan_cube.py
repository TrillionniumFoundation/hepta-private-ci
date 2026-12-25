"""All eight published patch subsets on the validation rows used by SCAN gradients.

Run in the pinned WeightCode environment with reproduced public model and deltas.
No evaluation inputs from the final test are used by this comparison.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

os.environ.update(OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
import numpy as np

from weightcode.baselines.instance_io import load_instance
from weightcode.common.identity import params_sha256
from weightcode.data import scan as S
from weightcode.evalkit import scanskill as K
from weightcode.examples.scan import PROGRAM_SHA256, CHILD_SHA256
from weightcode.harness.seqskill import scan_experience

BASE = "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
CHILD = "6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0"
TENSORS = ["tok_emb.weight", "head.weight", "head.bias"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(root):
    d = root / "downloads"
    inst = load_instance(d / "hf/weights/instances/ncc5c260f")
    src = inst.params
    assert params_sha256(src) == BASE
    assert sha(d / "hf/records/sessions/s9be29c2c302e4daa/final/centroid_meanrow_floor.py") == PROGRAM_SHA256
    splits = S.build_condition_splits(d / "scan", "addprim_jump").private
    data = dict(new=splits["V_select"], old=splits["old_select"])
    support, _ = scan_experience(inst)
    labels = set(S.decode(np.concatenate([support["x_prim"], support["x_old"]])))
    assert not any(labels & set(S.decode(x["x"])) for x in data.values())
    delta_path = sorted((root / "runs").glob("*/replay/run/out/deltas.npz"))[-1]
    with np.load(delta_path, allow_pickle=False) as f:
        child = {k: (v.astype(np.float64) + (f[k] if k in f else 0)).astype(np.float32)
                 for k, v in src.items()}
    assert params_sha256(child) == CHILD == CHILD_SHA256
    assert {k for k in src if np.any(child[k] != src[k])} == set(TENSORS)
    out = dict(program_sha256=PROGRAM_SHA256, base_sha256=BASE, child_sha256=CHILD,
               tensors=TENSORS, arms={}, final_test_readout=False)
    for bits in ("000", "111", "001", "010", "011", "100", "101", "110"):
        params = {**src, **{k: child[k] for b,k in zip(bits,TENSORS) if b == "1"}}
        pred = {k: K.predict(inst.forward, params, row["x"], 64) for k,row in data.items()}
        if bits == "000":
            baseline = pred
        metrics = {k: K.part_summary(data[k]["y"], baseline[k], p) for k,p in pred.items()}
        row = dict(metrics=metrics, changed=sum(int(np.count_nonzero(v != src[k])) for k,v in params.items()),
                   params_sha256=params_sha256(params), validation_prediction_sha256={
                       k: hashlib.sha256(np.ascontiguousarray(p, dtype="<i8").tobytes()).hexdigest()
                       for k,p in pred.items()})
        out["arms"][bits] = row
        print("arm", bits, metrics["new"]["fixed"], metrics["old"]["broken"], flush=True)
    assert params_sha256(src) == BASE
    print("complete", json.dumps(out, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
