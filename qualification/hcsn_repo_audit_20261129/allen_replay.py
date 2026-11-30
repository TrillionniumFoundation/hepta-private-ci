"""Re-score the held Allen Ramp recordings at PR 7282 and test donor sensitivity."""
import argparse
import hashlib
import io
import itertools
import json
import tarfile
from pathlib import Path

import numpy as np


def replay(bundle_dir: Path, manifest: dict, donors: dict) -> dict:
    arms = ["dual", "equity", "loss", "no_price", "lif", "constant", "glm", "hard_lif"]
    identical = {"equity": True, "no_price": True, "lif": True, "constant": True}
    counts = {"files_verified": 0, "sweeps": 0, "occupied_bins": 0, "bins": 0}
    per_donor = {}
    for specimen, donor in sorted(donors["specimens"].items()):
        if donor["role"] != "held":
            continue
        bundle = bundle_dir / f"specimen-{specimen}.tar.gz"
        content = bundle.read_bytes()
        record = manifest[bundle.name]
        assert len(content) == record["bytes"]
        assert hashlib.sha256(content).hexdigest() == record["sha256"]
        members = {}
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as tar:
            for info in tar:
                assert info.isfile() and info.name not in members
                raw = tar.extractfile(info).read()
                assert hashlib.sha256(raw).hexdigest() == record["members"][info.name]
                members[info.name] = raw
        assert members.keys() == record["members"].keys()
        counts["files_verified"] += len(members)
        meta = json.loads(members[f"source/{specimen}/attempt-v2.json"])
        signals = np.load(io.BytesIO(members[f"source/{specimen}/signals-v2.npz"]), allow_pickle=False)
        n_bins = 0
        n_seconds = 0.0
        totals = {arm: np.zeros(3) for arm in arms}
        for index, entry in enumerate(meta["sweeps"]):
            sweep = entry["row"]["sweep_number"]
            occupied = signals[f"occupied_counts_{index}"] > 0
            counts["sweeps"] += 1
            counts["occupied_bins"] += int(occupied.sum())
            counts["bins"] += occupied.size
            n_bins += occupied.size
            n_seconds += occupied.size * entry["bin_seconds"]
            hits = np.flatnonzero(occupied)
            end = int(hits[0]) + 1 if hits.size else occupied.size
            preds = {}
            for arm in arms:
                key = (f"hard-lif/{specimen}-{sweep}.npz" if arm == "hard_lif"
                       else f"results/{arm}-{specimen}-{sweep}.npz")
                with np.load(io.BytesIO(members[key]), allow_pickle=False) as output:
                    preds[arm] = output["probability"]
                prob = preds[arm]
                assert prob.shape == occupied.shape
                assert np.all((0 < prob) & (prob < 1))
                loss = np.where(occupied, -np.log(prob), -np.log1p(-prob))
                totals[arm] += [loss.sum(), np.square(prob - occupied).sum(), loss[:end].sum()]
            for arm in identical:
                identical[arm] &= bool(np.array_equal(preds["dual"], preds[arm]))
        assert donor["donor_id"] not in per_donor
        per_donor[donor["donor_id"]] = {
            arm: (v / [n_seconds, n_bins, len(meta["sweeps"])]).tolist()
            for arm, v in totals.items()
        }
    arms_by_donor = {
        arm: np.array([r[arm] for r in per_donor.values()]) for arm in arms
    }
    sensitivity = {}
    for arm, column in [("loss", 0), ("glm", 0), ("glm", 2), ("hard_lif", 0)]:
        diff = arms_by_donor["dual"][:, column] - arms_by_donor[arm][:, column]
        loo = (diff.sum() - diff) / (len(diff) - 1)
        actual = abs(float(diff.mean()))
        reference = [abs(float((diff * np.asarray(sign)).mean()))
                     for sign in itertools.product([1, -1], repeat=len(diff))]
        sensitivity[f"dual_minus_{arm}_column_{column}"] = {
            "positive_donors": int((diff > 0).sum()), "negative_donors": int((diff < 0).sum()),
            "differences_by_donor": diff.tolist(),
            "mean": float(diff.mean()), "leave_one_donor_out_mean_range": [float(loo.min()), float(loo.max())],
            "two_sided_sign_flip_p_if_independent_symmetric_differences":
                sum(x >= actual - 1e-12 for x in reference) / len(reference),
        }
    return {
        "source_pr": 7282, "source_commit": "52b0132983bcb3a68473a249edb10328fdd08635",
        "unit": "eight historical held donors; each donates one specimen", "counts": counts,
        "columns": ["nll_nats_per_second", "brier_per_bin", "nll_first_or_censored_per_sweep"],
        "per_donor": per_donor, "donor_equal_means": {k: v.mean(axis=0).tolist() for k, v in arms_by_donor.items()},
        "bitwise_identical_to_dual_across_all_sweeps": identical,
        "post_hoc_donor_sensitivity": sensitivity,
        "interpretation": "Post-hoc reused held cohort. Leave-one-out ranges describe donor influence, not confidence intervals. Sign-flip values assume independent, sign-exchangeable donor-level differences under the null. No multiplicity adjustment."
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle_dir", type=Path, help="Directory containing PR 7282 evidence/specimen-*.tar.gz")
    parser.add_argument("manifest", type=Path, help="PR 7282 evidence/original_manifest.json")
    parser.add_argument("donors", type=Path, help="PR 7282 donor_summary.json")
    args = parser.parse_args()
    result = replay(args.bundle_dir, json.loads(args.manifest.read_text()), json.loads(args.donors.read_text()))
    print(json.dumps(result, indent=2, allow_nan=False))
