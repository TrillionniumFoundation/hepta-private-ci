"""One fixed complete FIT population, two training streams and new confirmation."""

import hashlib
import itertools
import json
from pathlib import Path

from fixed_family import words


def protocol():
    return json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def seed(role, index, purpose, replicate=0, particle=0, step=0):
    return int(identity([protocol()["schema"], role, index, purpose, replicate, particle, step])[:16], 16) % 2**63


def case(role, index, replicate=0):
    allowed = ((role == "FIT" and 0 <= index < 30 and replicate == 0)
               or (role == "TRAIN" and 0 <= index < 120 and replicate in protocol()["training_replicates"])
               or (role == "CONFIRMATION" and 0 <= index < 120 and replicate == 0)
               or (role == "QUALIFICATION" and 0 <= index < 3 and replicate == 0))
    if not allowed:
        raise ValueError("Unregistered scientific case")
    fit_index = index % 30
    mask = (1, 8, 15)[index] if role == "QUALIFICATION" else index % 15 + 1
    input_role, input_index = ("FIT_INPUT", fit_index) if role in ("FIT", "TRAIN") else (role, index)
    row = {"role": role, "index": index, "training_replicate": replicate, "mask": mask,
           "fit_input_index": fit_index if role in ("FIT", "TRAIN") else None,
           "input_seed": seed(input_role, input_index, "input"),
           "target_seeds": [seed(role, index, "target", replicate, i) for i in range(2)],
           "particles": [{"index": i, "actor_seeds": [seed(role, index, "actor", replicate, i, t) for t in range(3)],
                          "core_seeds": [seed(role, index, "core", replicate, i, t) for t in range(3)],
                          "emission_seed": seed(role, index, "emission", replicate, i)} for i in range(4)]}
    return {**row, "case_id": identity(row)}


def runs():
    return [{"run_id": f"{profile}-seed{replicate}", "information_profile": profile,
             "training_replicate": replicate, "learning_rate": protocol()["actor_learning_rate"],
             "estimator": "actor_score_leave_other_complete_path"}
            for profile, replicate in itertools.product(protocol()["information_profiles"], protocol()["training_replicates"])]


def endpoints():
    return [{"endpoint": "ancestor-" + p, "information_profile": p, "run": None} for p in protocol()["information_profiles"]] + [
        {"endpoint": r["run_id"], "information_profile": r["information_profile"], "run": r} for r in runs()] + [
        {"endpoint": "FIT-selected-fixed-word", "information_profile": "fixed_word", "run": None}]


def jobs():
    family = words(190, 3)
    result = [{"job_id": f"FIT/group-{i // 4:03d}", "role": "FIT", "word_indices": list(range(i, min(i + 4, len(family)))),
               "case_indices": list(range(30)), "previous": None}
              for i in range(0, len(family), 4)]
    for run in runs():
        for block in range(8):
            result.append({"job_id": f"TRAIN/{run['run_id']}/{block}", "role": "TRAIN", "run": run,
                           "block": block, "case_indices": list(range(15 * block, 15 * (block + 1))),
                           "previous": None if block == 0 else f"TRAIN/{run['run_id']}/{block - 1}"})
    for endpoint in endpoints():
        for block in range(2):
            result.append({"job_id": f"CONFIRMATION/{endpoint['endpoint']}/{block}", "role": "CONFIRMATION",
                           **endpoint, "block": block, "case_indices": list(range(60 * block, 60 * (block + 1))),
                           "previous": None if endpoint["run"] is None else f"TRAIN/{endpoint['endpoint']}/7"})
    return result


def cases_for(job):
    replicate = job["run"]["training_replicate"] if job["role"] == "TRAIN" else 0
    return [case(job["role"], index, replicate) for index in job["case_indices"]]


def population():
    return {"jobs": jobs(), "fixed_word_family": words(190, 3), "FIT_cases": [case("FIT", i) for i in range(30)],
            "training_streams": {str(rep): [case("TRAIN", i, rep) for i in range(120)]
                                 for rep in protocol()["training_replicates"]},
            "confirmation_cases": [case("CONFIRMATION", i) for i in range(120)],
            "qualification_cases": [case("QUALIFICATION", i) for i in range(3)]}


if __name__ == "__main__":
    import sys
    value = population()
    assert len(value["jobs"]) == 108 and len({j["job_id"] for j in value["jobs"]}) == 108
    with Path(sys.argv[1]).open("x") as handle:
        json.dump({"population": value, "population_sha256": identity(value)}, handle, indent=2, sort_keys=True)
        handle.write("\n")
