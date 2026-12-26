"""Load the five-buffer service response, never the searcher's candidate bias."""

import json

import assess_ieo as data
import numpy as np
import torch
from training_ieo import digest, stamp

from owner_patch import KERNEL, sha, wire
from sweep_ieo import HERE, NAMES, code, separate


def receipts(work, lockfile):
    choices = json.loads((HERE / "choices_v1.json").read_text())
    reports = json.loads((HERE / "owned_v1.json").read_text())
    if (
        choices["weights"] != digest(lockfile)
        or choices["code"] != code()
        or set(choices["selection"]) != set(NAMES)
        or len(reports) != 2
        or [r["mode"] for r in reports] != ["invoke", "replay"]
    ):
        raise ValueError("wrong trained scope")
    current, cold = reports
    for r in reports:
        if (
            not r["closed"]
            or r["pending"]
            or r["complete"] != 24
            or r["kernel"] != KERNEL
            or r["manifest"] != choices["manifest"]
            or r["records"] != current["records"]
        ):
            raise ValueError("missing owned evidence")
    if current["cold"] or not cold["cold"]:
        raise ValueError("not a new process")
    folder = work / ("head-" + current["manifest"][:24])
    intent = (folder / "plan.json").read_bytes()
    raw = (folder / "records.json").read_bytes()
    if (
        sha(intent) != choices["manifest"]
        or sha(raw) != current["records"]
        or json.loads(intent)["decisions"] != sha(wire(choices["selection"]))
    ):
        raise ValueError("foreign replies")
    records = {}
    for result, instruction in zip(
        json.loads(raw), json.loads(intent)["calls"], strict=True
    ):
        name, action = result["key"].split("/")
        if (
            result["key"] != instruction["key"]
            or result["status"] != instruction["status"]
            or sha(bytes.fromhex(result["value"])) != instruction["expected"]
            or (name, action) in records
        ):
            raise ArithmeticError("binding")
        records[name, action] = result
    expected = {"stale": 5, "outside": 6, "forward": 0, "inverse": 0}
    if {(n, a): v["status"] for (n, a), v in records.items()} != {
        (n, a): s for n in NAMES for a, s in expected.items()
    }:
        raise ValueError("incomplete transaction")
    return choices["selection"], records


def bytes_of_bias(model):
    return model.text.bias.detach().numpy().astype("<f8").tobytes()


def write_model(model, payload):
    if len(payload) != 32 or payload[24:] != bytes_of_bias(model)[24:]:
        raise ValueError("fourth bias")
    x = np.frombuffer(payload, dtype="<f8").copy()
    if not np.isfinite(x).all():
        raise ArithmeticError("nonfinite")
    with torch.no_grad():
        model.text.bias.copy_(torch.from_numpy(x))
    if bytes_of_bias(model) != payload:
        raise ArithmeticError("actual writes")


def stages(root, choices, records, name):
    model, _ = data.checkpoint(root, name)
    base = stamp(model)
    if base != choices[name]["state"]:
        raise ValueError("baseline drift")
    original = bytes_of_bias(model)
    new = bytes.fromhex(records[name, "forward"]["value"])
    old = bytes.fromhex(records[name, "inverse"]["value"])
    if (
        old != original
        or bytes.fromhex(records[name, "outside"]["value"]) != original
        or bytes.fromhex(records[name, "stale"]["value"])[:24] != original[:24]
    ):
        raise ValueError("preservation")
    changed = [
        i for i in range(4) if new[8 * i : 8 * i + 8] != original[8 * i : 8 * i + 8]
    ]
    d = choices[name]["decision"]
    if changed != ([] if d["no_update"] else [d["axis"]]):
        raise ValueError("scope")
    yield "parent", model
    model = separate(model)
    write_model(model, new)
    yield "candidate", model
    write_model(model, old)
    if stamp(model) != base:
        raise ArithmeticError("full parameter recovery")
    yield "restored", model
    check, _ = data.checkpoint(root, name)
    if stamp(check) != base:
        raise ArithmeticError("parent modified")
