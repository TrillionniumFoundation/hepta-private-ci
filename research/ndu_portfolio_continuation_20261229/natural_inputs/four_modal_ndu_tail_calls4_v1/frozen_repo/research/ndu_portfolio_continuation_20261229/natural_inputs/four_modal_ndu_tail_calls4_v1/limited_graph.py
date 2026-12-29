"""Only structure/declared fees: no native, model, RNG or observed output lookup."""
from itertools import product
from four_modal_joint_v1 import four_contract as original
from .limited_contract import HARD_LIMITS, PROFILE


def build_structure():
    candidates = product(*(range(m + 1) for m in original.MAX_PROGRESS))
    progress = sorted((p for p in candidates
                       if sum(p) <= original.NDU_HORIZON
                       and all(s <= b for s, b in zip(original.spent(p), HARD_LIMITS))),
                      key=lambda p: (sum(p), p))
    ids = {p: i for i, p in enumerate(progress)}
    nodes = []
    for p in progress:
        layer = sum(p)
        legal = original.ndu_legal_actions(layer, p, HARD_LIMITS)
        actions = [dict(label=label, fee=original.slot_fee(p, label), next=ids[after])
                   for label, after in legal if label != "wait"]
        nodes.append(dict(id=ids[p], layer=layer, progress=list(p), padding=False,
            terminal=-original.terminal_loss(p), wait_fee=original.slot_fee(p, "wait"),
            actions=actions))
    # The unchanged qualified parser requires every declared layer to occur.
    # These disconnected numerical records are explicitly NOT physical states.
    semantic_count = len(nodes)
    semantic_layers = {n["layer"] for n in nodes}
    for layer in range(original.NDU_HORIZON + 1):
        if layer not in semantic_layers:
            nodes.append(dict(id=len(nodes), layer=layer, progress=None, padding=True,
                terminal=0, wait_fee=0, actions=[]))
    widths = [sum(n["layer"] == k for n in nodes) for k in range(original.NDU_HORIZON + 1)]
    services = sum(len(n["actions"]) for n in nodes)
    tails = sum(n["layer"] < original.NDU_HORIZON for n in nodes)
    assert progress[0] == (0, 0, 0, 0) and semantic_count == 93
    assert widths == [1, 4, 10, 18, 27, 18, 10, 4, 1] + [1] * 28
    assert (len(nodes), services, tails, services + tails) == (121, 200, 120, 320)
    assert all(a["next"] < semantic_count for n in nodes[:semantic_count] for a in n["actions"])
    assert all(not n["actions"] for n in nodes[semantic_count:])
    maximum_operations = max(1 + original.NDU_HORIZON + sum(p)
                             + original.cleanup_operations(p) for p in progress)
    assert maximum_operations == 51 <= original.MAXIMUM_OWNER_OPERATIONS
    return dict(schema="hepta.calls4-progress-structure.v1", profile_name=PROFILE,
        hard_limits=list(HARD_LIMITS), layers=37, initial=0, nodes=nodes,
        counts=dict(states=len(nodes), services=services, tails=tails, edges=services + tails,
                    layer_widths=widths, physical_progress_states=semantic_count,
                    unreachable_format_padding=28),
        state_map=[dict(id=ids[p], progress=list(p),
                        remaining=list(original.remaining(p, HARD_LIMITS)),
                        owner_operations_used_before_tail=1 + 2 * sum(p)) for p in progress],
        maximum_successful_owner_operations=maximum_operations,
        padding_is_unreachable_from_initial=True,
        padding_is_charged_in_actual_native_work=True,
        root_policy_not_preselected=True)
