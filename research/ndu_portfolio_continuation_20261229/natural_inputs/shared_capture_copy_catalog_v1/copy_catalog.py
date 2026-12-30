"""Fifteen immutable executable plans under the same owner and eight slots."""
from shared_capture_conditional_selector_v1.portfolio_catalog import (
    AXES, COSTS as LEGACY_COSTS, HORIZON, PROFILE, PRICE_SPEC, PaidQuery)
from shared_capture_conditional_selector_v1.return_contract import digest

IMAGE_MODES = ("absent", "learned", "copy")
COPY_COST = (0, 0, 0, 3136)
FULL_LIMITS = (2506240, 10, 476, 52288)
PROFILE_SPEC = {
    "schema": "hepta.shared-capture-copy-catalog-objective.v1",
    "horizon": 8, "profile_F64": list(PROFILE),
    "catalog": "absent/learned/copy x first 0..4 video outputs",
    "ordering": "image mode then video count; first lower-bound tie",
    "known_image_target_frame": 3, "image_delivery_slot": 1,
    "video_output_frames": [4, 5, 6, 7],
    "missing_loss": 1, "image_weight": "1/2", "each_video_weight": "1/8",
    "copy_target_is_observed_past": True,
    "risk_reveal": "joint future video errors only at last generation stage",
    "cleanup_and_close_fee": "actual owner operations priced in last stage",
    "setup_fee": "one common outer h after actual completed native work",
    "unconditional_branch_pruning": False,
    "true_conditional_error_bound": None,
}

def action_cost(mode, kind, action):
    if mode not in IMAGE_MODES:
        raise ValueError("fixed image branch")
    if kind == "image" and mode == "copy":
        if action != "initialize": raise ValueError("copy is one admitted delivery")
        return COPY_COST
    if kind == "image" and mode != "learned":
        raise ValueError("absent image has no generation action")
    return LEGACY_COSTS[(kind, action)]

def physical(mode, actions):
    return tuple(sum(action_cost(mode, *a)[j] for a in actions) for j in range(4))

def all_plans():
    result = []
    for mode in IMAGE_MODES:
        for video in range(5):
            steps, progress, spent, operations = [], (0, 0), (0, 0, 0, 0), 0
            for slot in range(HORIZON):
                actions = []
                if mode == "learned" and slot < 2:
                    actions.append(("image", "initialize" if slot == 0 else "readout"))
                if mode == "copy" and slot == 1:
                    actions.append(("image", "initialize"))
                if slot < 2 * video:
                    actions.append(("video", "initialize" if slot == 0 else
                                    ("readout" if slot % 2 else "advance")))
                used = physical(mode, actions)
                progress = tuple(progress[j] + int(any(k == kind for k, _ in actions))
                                 for j, kind in enumerate(("image", "video")))
                spent = tuple(a + b for a, b in zip(spent, used))
                operations += 1 + len(actions)
                fee = sum(a*b for a, b in zip(used, PRICE_SPEC["resource_ticks_per_unit"]))
                fee += (1 + len(actions)) * PRICE_SPEC["owner_operation_ticks"]
                steps.append(dict(slot=slot, actions=[list(a) for a in actions],
                    progress_after=list(progress), physical_cost=list(used),
                    cumulative_physical=list(spent), cumulative_owner_operations=operations,
                    fee_rate_ticks=fee))
            cleanup = 2 + int(mode == "absent") + int(video < 4)
            steps[-1]["fee_rate_ticks"] += (cleanup + 1) * PRICE_SPEC["owner_operation_ticks"]
            result.append(dict(key=mode+"_video"+str(video), image_mode=mode, video=video,
                steps=steps, physical_cost=list(spent), generation_owner_operations=operations,
                cleanup_owner_operations=cleanup, close_owner_operations=1))
    return result

def catalog(query):
    if type(query) is not PaidQuery:
        raise ValueError("the original nominal paid-query type")
    plans = [p for p in all_plans() if
        all(a <= b for a, b in zip(p["physical_cost"], query.remaining)) and
        query.used_operations_post_admit + p["generation_owner_operations"] +
        p["cleanup_owner_operations"] + p["close_owner_operations"] <= query.maximum_operations]
    if not plans: raise ValueError("no feasible plan under the actual remaining resources")
    return plans

def catalog_identity():
    return digest(dict(profile=PROFILE_SPEC, prices=PRICE_SPEC,
                       hard_limits=list(FULL_LIMITS), owner_limit=32, plans=all_plans()))
