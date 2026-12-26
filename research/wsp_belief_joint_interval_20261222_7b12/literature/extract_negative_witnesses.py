"""Extract finite saved sign-failure witnesses; no inference or candidate edits."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def exact(value):
    return F(float(value))


def extract(evidence, review_path):
    review = load(review_path)
    assert review["comparisons"] == 1280
    worlds = {r["world_id"]: r for r in load(evidence / "confirmation/worlds.json")}
    rows = []
    for result in review["rows"]:
        if result["fosd"]:
            continue
        world = worlds[result["world_id"]]
        folder = evidence / "confirmation" / str(world["world_index"])
        graph = load(folder / result["law"] / "law_graph.json.gz")
        parent = load(folder / result["law"] / "parent.json.gz")
        physical = load(folder / "physical.json.gz")
        with np.load(folder / "full_forwards.npz", allow_pickle=False) as archive:
            data = {k: archive[k].copy() for k in archive.files}
        failures = []
        arm = result["arm"]
        for index, occupied_mass in parent["occupancy"]:
            old, new = int(data["parent_actions"][index]), int(data[arm + "_actions"][index])
            if old == new or old not in (4, 5) or new not in (4, 5):
                continue
            q = exact(graph["posterior"][index])
            reward = lambda action: 1 - 2*q if action == 4 else 2*q - 1
            decrease = reward(old) - reward(new)
            if decrease <= 0:
                continue
            lower, upper = map(exact, data["bounds"][index])
            failures.append({"state_index": index, "state_tick": physical["states"][index]["tick"],
                "parent_occupancy": occupied_mass, "parent_action": old, "candidate_action": new,
                "parent_probability": str(exact(data["parent_belief"][index])),
                "candidate_probability": str(exact(data[arm + "_belief"][index])),
                "learned_bank_probability": str(exact(data["parent_bank"][index, 7])),
                "evaluation_posterior": str(q), "supplied_lower": str(lower), "supplied_upper": str(upper),
                "posterior_covered_at_witness": lower <= q <= upper,
                "conditional_terminal_mean_decrease": str(decrease)})
        assert failures, "a negative CDF needs the expected terminal sign witness"
        chosen = max(failures, key=lambda row: F(row["conditional_terminal_mean_decrease"]))
        rows.append({key: result[key] for key in ("world_id", "law", "split", "arm",
            "candidate_mean_change", "candidate_cvar_change", "maximum_cdf_violation", "violation_payoff",
            "parent_uncovered_expected_visits", "posterior_and_stopping_premises_observed")}
            | {"terminal_sign_failure_states": len(failures), "largest_terminal_failure": chosen,
               "decimal_display": {key: float(F(result[key])) for key in ("candidate_mean_change",
                   "candidate_cvar_change", "maximum_cdf_violation", "violation_payoff")}})
    return {"schema": "hepta.wsp.exact_negative_witnesses.v1", "rows": rows,
        "review_sha256": hashlib.sha256(review_path.read_bytes()).hexdigest(),
        "model_forwards": 0, "optimizer_steps": 0, "candidate_changes": 0,
        "interpretation": "Finite actual confirmation evidence; condition failure and omitted sign test are distinct mechanisms."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_directory", type=Path)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = extract(args.evidence_directory, args.review)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
