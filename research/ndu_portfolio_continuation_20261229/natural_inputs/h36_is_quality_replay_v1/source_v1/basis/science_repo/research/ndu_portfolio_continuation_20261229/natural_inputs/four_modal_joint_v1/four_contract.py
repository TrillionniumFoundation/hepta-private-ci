"""Four frozen independent requests: physical costs and a separate NDU draft.

No numerical model or planner is imported. The functional joint-round profile
and the single-action NDU-slot profile have different action sets.
"""
from fractions import Fraction
import hashlib
import json
import struct

KINDS = ("text", "image", "speech", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
MAX_PROGRESS = (32, 2, 2, 8)
FULL_PHYSICAL_COST = (4_726_272, 28, 619, 68_688)
MAXIMUM_OWNER_OPERATIONS = 80
MAXIMUM_RETAINED_BYTES = 64 * 1024 * 1024
FUNCTIONAL_ROUNDS = 32
NDU_HORIZON = 36
SCALE = 10_000_000_000
RESOURCE_PRICE_TICKS = (100, 1_000_000, 100_000, 100)
DISPATCH_TICKS = 1_000_000
CLEANUP_TICKS = 1_000_000
SETUP_TICKS = 10_000_000
NATIVE_WORK_PRICE_TICKS = 1
HOLDING_MARGIN_TICKS = 256
# Declared completion preferences, never measured NLL, MSE or semantic quality.
COMPLETION_LOSS_TICKS = (6_000_000_000, 3_000_000_000, 4_000_000_000, 5_000_000_000)
PROFILE = dict(delta=1.0, rho=0.02, lambda_=0.005, beta=0.1, bound=4.0, reward_bound=0.02)
NEXT_COST = {
    "text.initialize": (1_048_576, 1, 64, 0),
    "text.advance": (16_384, 1, 1, 0),
    "text.readout": (0, 0, 0, 1),
    "image.initialize": (254_464, 1, 28, 0),
    "image.readout": (58_368, 1, 0, 3_136),
    "speech.initialize": (655_360, 1, 64, 0),
    "speech.readout": (270_336, 1, 0, 16_384),
    "video.initialize": (729_088, 1, 256, 0),
    "video.advance": (182_272, 1, 64, 0),
    "video.readout": (229_376, 1, 0, 12_288),
    "wait": (0, 0, 0, 0),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("invalid " + name)
    return value


def progress(values):
    if type(values) not in (list, tuple) or len(values) != 4:
        raise ValueError("four progress coordinates required")
    return tuple(integer(x, 0, m, "progress") for x, m in zip(values, MAX_PROGRESS))


def next_action(kind, value):
    if kind not in KINDS:
        raise ValueError("unknown required capability")
    maximum = MAX_PROGRESS[KINDS.index(kind)]
    integer(value, 0, maximum, "service progress")
    if value == maximum:
        return None
    action = "initialize" if value == 0 else (
        "advance" if kind in ("text", "video") and value % 2 == 0 else "readout")
    return kind + "." + action


def phase(kind, value):
    action = next_action(kind, value)
    if action is None:
        return "TERMINAL"
    return {"initialize": "NEW", "advance": "ADVANCE_READY", "readout": "READOUT_READY"}[action.split(".")[1]]


def cumulative(kind, value):
    next_action(kind, value)
    return tuple(sum(NEXT_COST[next_action(kind, p)][a] for p in range(value)) for a in range(4))


def spent(values):
    rows = [cumulative(k, p) for k, p in zip(KINDS, progress(values))]
    return tuple(sum(row[a] for row in rows) for a in range(4))


def validate_limits(values):
    if type(values) not in (tuple, list) or len(values) != 4:
        raise ValueError("four explicit hard limits required")
    return tuple(integer(x, 0, maximum, "hard limit") for x, maximum in zip(values, FULL_PHYSICAL_COST))


def remaining(values, limits):
    result = tuple(a - b for a, b in zip(validate_limits(limits), spent(values)))
    if min(result) < 0:
        raise ValueError("progress exceeds hard physical budget")
    return result


def functional_progress(round_index):
    integer(round_index, 0, FUNCTIONAL_ROUNDS, "functional round")
    return tuple(min(round_index, maximum) for maximum in MAX_PROGRESS)


def functional_actions(round_index):
    integer(round_index, 0, FUNCTIONAL_ROUNDS - 1, "functional round")
    return tuple(next_action(k, p) for k, p, m in zip(KINDS, functional_progress(round_index), MAX_PROGRESS) if p < m)


def functional_plan():
    return [list(functional_actions(r)) for r in range(FUNCTIONAL_ROUNDS)]


def resource_price(action):
    if action not in NEXT_COST:
        raise ValueError("unknown priced action")
    return sum(x * y for x, y in zip(NEXT_COST[action], RESOURCE_PRICE_TICKS))


def holding_drop(action):
    if action == "wait":
        return 0
    exact = Fraction.from_float(PROFILE["rho"]) * resource_price(action)
    return -(-exact.numerator // exact.denominator) + HOLDING_MARGIN_TICKS


def holding(values):
    return sum(holding_drop(next_action(k, p)) for k, start, stop in zip(KINDS, progress(values), MAX_PROGRESS)
               for p in range(start, stop))


def slot_fee(values, action):
    return DISPATCH_TICKS + holding(values) + resource_price(action)


def cleanup_operations(values):
    unfinished = sum(p < m for p, m in zip(progress(values), MAX_PROGRESS))
    return unfinished + 2 if unfinished else 1


def terminal_loss(values):
    p = progress(values)
    unfinished = sum(x < m for x, m in zip(p, MAX_PROGRESS))
    return sum(loss for x, m, loss in zip(p, MAX_PROGRESS, COMPLETION_LOSS_TICKS) if x < m) + CLEANUP_TICKS * (unfinished + 1)


def ndu_legal_actions(slot, values, limits, tail_mode=False):
    integer(slot, 0, NDU_HORIZON, "NDU slot")
    p = progress(values)
    if type(tail_mode) is not bool or sum(p) > slot or (not tail_mode and sum(p) != slot):
        raise ValueError("only an un-waited prefix or its committed WAIT tail is represented")
    balance = remaining(p, limits)
    quota = MAXIMUM_OWNER_OPERATIONS - 1 - slot - sum(p)
    if quota < NDU_HORIZON - slot + cleanup_operations(p):
        raise ValueError("insufficient owner quota for the remaining tail and cleanup")
    if slot == NDU_HORIZON:
        return ()
    result = []
    if not tail_mode:
        for i, kind in enumerate(KINDS):
            action = next_action(kind, p[i])
            if action is None or any(c > b for c, b in zip(NEXT_COST[action], balance)):
                continue
            successor = list(p)
            successor[i] += 1
            if quota - 2 >= NDU_HORIZON - slot - 1 + cleanup_operations(successor):
                result.append((action, tuple(successor)))
    return tuple(result + [("wait", p)])


def profile_words():
    return [f"{struct.unpack('>Q', struct.pack('>d', PROFILE[k]))[0]:016x}"
            for k in ("delta", "rho", "lambda_", "beta", "bound", "reward_bound")]


def resource_manifest():
    return dict(schema="hepta.four-frozen-forward-resources.v1", axes=list(AXES),
        units=["executed dense multiply-accumulates including unused projections",
               "actual neural root calls", "HCSN batch-times-sequence events including padding",
               "new logical tensor bytes committed once to outbox"], action_costs=NEXT_COST,
        stop_cost=[0, 0, 0, 0], full_physical_cost=FULL_PHYSICAL_COST,
        maximum_progress=MAX_PROGRESS, maximum_owner_operations=MAXIMUM_OWNER_OPERATIONS,
        maximum_retained_serialized_bytes=MAXIMUM_RETAINED_BYTES, maximum_batch_tickets=5,
        owner_reservation_is_not_confirmation_of_execution=True,
        replay_is_not_new_output=True, external_delivery_acknowledged=False,
        state_storage_separate_from_output_bytes=True, wall_and_memory_separately_observed=True,
        dense_macs_exclude=["scan", "nonlinearities", "sampling", "layout", "validation", "I/O", "serialization", "database", "loading"])


def ndu_draft(limits):
    return dict(schema="hepta.four-completion-holding-draft.v1", ready_for_native=False,
        native_input_and_output_contract=None, horizon=NDU_HORIZON,
        hard_limits=dict(zip(AXES, validate_limits(limits))), resource_manifest=resource_manifest(),
        ticks_per_cu=SCALE, resource_price_ticks=RESOURCE_PRICE_TICKS,
        completion_loss_ticks=COMPLETION_LOSS_TICKS, dispatch_ticks=DISPATCH_TICKS,
        cleanup_ticks=CLEANUP_TICKS, setup_base_ticks=SETUP_TICKS,
        native_work_price_ticks=NATIVE_WORK_PRICE_TICKS, holding_margin_ticks=HOLDING_MARGIN_TICKS,
        holding_rule="sum over remaining stages of ceil(exact binary64 rho * stage resource ticks) + 256",
        profile_f64_words=profile_words(), legal_action_order=[*KINDS, "wait"],
        required_capabilities=list(KINDS), required_completions=[], allow_incomplete=True,
        one_model_action_per_slot=True, macro_is_search_only=True, physical_waits_are_still_admitted=True,
        restore_reuses_plan_and_tail_mode=True, full_setup_optimality_claim=False,
        same_context_multimodal=False, semantic_quality_preference_measured=False,
        conditional_on_successful_execution=True, deterministic_quotient_variance=0)
