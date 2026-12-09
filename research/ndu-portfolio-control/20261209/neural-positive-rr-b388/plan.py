"""Frozen RR namespaces and every possible innovation coordinate, without draws."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path

from rr.positive_rr import Profile


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def seed(namespace, mask, purpose, address):
    value = json.dumps([namespace, mask, purpose, list(address)], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(value).digest()[:8], "big") % (1 << 63)


def read_protocol():
    return json.loads((Path(__file__).resolve().parent / "PROTOCOL.json").read_bytes())


def profile(protocol):
    p = protocol["preference"]
    return Profile(tuple(map(F, p["income"])), tuple(map(F, p["beta"])), (F(1, 2), F(1)), protocol["cap_L"])


def possible_addresses(p):
    return [tuple(a) for depth in range(1, p.horizon + 1)
            for a in itertools.product(range(p.cap + 1), repeat=depth)]


def case(protocol, role, mask, replicate):
    namespace = protocol["schema"] + f"/{role}/rep-{replicate}"
    count = protocol["independent_roots_per_primary_case"] if role == "PRIMARY" else 1
    roots = [namespace + f"/root-{i}" for i in range(count)]
    if role == "PARITY":
        roots = [protocol["original_prefix_schema"]]
    value = {"role": role, "mask": mask, "replicate": replicate,
             "namespace": namespace, "root_namespaces": roots,
             "input_seed": seed(protocol["original_prefix_schema"], mask, "input", ()),
             "target_seeds": [] if role == "PARITY" else [seed(namespace, mask, "target", (i,)) for i in range(2)],
             "shape_mode": {"PARITY": "forced_one", "MAXIMUM": "forced_maximum", "PRIMARY": "registered_auxiliary_law"}[role]}
    value["case_id"] = identity(value)
    return value


def cases(protocol):
    rows = [case(protocol, "PARITY", mask, 0) for mask in protocol["masks"]]
    rows += [case(protocol, "MAXIMUM", 15, 0)]
    rows += [case(protocol, "PRIMARY", mask, rep) for mask in protocol["masks"]
             for rep in range(protocol["primary_replicates_per_input"])]
    if len({row["case_id"] for row in rows}) != len(rows):
        raise ValueError("Case identity collision")
    return rows


def innovation_admission(protocol, rows):
    """Check maximum-address namespaces; never preinspect any primary shape."""
    p = profile(protocol)
    addresses = possible_addresses(p)
    fresh, reused = [], []
    for row in rows:
        fresh.extend(row["target_seeds"])
        for namespace in row["root_namespaces"]:
            actual = [(0,) * depth for depth in range(1, p.horizon + 1)] if row["role"] == "PARITY" else addresses
            values = [seed(namespace, row["mask"], "core", a) for a in actual]
            values += [seed(namespace, row["mask"], "emission", a) for a in actual if len(a) == p.horizon]
            if row["role"] == "PRIMARY":
                values += [seed(namespace, row["mask"], "shape", (*a, trial))
                           for a in [(), *(a for a in addresses if len(a) < p.horizon)]
                           for trial in range(p.cap)]
            (reused if row["role"] == "PARITY" else fresh).extend(values)
    inputs = [seed(protocol["original_prefix_schema"], mask, "input", ()) for mask in protocol["masks"]]
    all_values = [*fresh, *reused, *inputs]
    if len(all_values) != len(set(all_values)):
        raise ValueError("Distinct owned innovation coordinates collided")
    return {"fresh_possible_innovation_coordinates": len(fresh),
            "intentional_original_parity_coordinates": len(reused), "reused_fixed_input_coordinates": len(inputs),
            "ordered_possible_coordinate_population_sha256": identity(all_values),
            "primary_shapes_inspected": False, "PRNG_independence_mathematically_certified": False}
