"""CPU conditioning diagnostic from the frozen synthetic HX 24 x 4 fixture.

The known fixture field supplies two exact logits rows per trial, after the
specified observation rounding. The remaining twenty rows measure interpolation
on a constructed affine family, never independent task quality or RSI.
"""
import argparse
import hashlib
from itertools import combinations
import json
from pathlib import Path

import numpy as np

if __package__:
    from .protected import edit
else:
    from protected import edit


FIXTURE_HASH = "e4a0d7e40fe3dfa54c0a936a3addbfd9b03891a86a1b15d95c9d76c2fc2dadbc"
FIXTURE_PATH = "tools/hcsn/hx_readout_20261229/RESULTS.local.json"


def run(path):
    contents = path.read_bytes()
    if hashlib.sha256(contents).hexdigest() != FIXTURE_HASH:
        raise ValueError("unrecognized HX fixture")
    fixture = json.loads(contents)["fixture"]
    h = np.array(fixture["hidden"], dtype=np.float32)
    w = np.array(fixture["prior"], dtype=np.float32)
    expected = np.array(fixture["retained_fixture_field"], dtype=np.float64)
    k = h[:2]
    q = np.linalg.qr(k.astype(np.float64).T, mode="complete")[0][:, 2:]
    pairs = list(combinations(range(2, 24), 2))
    # Select the pair before computing any targets, using projected key area.
    volume = np.array([abs(np.linalg.det(h[list(pair)] @ q)) for pair in pairs])
    designs = {"first": 0, "largest_area": int(volume.argmax()),
               "smallest_area": int(volume.argmin())}
    truth = h.astype(np.float64) @ expected.T
    result = {"fixture": FIXTURE_PATH, "fixture_sha256": FIXTURE_HASH,
              "pairs": len(pairs), "keep": [0, 1], "outputs": 7, "budget": 1.,
              "scope": "post-hoc synthetic affine rule, no new HCSN execution or task labels",
              "profiles": {}}
    for bits in [None, 24, 12]:
        rows = []
        for i, pair in enumerate(pairs):
            indices = list(pair)
            others = sorted(set(range(2, 24)) - set(pair))
            y = truth[indices]
            if bits is not None:
                y = np.rint(y * 2**bits) / 2**bits
            record = {"edit": indices, "area": float(volume[i]), "other_rows": len(others)}
            try:
                edited, stats = edit(w, h[indices], y, k, max_norm=1.)
            except ValueError as exc:
                record["rejected"] = str(exc)
            else:
                record["stored_norm"] = stats["stored_norm"]
                record["condition"] = stats["condition_normalized_projected"]
                record["keep_max_abs"] = stats["fp32_replay"]["batch"]["keep_max_abs"]
                record["other_max_abs"] = float(np.max(abs(h[others] @ edited.T - truth[others])))
            rows.append(record)
        errors = [r["other_max_abs"] for r in rows if "other_max_abs" in r]
        result["profiles"]["raw" if bits is None else f"rounded_2^-{bits}"] = {
            "accepted": len(errors), "rejected": len(pairs)-len(errors),
            "errors_median": float(np.median(errors)) if errors else None,
            "errors_max": max(errors, default=None),
            "examples": {name: rows[i] for name, i in designs.items()},
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=Path(FIXTURE_PATH))
    args = parser.parse_args()
    print(json.dumps(run(args.fixture), indent=2, allow_nan=False))
