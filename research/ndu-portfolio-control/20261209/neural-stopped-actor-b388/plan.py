"""Complete predeclared stopped-tree population; no topology or NN preinspection."""

import itertools
from pathlib import Path

from common import identity, read, require, sha


def protocol():
    return read(Path(__file__).with_name("PROTOCOL.json"))


def old_seed(index, purpose, particle=0, step=0):
    values = [protocol()["old_actor_schema"], "QUALIFICATION", index, purpose, 0, particle, step]
    return int(identity(values)[:16], 16) % 2**63


def old_particle(mask):
    index = protocol()["masks"].index(mask)
    return {"index": 0, "actor_seeds": [old_seed(index, "actor", 0, t) for t in range(3)],
            "core_seeds": [old_seed(index, "core", 0, t) for t in range(3)],
            "emission_seed": old_seed(index, "emission")}


def cases():
    p = protocol()
    result = []
    records = [("PARITY", mask, 0, [1, 1, 1], None) for mask in p["masks"]]
    records += [("MAXIMUM", 15, 0, [4, 2, 2], ["shared", "shared", "shared", "stop"]),
                ("IMMEDIATE_STOP", 15, 0, [4, 2, 2], ["stop"])]
    records += [("PRIMARY", mask, replicate, [4, 2, 2], None) for mask in p["masks"]
                for replicate in range(p["primary_replicates_each_input"])]
    for role, mask, replicate, branching, fixed in records:
        namespace = p["schema"] + f"/{role}/mask-{mask}/rep-{replicate}"
        row = {"role": role, "mask": mask, "replicate": replicate, "namespace": namespace,
               "branching": branching, "fixed_actions": fixed,
               "input_seed": old_seed(p["masks"].index(mask), "input"),
               "target_seeds": [] if role == "PARITY" else [int(identity([namespace,"target",i])[:16],16)%2**63 for i in range(2)],
               "intentional_old_actor_path_innovations": role == "PARITY"}
        result.append({**row, "case_id": identity(row)})
    require(len(result) == 29 and len({r["case_id"] for r in result}) == 29, "Registered candidate cases differ")
    return result


def seed_for(case, purpose, address):
    require(purpose in ("actor", "core", "emission") and 1 <= len(address) <= 3, "Unknown original innovation address")
    if case["role"] == "PARITY":
        require(all(index == 0 for index in address), "Original single-path parity has only child0")
        particle = old_particle(case["mask"])
        return particle["emission_seed"] if purpose == "emission" else particle[purpose+"_seeds"][len(address)-1]
    return int(identity([case["namespace"], purpose, list(address)])[:16],16)%2**63


def possible_addresses(branching):
    return [address for depth in range(1, len(branching)+1)
            for address in itertools.product(*(range(n) for n in branching[:depth]))]


def innovation_admission():
    fresh, reused = [], []
    for row in cases():
        if row["role"] == "PARITY":
            particle = old_particle(row["mask"])
            reused.extend([*particle["actor_seeds"], *particle["core_seeds"], particle["emission_seed"]])
        else:
            fresh.extend(row["target_seeds"])
            fresh.extend(seed_for(row,purpose,address) for purpose in ("actor","core","emission")
                         for address in possible_addresses(row["branching"]))
    inputs = [old_seed(i,"input") for i in range(3)]
    require(len(fresh+reused+inputs) == len(set(fresh+reused+inputs)), "Distinct predeclared seed coordinates collided")
    return {"new_possible_innovation_coordinates":len(fresh),"intentional_old_path_coordinates":len(reused),
            "known_input_coordinates":len(inputs),"full_ordered_coordinate_sha256":identity([fresh,reused,inputs]),
            "model_or_actor_draws_for_registration":0,"actual_stopped_topologies_preinspected":False,
            "hash_address_uniqueness_is_not_an_IID_theorem":True}


def registration():
    from scalar_tree import bias_bounds
    p = protocol()
    return {"schema":p["schema"]+".registration","protocol_sha256":sha(Path(__file__).with_name("PROTOCOL.json")),
            "cases":cases(),"population_sha256":identity(cases()),"innovation_admission":innovation_admission(),
            "uniform_stopped_Jensen_bounds":bias_bounds(p["income"],p["beta"],p["primary_branching"]),
            "actual_model_calls":0,"optimizer_updates":0}
