"""Complete population of a paired 2x2 estimator/learning-rate intervention."""

import hashlib
import itertools
import json
from pathlib import Path


def read_protocol():
    return json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def runs():
    p = read_protocol()
    result = []
    for estimator, rate, replicate in itertools.product(p["estimators"], p["learning_rates"], p["training_replicates"]):
        label = "raw" if estimator == "parent_target_text_rb" else "cv"
        result.append({"run_id": f"{label}-lr{rate:g}-seed{replicate}", "estimator": estimator,
                       "learning_rate": rate, "training_replicate": replicate})
    return result


def case(role, replicate, index):
    p = read_protocol()
    if not ((role == "TRAIN" and replicate in p["training_replicates"] and 0 <= index < 30)
            or (role == "CONFIRMATION" and replicate == 0 and 0 <= index < 120)):
        raise ValueError("Case outside the complete frozen population")

    def seed(purpose, particle=0, step=0):
        return int(identity([p["schema"], role, replicate, index, purpose, particle, step])[:16], 16) % 2**63

    row = {"role": role, "training_replicate": replicate, "index": index, "mask": index % 15 + 1,
           "input_seed": seed("input"), "target_seeds": [seed("target", j) for j in range(2)],
           "particles": [{"index": j, "core_seeds": [seed("core", j, t) for t in range(3)],
                          "emission_seed": seed("emission", j)} for j in range(4)]}
    return {**row, "case_id": identity(row)}


def jobs():
    result = []
    for run in runs():
        for block in (0, 1):
            result.append({"role": "train", "run": run, "block": block,
                           "job_id": f"TRAIN/{run['run_id']}/{block}",
                           "previous": None if block == 0 else f"TRAIN/{run['run_id']}/0",
                           "cases": [case("TRAIN", run["training_replicate"], i) for i in range(15*block, 15*(block+1))]})
    for endpoint in ["ancestor", *[r["run_id"] for r in runs()]]:
        for block in (0, 1):
            result.append({"role": "evaluate", "endpoint": endpoint, "block": block,
                           "job_id": f"CONFIRMATION/{endpoint}/{block}",
                           "previous": None if endpoint == "ancestor" else f"TRAIN/{endpoint}/1",
                           "cases": [case("CONFIRMATION", 0, i) for i in range(60*block, 60*(block+1))]})
    return result


if __name__ == "__main__":
    import sys
    values = jobs()
    assert len(values) == 34 and len({j["job_id"] for j in values}) == 34
    with Path(sys.argv[1]).open("x") as handle:
        json.dump({"jobs": values, "population_sha256": identity(values)}, handle, indent=2, sort_keys=True)
        handle.write("\n")
