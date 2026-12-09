"""Frozen, target-independent addresses for three real conditional trees."""

import hashlib
import itertools
import json
from pathlib import Path


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def seed(namespace, mask, purpose, address):
    value = json.dumps([namespace, mask, purpose, list(address)], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(value).digest()[:8], "big") % (1 << 63)


def read_protocol():
    return json.loads((Path(__file__).resolve().parent / "PROTOCOL.json").read_bytes())


def population(protocol):
    rows, all_seeds = [], []
    for mask in protocol["masks"]:
        namespace = protocol["schema"]
        row = {"mask": mask, "input_seed": seed(namespace, mask, "input", ()),
               "target_seeds": [seed(namespace, mask, "target", (i,)) for i in range(2)],
               "edges": [], "emissions": []}
        all_seeds.extend([row["input_seed"], *row["target_seeds"]])
        for depth in range(1, len(protocol["branching"]) + 1):
            for address in itertools.product(*(range(n) for n in protocol["branching"][:depth])):
                value = seed(namespace, mask, "core", address)
                row["edges"].append({"address": list(address), "seed": value})
                all_seeds.append(value)
                if depth == len(protocol["branching"]):
                    value = seed(namespace, mask, "emission", address)
                    row["emissions"].append({"address": list(address), "seed": value})
                    all_seeds.append(value)
        row["intentional_original_path_parity_reuse"] = {
            "index": 0,
            "core_seeds": [seed(namespace, mask, "core", (0,) * depth) for depth in (1, 2, 3)],
            "emission_seed": seed(namespace, mask, "emission", (0, 0, 0))}
        rows.append(row)
    if len(all_seeds) != len(set(all_seeds)):
        raise ValueError("Distinct owned innovation coordinates collided")
    return {"cases": rows, "unique_seed_addresses": len(all_seeds),
            "independent_PRNG_law_certified": False,
            "three_parity_replays_are_intentional_and_not_independent_replicates": True}
