"""Complete fixed-input tree population; parity and new gradients are distinct."""

import hashlib
import itertools
import json
from pathlib import Path


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def seed(namespace, mask, purpose, address):
    value = json.dumps([namespace, mask, purpose, list(address)], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(value).digest()[:8], "big") % (1 << 63)


def read_protocol():
    return json.loads((Path(__file__).resolve().parent / "PROTOCOL.json").read_bytes())


def addresses(branching):
    return [tuple(address) for depth in range(1, len(branching) + 1)
            for address in itertools.product(*(range(n) for n in branching[:depth]))]


def case(protocol, role, mask, replicate):
    old = protocol["prefix_value_schema"]
    namespace = old if role == "LIVE_PARITY" else protocol["schema"] + f"/gradient-replicate-{replicate}"
    edges = addresses(protocol["branching"])
    leaves = [address for address in edges if len(address) == len(protocol["branching"])]
    value = {"role": role, "mask": mask, "replicate": replicate, "namespace": namespace,
             "input_seed": seed(old, mask, "input", ()),
             "target_seeds": [] if role == "LIVE_PARITY" else [seed(namespace, mask, "target", (i,)) for i in range(2)],
             "core": [{"address": list(a), "seed": seed(namespace, mask, "core", a)} for a in edges],
             "emission": [{"address": list(a), "seed": seed(namespace, mask, "emission", a)} for a in leaves]}
    value["case_id"] = identity(value)
    return value


def cases(protocol):
    result = [case(protocol, "LIVE_PARITY", mask, 0) for mask in protocol["masks"]]
    result += [case(protocol, "GRADIENT", mask, replicate) for mask in protocol["masks"]
               for replicate in range(protocol["replicates_per_fixed_input"])]
    innovations = [value for row in result for value in
                   [*(x["seed"] for x in row["core"]), *(x["seed"] for x in row["emission"]), *row["target_seeds"]]]
    if len(innovations) != len(set(innovations)):
        raise ValueError("Distinct stochastic tree addresses collided")
    if len({row["case_id"] for row in result}) != len(result):
        raise ValueError("Case identity collided")
    return result


def expected_factors(protocol):
    result = {}
    for address in addresses(protocol["branching"]):
        suffix = "/".join(map(str, address))
        result["core/" + suffix] = ("core_H", address)
        if len(address) == len(protocol["branching"]):
            result["media/" + suffix] = ("raw_media", address)
            result["text/" + suffix] = ("text", address)
    return result
