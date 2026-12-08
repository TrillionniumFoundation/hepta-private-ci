"""Independent evidence identity and caps for the frozen common-direction grid."""
import hashlib
import json
from pathlib import Path
import time

import joint_step_evidence as inherited

begin, difference = inherited.begin, inherited.difference
CAPS = {**inherited.CAPS, "decoded_arrays": 154, "decoded_bytes": 7905664,
    "npz_read_attempts": 25, "npz_bytes_read": 28690294,
    "metadata_read_attempts": 88, "metadata_bytes_read": 11186058,
    "selected_array_attempts": 154, "input_finite_check_positions": 988208,
    "common_admission_scalar_positions": 96, "common_direction_postcheck_bytes_hashed": 6144}


def new_cost():
    cost = inherited.new_cost()
    cost.update({key: 0 for key in ("common_admission_scalar_positions", "common_direction_postcheck_bytes_hashed",
        "common_direction_postcheck_wall_seconds", "common_direction_postcheck_CPU_seconds")})
    return cost


def require_caps(cost):
    for key, maximum in CAPS.items():
        if cost.get(key, 0) > maximum:
            raise RuntimeError("frozen common finite-step cap: " + key)


def check_sources(expected, cost):
    began = time.perf_counter()
    here = Path(__file__).parent
    try:
        raw = (here / "COMMON_STEP_SOURCE_PINS.json").read_bytes()
        cost["source_sha_files"] += 1
        cost["source_sha_bytes"] += len(raw)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("exact common finite-step source manifest")
        manifest = json.loads(raw)
        for name, pin in manifest["files"].items():
            if Path(name).name != name or (here / name).is_symlink():
                raise ValueError("flat complete source closure")
            raw = (here / name).read_bytes()
            cost["source_sha_files"] += 1
            cost["source_sha_bytes"] += len(raw)
            if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("exact common-step source bytes: " + name)
        return manifest
    finally:
        cost["source_sha_seconds"] += time.perf_counter() - began


def finish(step, event, arrays, cost, before, state, raw_cap):
    state["active"]["event"] = event
    raw_bytes = sum(value.nbytes for value in arrays.values())
    if raw_bytes > raw_cap or cost["journal_raw_array_bytes"] + raw_bytes > CAPS["journal_raw_array_bytes"]:
        raise RuntimeError("bounded raw evidence exceeded; keep actual partial")
    require_caps(cost)
    event["cost_delta_before_checkpoint"] = difference(cost, before)
    receipt = step.seal(event, arrays)
    state["active"] = None
    event["checkpoint"] = receipt
    require_caps(cost)
    return receipt
