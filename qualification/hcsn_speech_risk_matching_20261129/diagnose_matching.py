"""Post-hoc check of paid-order contrast under the frozen reference distribution."""
import argparse
import json
from pathlib import Path

import numpy as np

from replay import SEEDS, tensors


def inspect(seed, matching, previous):
    source = matching / f"hcsn-uci-risk-matching-{seed}" / "matching-result"
    prior = previous / f"hcsn-uci-risk-port-{seed}" / "port-result"
    parent = tensors(source / "credit_loss.pt")
    candidate = tensors(source / "matched_put.pt")
    permuted = tensors(source / "matched_permuted.pt")
    output = {"seed": seed, "archived_baselines": {}, "layers": []}
    for arm, prior_arm in (("credit_loss", "credit_loss"), ("raw_put", "american_put")):
        with np.load(source / (arm + "_held.npz")) as current, np.load(prior / (prior_arm + "_held.npz")) as old:
            delta = float(np.max(np.abs(current["logits"] - old["logits"])))
            assert np.array_equal(current["label"], old["label"])
            changed = int(np.sum(current["predicted"] != old["predicted"]))
        output["archived_baselines"][arm] = {"max_logit_abs_difference": delta, "top_one_changed": changed}
    for layer in range(2):
        prefix = f"cells.{layer}."
        moment = candidate[prefix + "reference_moments"]
        credit = parent[prefix + "loss_quotes"].astype(float)
        put = candidate[prefix + "loss_quotes"].astype(float)
        scrambled = permuted[prefix + "loss_quotes"].astype(float)
        records = []
        for v in np.linspace(0, 1, 101):
            matrix = (1 - v) * moment[0] + v * moment[1]
            def interp(pair):
                return (1 - v) * pair[0] + v * pair[1]
            c, p, q = (interp(x) for x in (credit, put, scrambled))
            scale = np.sqrt(c @ matrix @ c)
            p *= scale / np.sqrt(p @ matrix @ p)
            q *= scale / np.sqrt(q @ matrix @ q)
            diff = p - q
            records.append(float(np.sqrt(diff @ matrix @ diff) / scale))
        output["layers"].append({
            "layer": layer, "minimum_relative_rms_of_payment_difference": min(records),
            "maximum_relative_rms_of_payment_difference": max(records),
        })
    a = np.load(source / "matched_put_held_risk.npy").astype(float)
    b = np.load(source / "matched_permuted_held_risk.npy").astype(float)
    output["endpoint_relative_rms_of_payment_difference_vs_matched_put"] = float(np.linalg.norm(a - b) / np.linalg.norm(a))
    with np.load(source / "matched_put_held.npz") as one, np.load(source / "matched_permuted_held.npz") as two:
        output["top_one_changed"] = int(np.sum(one["predicted"] != two["predicted"]))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matching", type=Path)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    result = [inspect(s, args.matching, args.previous) for s in SEEDS]
    print(json.dumps(result, indent=2, allow_nan=False))
