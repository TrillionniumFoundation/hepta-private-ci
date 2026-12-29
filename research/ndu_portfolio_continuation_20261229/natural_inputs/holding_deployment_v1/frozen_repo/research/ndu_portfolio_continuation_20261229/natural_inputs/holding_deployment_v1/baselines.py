"""Fixed feasibility-aware baselines; no utility oracle or model evaluation."""
from contract import (AXES, COMPLETION_LOSS_TICKS, HORIZON, KINDS, MAX_PROGRESS,
                      cleanup_operations, cumulative_cost, legal_actions, owner_remaining, remaining)

PRIORITY_ORDERS = (
    ("text", "image", "speech"),
    ("text", "speech", "image"),
    ("image", "text", "speech"),
    ("image", "speech", "text"),
    ("speech", "text", "image"),
    ("speech", "image", "text"),
)
BASELINE_NAMES = tuple("priority_" + "_".join(order) for order in PRIORITY_ORDERS) + ("greedy_completion_per_remaining_mac", "all_wait")


def finishable_services(slot, progress, mac_budget):
    legal = dict(legal_actions(slot, progress, mac_budget))
    balance = remaining(mac_budget, progress)
    quota = owner_remaining(slot, progress)
    result = []
    for index, kind in enumerate(KINDS):
        steps = MAX_PROGRESS[index] - progress[index]
        if steps == 0 or steps > HORIZON-slot:
            continue
        used = cumulative_cost(kind, progress[index])
        total = cumulative_cost(kind, MAX_PROGRESS[index])
        cost = tuple(a-b for a, b in zip(total, used))
        following = list(progress)
        following[index] = MAX_PROGRESS[index]
        # All remaining decisions still occur at the common horizon. Cleanup
        # skips the just-completed service and closes the controller once.
        operations_needed = HORIZON-slot + steps + cleanup_operations(tuple(following))
        if any(a > b for a, b in zip(cost, balance)) or operations_needed > quota:
            continue
        action = next((a for a in legal if a.startswith(kind + ".")), None)
        if action is None:
            raise ValueError("finishability contradicts actual next-action legality")
        result.append(dict(kind=kind, action=action, remaining_cost=dict(zip(AXES, cost)),
                           loss_ticks=COMPLETION_LOSS_TICKS[index], order=index))
    return result


def choose(name, slot, progress, mac_budget):
    legal = dict(legal_actions(slot, progress, mac_budget))
    if not legal:
        raise ValueError("no decision after the terminal slot")
    if name == "all_wait":
        return "wait"
    candidates = finishable_services(slot, progress, mac_budget)
    if name.startswith("priority_"):
        orders = {"priority_" + "_".join(order):order for order in PRIORITY_ORDERS}
        if name not in orders:
            raise ValueError("undeclared priority order")
        by_kind = {row["kind"]:row for row in candidates}
        return next((by_kind[k]["action"] for k in orders[name] if k in by_kind), "wait")
    if name != "greedy_completion_per_remaining_mac":
        raise ValueError("undeclared baseline")
    best = None
    for row in candidates:  # Frozen text/image/speech order resolves exact ties.
        if best is None:
            best = row
            continue
        denominator = row["remaining_cost"]["dense_macs"]
        old_denominator = best["remaining_cost"]["dense_macs"]
        # Positive completion loss divided by zero remaining MAC is +infinity.
        # Two infinities tie in the frozen order; no float divisions occur.
        if old_denominator == 0:
            continue
        if denominator == 0 or row["loss_ticks"] * old_denominator > best["loss_ticks"] * denominator:
            best = row
    return best["action"] if best is not None else "wait"
