"""Write deterministic mathematical fixtures; not worlds or real-policy outputs."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

LABELS = ("e6", "zero159", "teacher_occupancy_direct__budget_bias",
          "teacher_occupancy_adam__budget_bias")
LAWS = ("learned", "independent")


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def build(root):
    root = Path(root)
    root.mkdir(exist_ok=False)
    pairs = []
    for pair_id in range(8):
        pair = {"pair_id": pair_id}
        for domain_id, (cohort, maximum_loss) in enumerate((("iid", Fraction(61, 40)),
                                                          ("ood", Fraction(41, 20)))):
            laws = {}
            for law_id, law in enumerate(LAWS):
                policies = {}
                for policy_id, label in enumerate(LABELS):
                    high_mass = Fraction((pair_id + 2 * policy_id + domain_id + law_id) % 15 + 1, 16)
                    policies[label] = {
                        "payoff": [[str(-maximum_loss), str(high_mass)], ["1", str(1 - high_mass)]],
                        "mean": str(1 - high_mass * (1 + maximum_loss)),
                        "calls": str(1 + (pair_id + 2 * policy_id + 3 * domain_id + law_id) % 7),
                        "fees": "0", "completion": "1"}
                laws[law] = policies
            record_index = 2 * pair_id + domain_id
            name = "synthetic-pair-%02d-%s" % (pair_id, cohort)
            record = {"name": name, "index": record_index, "split": cohort, "laws": laws,
                      "synthetic_component_fixture": True, "not_a_physical_world": True}
            raw = wire(record)
            filename = "record_%03d.jsonl" % record_index
            with (root / filename).open("xb") as out:
                out.write(raw)
            pair[cohort] = {"pair_id": pair_id, "cohort": cohort, "record_index": record_index,
                            "record_name": name, "file": "fixtures/" + filename,
                            "identity": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}}
        pairs.append(pair)
    manifest = {"schema": "hepta.paired-statistics.synthetic-fixtures.v1", "pairs": pairs,
                "real_worlds": 0, "independence_claim": False, "new_model_policy_PMFS": 0,
                "synthetic_distribution_descriptors": 128,
                "scope": "mathematical interval fixtures only; no physical fee/payoff trajectory claim",
                "recipe": {"losses": {"iid": ["-1", "61/40"], "ood": ["-1", "41/20"]},
                    "high_mass": "((pair_id+2*policy_id+domain_id+law_id)%15+1)/16",
                    "calls": "1+(pair_id+2*policy_id+3*domain_id+law_id)%7",
                    "fees": "0", "completion": "1"}}
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    with (root / "MANIFEST.json").open("xb") as out:
        out.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1]), sort_keys=True))
