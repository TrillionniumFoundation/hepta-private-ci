"""Inspect an existing private pair archive; no fit, labels, or forward calls."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np

RESULT_SHA = "dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55"


def inspect(archive: Path, result: Path) -> dict:
    payload = result.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == RESULT_SHA
    public = json.loads(payload)["experiment"]["margins"]
    raw = archive.read_bytes()
    assert len(raw) == public["private_artifact_bytes"]
    assert hashlib.sha256(raw).hexdigest() == public["private_artifact_sha256"]
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        r = z["real_order"]
        f = z["fp32_order"]
        winner = z["source_winner"]
        real_stable = z["real_stable"]
        fp_stable = z["fp32_stable"]
        n = public["summary"]["all"]["inputs"]
        assert r.shape == f.shape == (n, 7, 7)
        assert winner.shape == real_stable.shape == fp_stable.shape == (n,)
        assert np.isin(r, [-1, 0, 1]).all() and np.isin(f, [-1, 0, 1]).all()
        assert np.array_equal(r, -r.transpose(0, 2, 1))
        assert np.array_equal(f, -f.transpose(0, 2, 1))
        assert not np.diagonal(r, axis1=1, axis2=2).any()
        assert not np.diagonal(f, axis1=1, axis2=2).any()
        assert (r[f != 0] == f[f != 0]).all()
        assert np.all(~fp_stable | real_stable)
        for orders, stable in ((r, real_stable), (f, fp_stable)):
            recomputed = np.array([
                all(orders[i, j, k] > 0 for k in range(7) if k != j)
                for i, j in enumerate(winner)
            ])
            assert np.array_equal(recomputed, stable)
        observed = {
            "real_linear_argmax_change_impossible": int(real_stable.sum()),
            "fp32_argmax_change_impossible": int(fp_stable.sum()),
            "real_robust_pair_orders": int(np.count_nonzero(np.triu(r, 1))),
            "fp32_robust_pair_orders": int(np.count_nonzero(np.triu(f, 1))),
        }
        for key, value in observed.items():
            assert value == public["summary"]["all"][key], key
    return {
        "schema": "hepta.wsp.parent-budget-pair-local-inspection.v1",
        "public_result_sha256": RESULT_SHA,
        "private_pair_sha256": hashlib.sha256(raw).hexdigest(),
        "private_pair_bytes": len(raw),
        "all_four_aggregate_counts_match": True,
        "counts": observed,
        "raw_signs_antisymmetric": True,
        "fp32_certified_orders_subset_of_real": True,
        "winner_stability_recomputed_from_pair_signs": True,
        "new_fit_or_forward": False,
        "label_level_counts_recomputed": False,
        "display_float_bounds_used_for_certification": False,
        "raw_private_row_data_excluded": True,
        "numpy": np.__version__,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive, args.result), sort_keys=True, indent=2))
