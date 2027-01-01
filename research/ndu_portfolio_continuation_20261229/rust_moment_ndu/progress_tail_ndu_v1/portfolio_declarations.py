"""Declared four-request progress graph; only integer structure is evaluated.

This module does not import numerical models, invoke a native solver, or claim
that the three-input objective and its historical budgets already supported video.
"""
from fractions import Fraction
import hashlib
from itertools import product
import json

SCALE = 10_000_000_000
PROFILE = [1.0, 0.02, 0.005, 0.1, 4.0, 0.02]
KINDS = ("text", "image", "speech", "video")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
MAX_PROGRESS = (32, 2, 2, 8)
HORIZON = 36
OWNER_QUOTA = 80
HARD_LIMITS = (4_726_272, 28, 619, 68_688)
PRICE_TICKS = (100, 1_000_000, 100_000, 100)
DISPATCH_TICKS = 1_000_000
CLEANUP_TICKS = 1_000_000
SETUP_BASE_TICKS = 10_000_000
NATIVE_WORK_PRICE_TICKS = 1
HOLDING_MARGIN = 256
LOSS_TICKS = (6_000_000_000, 3_000_000_000, 4_000_000_000, 5_000_000_000)
STAGE_COSTS = {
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
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def stage(kind, value):
    maximum = MAX_PROGRESS[KINDS.index(kind)]
    if type(value) is not int or not 0 <= value < maximum:
        raise ValueError("bounded nonterminal service progress required")
    action = "initialize" if value == 0 else (
        "advance" if kind in ("text", "video") and value % 2 == 0 else "readout")
    return kind + "." + action


def stage_price(label):
    return sum(x * y for x, y in zip(STAGE_COSTS[label], PRICE_TICKS))


def holding_drop(label):
    exact = Fraction.from_float(PROFILE[1]) * stage_price(label)
    return -(-exact.numerator // exact.denominator) + HOLDING_MARGIN


def spent(progress):
    costs = [STAGE_COSTS[stage(k, j)] for k, n in zip(KINDS, progress) for j in range(n)]
    return tuple(sum(row[a] for row in costs) for a in range(4))


def holding(progress):
    return sum(holding_drop(stage(k, j)) for k, n, m in zip(KINDS, progress, MAX_PROGRESS)
               for j in range(n, m))


def cleanup(progress):
    unfinished = sum(n < m for n, m in zip(progress, MAX_PROGRESS))
    # Stop each unfinished model in one coordinator batch, then close separately.
    return unfinished + int(unfinished > 0) + 1


def terminal_loss(progress):
    unfinished = sum(n < m for n, m in zip(progress, MAX_PROGRESS))
    return sum(loss for n, m, loss in zip(progress, MAX_PROGRESS, LOSS_TICKS) if n < m) + CLEANUP_TICKS * (unfinished + 1)


def objective():
    return dict(schema="hepta.four-independent-progress-tail-objective.v1",
        horizon=HORIZON, maximum_progress=list(MAX_PROGRESS), owner_quota=OWNER_QUOTA,
        required_capabilities=list(KINDS), required_completions=[], allow_incomplete=True,
        axes=list(AXES), hard_limits=dict(zip(AXES, HARD_LIMITS)), stage_costs=STAGE_COSTS,
        physical_units=["dense multiply-accumulates including unused projections", "actual neural root calls",
                        "HCSN input events including padding", "new logical tensor bytes committed once to outbox"],
        ticks_per_cu=SCALE, resource_price_ticks=PRICE_TICKS, dispatch_ticks=DISPATCH_TICKS,
        cleanup_ticks=CLEANUP_TICKS, completion_loss_ticks=LOSS_TICKS,
        preference_is_declared_completion_cu=True, preference_is_measured_semantic_quality=False,
        setup_base_ticks=SETUP_BASE_TICKS, native_work_price_ticks=NATIVE_WORK_PRICE_TICKS,
        setup_work_priced_after_generation_plan=True, setup_audit_not_fed_back_into_policy=True,
        holding_rule="sum remaining stages ceil(exact binary64 rho * stage resource ticks) + 256",
        holding_margin_ticks=HOLDING_MARGIN, profile=list(PROFILE),
        action_order=[*KINDS, "TAIL"], same_context_multimodal=False,
        conditional_on_successful_execution=True, deterministic_conditional_variance=0,
        prefix_depth_equals_total_progress=True, wait_has_zero_four_axis_physical_cost=True,
        wait_has_one_owner_operation=True, service_has_two_owner_operations=True,
        setup_has_one_owner_operation=True, cleanup_model_stops_share_one_coordinator=True,
        cleanup_coordinator_has_zero_utility_fee=True, close_has_one_owner_operation=True,
        cleanup_fee_counts_unfinished_models_and_close=True, successful_operation_upper_bound=79,
        tail_macro_is_search_only=True, tail_mode_and_remaining_horizon_must_be_persisted=True,
        actual_wait_slots_still_admitted_and_charged=True, arbitrary_waited_state_replanning_claim=False,
        physical_cost_deducted_once=True, reservation_is_not_confirmed_physical_consumption=True,
        state_storage_and_host_wall_memory_separate=True, external_delivery_acknowledged=False,
        model_generations={
            "text_image_speech": "30da62fb1311a4486248bd25f20bbd314efd26690ac1c6172a36a302ed650366",
            "video": "cb70ff78a3638f53704692c3cda0a39de12eff7b0109273557e9321df366f77f"},
        input_manifests={
            "text_image_speech": "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998",
            "video": "622c9c8787fee289f9e1d86228947e474b2379ccd627c62b17da8030b6f96407"},
        selected_video_seed=2993, selected_video_step=400,
        selected_video_checkpoint="8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6",
        original_text_sampling_seed=2991, original_three_checkpoints_selected_step=100,
        all_four_completion_needs_44_stages=True, all_four_completion_feasible_at_horizon=False)


def full_capacity_graph():
    progresses = sorted((p for p in product(*(range(m + 1) for m in MAX_PROGRESS))
                         if sum(p) <= HORIZON), key=lambda p: (sum(p), p))
    ids = {p: index for index, p in enumerate(progresses)}
    nodes = []
    for p in progresses:
        layer = sum(p)
        available = tuple(limit - used for limit, used in zip(HARD_LIMITS, spent(p)))
        operations_left = OWNER_QUOTA - 1 - 2 * layer
        if min(available) < 0 or operations_left < HORIZON - layer + cleanup(p):
            raise ValueError("full-capacity declaration violates physical or owner budget")
        wait_fee = DISPATCH_TICKS + holding(p)
        actions = []
        if layer < HORIZON:
            for index, kind in enumerate(KINDS):
                if p[index] == MAX_PROGRESS[index]:
                    continue
                label = stage(kind, p[index])
                following = list(p)
                following[index] += 1
                following = tuple(following)
                if (any(c > b for c, b in zip(STAGE_COSTS[label], available))
                        or operations_left - 2 < HORIZON - layer - 1 + cleanup(following)):
                    continue
                actions.append(dict(next=ids[following], fee=wait_fee + stage_price(label), label=label))
        nodes.append(dict(id=ids[p], layer=layer, terminal=-terminal_loss(p), wait_fee=wait_fee,
                          actions=actions, progress=list(p), padding=False))
    return dict(name="four_modal_full_capacity", profile=list(PROFILE), layers=HORIZON + 1,
        initial=0, nodes=nodes, objective=objective(), kind="capacity", full_enumeration=False,
        prior_budget=None, mandatory_precision=True)
