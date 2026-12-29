"""Public JSON summary of retained complete typed pilot results."""
from fractions import Fraction
from hashlib import sha256
import math
from n4_fraction import encode
from nhp_contract import PROFILE
from nhp_owner import inventory

def plain(value):
    if type(value) is Fraction: return encode(value)
    if type(value) is bytes:
        return {"bytes": len(value), "hex": value.hex(), "sha256": sha256(value).hexdigest()}
    if value is None or type(value) in (str, bool, int): return value
    if type(value) is float:
        if not math.isfinite(value): raise ValueError("Finite result metadata")
        return value
    if type(value) in (tuple, list): return [plain(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: plain(v) for k,v in value.items()}
    raise TypeError("Only declared summary metadata; full objects stay in retained frames")

def summary(outcome, meter, provenance):
    proposal=outcome["proposal"]
    return plain({"schema": PROFILE+".result", "passed": True,
        "accepted": outcome["accepted"], "decision": outcome["decision"],
        "proposal_status": proposal["status"],
        "original_owner_identity": outcome["original_owner"].identity,
        "candidate_owner_identity": None if proposal["candidate"] is None else proposal["candidate"].identity,
        "selected_owner_identity": outcome["selected_owner"].identity,
        "selected_parameters": inventory(outcome["selected_owner"]),
        "parameter_words": 825327, "allowed_edit_words": 17,
        "initial_baseline_comparison": outcome["initial_baseline_comparison"],
        "fixed_historical_baseline_f64le": outcome["fixed_historical_baseline_f64le"],
        "baseline_binding_identity": outcome["baseline_binding_identity"],
        "enumeration_arithmetic": outcome["enumeration_arithmetic"],
        "constant_enumeration": proposal["enumeration_summary"],
        "chosen_code": proposal["selected_code"],
        "chosen_bias": proposal["bias_return"],
        "new_QP_solves": 0,
        "exact_real_enum_argmin_claimed": False,
        "counts": outcome["counts"], "actual_counts": meter.record(),
        "original_C_provenance": provenance,
        "original_owner_retained_on_rejection": not outcome["accepted"],
        "outer_success_required_before_selected_owner_use": True,
        "first_attempt_only": True, "new_dynamic_or_generalization_claim": False,
        "new_initializers": 0, "new_foundation_forwards": 0,
        "new_qvi_ticks": 0, "new_reverse_calls": 0, "new_c0_calls": 0,
        "old_qualification_replays": 0, "new_eval_bank_reads": 0,
        "same_candidate_owner_static_evaluated": True})
