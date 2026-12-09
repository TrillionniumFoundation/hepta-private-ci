"""Complete paired generator-training population, with no scientific draws."""

import itertools
from pathlib import Path

from admission import read, require
from plan import identity, possible_addresses, seed


def protocol():
    return read(Path(__file__).with_name("PROTOCOL.json"))


def runs(p):
    return [{"run_id": f"{arm}-seed{rep}", "arm": arm,
             "training_replicate": rep, "learning_rate": p["learning_rates"][0]}
            for arm, rep in itertools.product(p["arms"], p["training_replicates"])]


def case(p, role, replicate, index):
    limit = {"PREFLIGHT": 3, "TRAIN": p["updates_per_run"], "FIT": 30, "CONFIRMATION": 120}[role]
    require(0 <= index < limit and ((role == "TRAIN" and replicate in p["training_replicates"])
            or (role != "TRAIN" and replicate == 0)), "Case outside registered population")
    mask = (1, 8, 15)[index] if role == "PREFLIGHT" else index % 15 + 1
    namespace = p["schema"] + f"/{role}/rep-{replicate}/case-{index}"
    input_index = index % 30 if role == "TRAIN" else index
    input_namespace = p["schema"] + f"/{role}/public-{input_index}"
    row = {"role": role, "training_replicate": replicate, "index": index, "mask": mask,
           "namespace": namespace, "input_seed": seed(input_namespace, mask, "input", ()),
           "root_namespaces": [namespace + f"/root-{j}" for j in range(4)],
           "target_seeds": [seed(namespace, mask, "target", (j,)) for j in range(2)],
           "shape_mode": "forced_off_path_bridge" if role == "PREFLIGHT" else "registered_auxiliary_law"}
    row["case_id"] = identity(row)
    return row


def jobs(p):
    result = [{"job_id": "PREFLIGHT", "role": "PREFLIGHT", "previous": None,
               "cases": [case(p, "PREFLIGHT", 0, i) for i in range(3)]}]
    for run in runs(p):
        for block in range(p["updates_per_run"] // 15):
            name = run["run_id"]
            result.append({"job_id": f"TRAIN/{name}/{block}", "role": "TRAIN", "run": run,
                           "block": block, "previous": None if block == 0 else f"TRAIN/{name}/{block-1}",
                           "cases": [case(p, "TRAIN", run["training_replicate"], i)
                                     for i in range(15*block, 15*(block+1))]})
    for role, size in (("FIT", 15), ("CONFIRMATION", 60)):
        for endpoint in ["ancestor", *[run["run_id"] for run in runs(p)]]:
            for block in range(2):
                result.append({"job_id": f"{role}/{endpoint}/{block}", "role": role,
                               "endpoint": endpoint, "block": block,
                               "previous": None if endpoint == "ancestor" else f"TRAIN/{endpoint}/7",
                               "cases": [case(p, role, 0, i) for i in range(size*block, size*(block+1))]})
    require(len(result) == 101 and len({j["job_id"] for j in result}) == 101, "Job population changed")
    return result


def innovation_admission(p, rr_profile):
    """Hash all possible coordinates; arm/model pairing and repeated inputs explicit."""
    rows = [case(p, "PREFLIGHT", 0, i) for i in range(3)]
    rows += [case(p, "TRAIN", rep, i) for rep in p["training_replicates"] for i in range(120)]
    rows += [case(p, role, 0, i) for role, limit in (("FIT", 30), ("CONFIRMATION", 120)) for i in range(limit)]
    addresses = possible_addresses(rr_profile)
    values, public = [], set()
    for row in rows:
        public.add(row["input_seed"])
        values.extend(row["target_seeds"])
        for namespace in row["root_namespaces"]:
            values.extend(seed(namespace, row["mask"], "core", a) for a in addresses)
            values.extend(seed(namespace, row["mask"], "emission", a) for a in addresses if len(a) == 3)
            if row["role"] != "PREFLIGHT":
                values.extend(seed(namespace, row["mask"], "shape", (*a, trial))
                              for a in [(), *[a for a in addresses if len(a) < 3]] for trial in range(4))
    require(len(values) == len(set(values)) and not set(values) & public, "Owned innovation collision")
    return {"possible_nonpublic_coordinates": len(values), "distinct_public_coordinates": len(public),
            "ordered_nonpublic_coordinates_sha256": identity(values), "public_coordinates_sha256": identity(sorted(public)),
            "training_public_reuse": "same30 public inputs for all8 arms/runs, four epochs; fresh stochastic paths each epoch",
            "intentional_pairing": "same training-replicate innovations across four arms; same FIT/CONF innovations across9 endpoints",
            "preflight_replay": "12 original references intentionally reuse the12 selected candidate path coordinates",
            "primary_auxiliary_shapes_drawn": False, "PRNG_IID_is_a_mathematical_assumption": True}


def prefix(p, run, count):
    return [case(p, "TRAIN", run["training_replicate"], i)["case_id"] for i in range(count)]
