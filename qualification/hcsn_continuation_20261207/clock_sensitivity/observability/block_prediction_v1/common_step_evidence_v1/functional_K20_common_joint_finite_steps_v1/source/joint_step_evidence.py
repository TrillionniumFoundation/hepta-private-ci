"""Create-only bounded evidence and operation accounting for fixed joint trials."""
import hashlib
import json
from pathlib import Path
import time

import gn_trial
import joint_step_trial
import k20_inputs as original
import step_journal as journal

CAPS = {"attempted_solves": 40, "attempted_A": 40, "attempted_B": 0,
    "completed_solves": 40, "lstsq_invocations": 40, "attempted_rank_svd": 40, "attempted_qr": 40,
    "objective_evaluations": 88, "objective_label_residual_terms": 180224,
    "objective_prediction_scalar_multiplies": 61095936, "product_scalar_multiplies": 451584,
    "solver_rhs_label_equations": 81920, "design_identity_label_terms": 81920,
    "solver_residual_label_terms": 81920, "gn_trial_attempts": 40, "joint_trial_attempts": 40,
    "decoded_arrays": 130, "decoded_bytes": 7899520, "journal_completed_checkpoints": 56,
    "journal_raw_array_bytes": 128 * 1024 * 1024}


def new_cost():
    keys = set(original.NUMERIC_COST_KEYS + original.SIDE_COST_KEYS + gn_trial.TRIAL_COST_KEYS
        + joint_step_trial.COST_KEYS + ("source_sha_files", "source_sha_bytes", "source_sha_seconds",
            "unit_conversion_seconds", "unit_conversion_positions", "identity_comparison_positions",
            "selected_points", "joint_point_numeric_stops"))
    return {key: 0 for key in sorted(keys)}


def difference(after, before):
    return {key: after[key] - before.get(key, 0) for key in after}


def require_caps(cost):
    for key, maximum in CAPS.items():
        if cost.get(key, 0) > maximum:
            raise RuntimeError("frozen joint-step operation cap: " + key)


def check_sources(expected, cost):
    began = time.perf_counter()
    here = Path(__file__).parent
    try:
        raw = (here / "JOINT_STEP_SOURCE_PINS.json").read_bytes()
        cost["source_sha_files"] += 1
        cost["source_sha_bytes"] += len(raw)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("frozen joint-step source manifest")
        manifest = json.loads(raw)
        for name, pin in manifest["files"].items():
            if Path(name).name != name or (here / name).is_symlink():
                raise ValueError("flat complete owned source packet")
            raw = (here / name).read_bytes()
            cost["source_sha_files"] += 1
            cost["source_sha_bytes"] += len(raw)
            if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("frozen source bytes: " + name)
        return manifest
    finally:
        cost["source_sha_seconds"] += time.perf_counter() - began


def begin(directory, intent, cost, state):
    arrays = {}
    state["active"] = {"directory": str(directory), "intent": intent, "event": None, "arrays": arrays}
    return journal.StepJournal(directory, intent, cost), arrays


def finish(step, event, arrays, cost, before, state, raw_cap):
    state["active"]["event"] = event
    raw_bytes = sum(v.nbytes for v in arrays.values())
    if raw_bytes > raw_cap or cost["journal_raw_array_bytes"] + raw_bytes > CAPS["journal_raw_array_bytes"]:
        raise RuntimeError("bounded raw evidence exceeded; retain actual partial, do not truncate")
    require_caps(cost)
    event["cost_delta_before_checkpoint"] = difference(cost, before)
    receipt = step.seal(event, arrays)
    state["active"] = None
    event["checkpoint"] = receipt
    require_caps(cost)
    return receipt
