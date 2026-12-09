"""Integrate two registered categorical heads in retained native delivery packets."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path


INDICES_SHA = "57bdd405a72054b39279286a2822bfcd9dd0e068000b481d7f013285472d1f38"
DELIVERIES = {
    ("pooled", "BEFORE"): "5dfcf301817399e156b0a51521817a306c1c7cceb39dcbe627e8efeb36e1b605",
    ("ordered", "BEFORE"): "76b6411ea0ea5d28a4650f7c6b87e1c61fac2c75763f41d26d19ffe5c64eb7bb",
    ("pooled", "AFTER"): "28173bd85de123baf293cccf1cd2870216d54848aca8e98602ba05045c7f86f9",
    ("ordered", "AFTER"): "91d43d4c9f9f231c30d0d5b7bd56a666a48c0174b76113fcce6593118351dd3b",
}


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check(value, message):
    if not value:
        raise ValueError(message)


def exact(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator),
            "approximation": float(value)}


def normalized(weights, count):
    import torch
    check(weights.dtype == torch.float64 and weights.device.type == "cpu" and weights.shape == (count,),
          "Registered raw allocation shape, precision, or device differs")
    numbers = tuple(Fraction.from_float(n) for n in weights.tolist())
    mass = sum(numbers)
    check(mass > 0 and all(n >= 0 for n in numbers), "Illegal categorical distribution")
    return tuple(n / mass for n in numbers)


def read_cell(root, arm, phase, indices):
    import torch
    filename = root / arm / phase / "DELIVERY.json"
    check(sha(filename) == DELIVERIES[arm, phase], "Original delivery summary differs")
    delivered = json.loads(filename.read_bytes())
    cases, seen = [], set()
    groups = {}
    sums = dict.fromkeys(("p", "collision", "p_only_q_upper"), Fraction(0))
    max_disagreement = Fraction(0)
    for row in delivered["rows"]:
        sid, mask, orientation = (row[key] for key in ("source", "mask", "orientation"))
        key = (sid, mask, orientation)
        check(key not in seen and orientation in (0, 1) and row["target"] == [0, orientation], "Duplicate or different case")
        seen.add(key)
        path = root / arm / phase / f"s{sid:02d}-m{mask:02d}-o{orientation}" / "RECORDED_PATH.pt"
        name = path.relative_to(root).as_posix()
        stored = row["path"]
        check(stored["file"] == name and stored["bytes"] == path.stat().st_size == indices[name]["bytes"]
              and stored["sha256"] == sha(path) == indices[name]["sha256"], "Weight packet identity differs")
        packet = torch.load(path, map_location="cpu", weights_only=True)
        a, b = (normalized(t, n) for t, n in zip(packet["text_probabilities"], (63, 17), strict=True))
        p = a[0] * b[orientation]
        collision = sum(x * x for x in a) * sum(y * y for y in b)
        check(Fraction(1, 1071) <= collision <= 1, "Invalid 1071-class collision probability")
        error = abs(p - Fraction.from_float(row["target_joint_probability"]))
        max_disagreement = max(max_disagreement, error)
        sums["p"] += p
        sums["collision"] += collision
        sums["p_only_q_upper"] += (5 - 2 * p + p*p + (1-p)*(1-p)) / 6
        groups.setdefault((sid, mask), {})[orientation] = (a, b)
        cases.append({"source": sid, "mask": mask, "orientation": orientation, "raw_file_sha256": stored["sha256"],
                      "target_probability": exact(p), "conditional_collision": exact(collision)})
    check(len(seen) == 24 and len(groups) == 12 and all(set(d) == {0, 1} for d in groups.values()),
          "The balanced held-out case population differs")
    shared = sum(laws[0] == laws[1] for laws in groups.values())
    if arm == "pooled" or phase == "BEFORE":
        check(shared == 12, "Paired invariant fails for the registered pool/initial arm")
    p, col = sums["p"] / 24, sums["collision"] / 24
    q_hit = 1 - p / 2
    q_proper = (5 - 2 * p + col) / 6
    check(q_proper <= sums["p_only_q_upper"]/24, "Off-target concentration envelope")
    if shared == 12:
        check(q_proper >= Fraction(3, 4) and p <= Fraction(1, 2), "Equal-law balanced-pair ceiling")
    result = {"mean_target_probability": exact(p), "mean_conditional_collision": exact(col),
              "direct_match_harmonic": exact(1/q_hit), "direct_match_reciprocal": exact(q_hit),
              "conditional_text_delta_proper_q": exact(q_proper), "conditional_text_delta_proper_H": exact(1/q_proper),
              "target_probability_only_proper_q_upper": exact(sums["p_only_q_upper"]/24),
              "max_difference_from_original_reported_exp_of_joint_log_probability": exact(max_disagreement),
              "exact_equal_text_law_pairs": shared, "cases": cases}
    return result, q_hit, q_proper


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_run", type=Path)
    parser.add_argument("new_result", type=Path)
    args = parser.parse_args()
    root = args.original_run.resolve()
    index = root / "ALL_FILES.json"
    check(sha(index) == INDICES_SHA, "Whole original file index identity differs")
    entries = json.loads(index.read_bytes())["files"]
    indices = {row["path"]: row for row in entries}
    check(len(indices) == len(entries), "Repeated raw index path")
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    rng = torch.get_rng_state().clone()
    cells, metrics = {}, {}
    for arm, phase in DELIVERIES:
        key = f"{arm}_{phase.lower()}"
        cells[key], *metrics[key] = read_cell(root, arm, phase, indices)
    check(torch.equal(rng, torch.get_rng_state()), "Read-only analysis consumed global Torch RNG")
    check(metrics["pooled_before"] == metrics["ordered_before"], "Initial law parity")
    fit, ordered = metrics["pooled_after"], metrics["ordered_after"]
    result = {"scope": "Exploratory conditional reanalysis of all 96 retained native text laws at their recorded post-core states",
              "original_index_sha256": INDICES_SHA, "analysis_source_sha256": sha(Path(__file__)),
              "cells": cells, "ordered_minus_pooled_after": {
                  "direct_match_H": exact(1/ordered[0]-1/fit[0]),
                  "text_delta_proper_H": exact(1/ordered[1]-1/fit[1]),
                  "reduction_in_text_delta_proper_reciprocal": exact(fit[1]-ordered[1])},
              "whole_independent_core_law_collision_identified": False,
              "torch_version": str(torch.__version__), "original_complete_weight_packets_read": 96,
              "new_neural_forward_calls": 0, "categorical_draws": 0, "new_optimizer_updates": 0, "new_provider_calls": 0}
    with args.new_result.open("x", encoding="utf-8") as output:
        json.dump(result, output, sort_keys=True, indent=2, allow_nan=False)
        output.write("\n")
    brief = {k: {name: v["approximation"] for name, v in row.items()
                 if type(v) is dict and "approximation" in v} for k, row in cells.items()}
    print(json.dumps({"result_sha256": sha(args.new_result), "bytes": args.new_result.stat().st_size,
                      "cells": brief, "new_model_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
