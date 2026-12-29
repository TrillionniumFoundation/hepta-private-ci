"""Conditional stability of HIA threshold decisions given a score error bound."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from tools.hcsn.semantic_stem_20261228 import fields
from tools.hcsn.renewal_evidence_20261228.qualify_hia import Q, require


def check(predictions, size):
    meta = json.loads((predictions/(size+".json")).read_bytes())
    with np.load(predictions/(size+".npz"), allow_pickle=False) as saved:
        raw = saved["scores"]
    require(raw.ndim == 2 and raw.shape[1] == 4 and raw.dtype == np.float32 and
            np.isfinite(raw).all() and fields.digest(raw) == meta["score_hash"], "frozen scores")
    values = raw.astype(np.float64)
    top_two = np.sort(values, axis=1)[:, -2:]
    top = top_two[:, 1]
    lead = top - top_two[:, 0]
    accepted = (top >= 143/1000) & (lead >= 32/1000)
    reference = fields.decide(raw)
    require(np.array_equal(reference, np.where(accepted, 1+values.argmax(axis=1), 0)),
            "Float32 comparison near the threshold")
    lower_radius = np.where(accepted,
                            np.minimum(top-.143, (lead-.032)/2),
                            np.maximum(.143-top, (.032-lead)/2))
    # Define equality as unresolved. Account for Q24 half-unit quantization
    # and a conservative absolute slack for Float64 comparisons on [-16,16].
    epsilon = 1e-4
    guard = epsilon+.5/Q+1e-12
    stable = (lower_radius > guard) & (np.max(abs(values), axis=1) + guard < 16)
    return dict(size=size, manifest=meta["parent"], score_hash=meta["score_hash"],
                patterns=len(values), stable_if_max_error_le_1e_4=int(stable.sum()),
                min_radius_before_guard=float(np.min(lower_radius)), total_guard=guard)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    print(json.dumps(dict(scope="Conditional margin check. No HIA forward outside the sampled cases.",
                     checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                     sizes=[check(args.predictions, k) for k in ("0.1B", "0.5B", "1B")]),
                     indent=2, allow_nan=False))
