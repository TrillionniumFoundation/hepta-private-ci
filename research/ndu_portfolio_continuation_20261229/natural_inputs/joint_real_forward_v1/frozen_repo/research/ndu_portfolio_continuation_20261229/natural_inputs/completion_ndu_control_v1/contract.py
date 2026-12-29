"""Declared completion-service contract; integer metadata only, no model imports."""
import hashlib
import json
import struct

KINDS = ("text", "image", "speech")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
MAX_PROGRESS = (32, 2, 2)
HORIZON = 36
MAXIMUM_OWNER_OPERATIONS = 80
MAC_BUDGETS = (1_000_000, 1_300_000, 1_610_000)
TICKS_PER_CU = 10_000_000_000
COMPLETION_LOSS_TICKS = (6_000_000_000, 3_000_000_000, 4_000_000_000)
RESOURCE_PRICE_TICKS = (100, 1_000_000, 100_000, 100)
DISPATCH_TICKS = 1_000_000
CLEANUP_TICKS = 1_000_000
SETUP_TICKS = 10_000_000
NATIVE_OPERATION_TICKS = 1
NATIVE_MAX_OPERATIONS = 10_000_000
NATIVE_MAX_MILLISECONDS = 30_000
POLICY_GAP_CU = 1e-8
MODEL_GENERATION = "30da62fb1311a4486248bd25f20bbd314efd26690ac1c6172a36a302ed650366"
INPUT_MANIFEST_SHA256 = "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
PROFILE = dict(delta=1.0, rho=0.02, lambda_=0.005, beta=0.1, bound=4.0, reward_bound=0.02)
NEXT_COST = {
    "text.initialize": (1_048_576, 1, 64, 0),
    "text.advance": (16_384, 1, 1, 0),
    "text.readout": (0, 0, 0, 1),
    "image.initialize": (254_464, 1, 28, 0),
    "image.readout": (58_368, 1, 0, 3_136),
    "speech.initialize": (655_360, 1, 64, 0),
    "speech.readout": (270_336, 1, 0, 16_384),
    "wait": (0, 0, 0, 0),
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def integer(value, minimum, maximum, name):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("invalid " + name)
    return value


def validate_progress(progress):
    if not isinstance(progress, tuple) or len(progress) != 3:
        raise ValueError("progress must be a three-element tuple")
    for value, maximum in zip(progress, MAX_PROGRESS):
        integer(value, 0, maximum, "progress")


def next_action(kind, progress):
    if kind not in KINDS:
        raise ValueError("unknown service")
    maximum = MAX_PROGRESS[KINDS.index(kind)]
    integer(progress, 0, maximum, "service progress")
    if progress == maximum:
        return None
    if progress == 0:
        return kind + ".initialize"
    return kind + (".readout" if kind != "text" or progress % 2 else ".advance")


def phase(kind, progress):
    action = next_action(kind, progress)
    if action is None:
        return "TERMINAL"
    return {"initialize": "NEW", "readout": "READOUT_READY", "advance": "ADVANCE_READY"}[action.split(".")[1]]


def cumulative_cost(kind, progress):
    next_action(kind, progress)  # Includes completed-progress validation.
    return tuple(sum(NEXT_COST[next_action(kind, step)][axis] for step in range(progress)) for axis in range(4))


def spent(progress):
    validate_progress(progress)
    rows = [cumulative_cost(kind, value) for kind, value in zip(KINDS, progress)]
    return tuple(sum(row[axis] for row in rows) for axis in range(4))


def limits(mac_budget):
    if type(mac_budget) is not int or mac_budget not in MAC_BUDGETS:
        raise ValueError("undeclared MAC budget")
    return mac_budget, 20, 171, 19_536


def remaining(mac_budget, progress):
    values = tuple(a-b for a, b in zip(limits(mac_budget), spent(progress)))
    if min(values) < 0:
        raise ValueError("unreachable resource balance")
    return values


def cleanup_operations(progress):
    validate_progress(progress)
    return sum(value < maximum for value, maximum in zip(progress, MAX_PROGRESS)) + 1


def owner_remaining(slot, progress):
    integer(slot, 0, HORIZON, "slot")
    validate_progress(progress)
    if sum(progress) > slot:
        raise ValueError("more model actions than elapsed slots")
    return MAXIMUM_OWNER_OPERATIONS - 1 - slot - sum(progress)


def terminal_loss_ticks(progress):
    validate_progress(progress)
    return sum(loss for value, maximum, loss in zip(progress, MAX_PROGRESS, COMPLETION_LOSS_TICKS)
               if value < maximum) + CLEANUP_TICKS * cleanup_operations(progress)


def slot_fee_ticks(action):
    if action not in NEXT_COST:
        raise ValueError("unknown action")
    return DISPATCH_TICKS + sum(a*b for a, b in zip(NEXT_COST[action], RESOURCE_PRICE_TICKS))


def legal_actions(slot, progress, mac_budget):
    balance = remaining(mac_budget, progress)
    operations = owner_remaining(slot, progress)
    if operations < HORIZON-slot + cleanup_operations(progress):
        raise ValueError("insufficient quota even for wait-to-deadline and cleanup")
    if slot == HORIZON:
        return ()
    result = []
    for index, kind in enumerate(KINDS):
        action = next_action(kind, progress[index])
        if action is None or any(c > b for c, b in zip(NEXT_COST[action], balance)):
            continue
        following = list(progress)
        following[index] += 1
        following = tuple(following)
        if operations-2 >= HORIZON-slot-1 + cleanup_operations(following):
            result.append((action, following))
    # All exact ties use this order: text, image, speech, then wait.
    result.append(("wait", progress))
    return tuple(result)


def profile_words():
    return [f"{struct.unpack('>Q', struct.pack('>d', PROFILE[name]))[0]:016x}"
            for name in ("delta", "rho", "lambda_", "beta", "bound", "reward_bound")]


def cost_schema():
    return dict(schema="hepta.completion-service-costs.v1", axes=list(AXES),
        action_costs=NEXT_COST, units=["dense multiply-accumulates", "root neural calls",
        "HCSN input events", "committed returned tensor bytes"],
        owner_operations_are_separate=True, owner_operations_include_controller=True,
        ticks_per_cu=TICKS_PER_CU, resource_price_ticks=RESOURCE_PRICE_TICKS,
        dispatch_ticks=DISPATCH_TICKS, cleanup_ticks=CLEANUP_TICKS,
        setup_ticks=SETUP_TICKS, native_operation_ticks=NATIVE_OPERATION_TICKS,
        native_tick_is_not_a_cpu_instruction=True)


def objective(mac_budget):
    return dict(schema="hepta.completion-service-objective.v1", horizon=HORIZON,
        required_capabilities=list(KINDS), required_completions=[], allow_incomplete=True,
        service="actual forward of the three explicitly registered historical models",
        model_generation=MODEL_GENERATION, maximum_progress=MAX_PROGRESS,
        input_manifest_sha256=INPUT_MANIFEST_SHA256, text_private_generator_seed=2991,
        hard_limits=dict(zip(AXES, limits(mac_budget))),
        maximum_owner_operations=MAXIMUM_OWNER_OPERATIONS,
        completion_loss_ticks=COMPLETION_LOSS_TICKS, cost_schema=cost_schema(),
        profile_f64_words=profile_words(), action_tie_order=[*KINDS, "wait"],
        native_work_cap=NATIVE_MAX_OPERATIONS, native_millisecond_cap=NATIVE_MAX_MILLISECONDS,
        setup_value_is_offline_audit_not_deployment_solver=True,
        stop_is_mandatory_deadline_cleanup_only=True, wait_does_not_complete_service=True,
        generation_action_filter="one next legal progress action per service, or wait",
        same_context_multimodal=False, native_mp1_acceptance=False, semantic_quality_claim=False,
        stochastic_failure_law_identified=False, conditional_on_successful_execution=True)
