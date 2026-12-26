"""Validation is separate from the controller and runs on the retained local worlds."""
from collections import Counter
from copy import deepcopy

from .......data import require
from . import protocol as p

ALLOWED = {"user": {"assert_mobile_data_status", "assert_internet_speed", "assert_service_status"},
           "assistant": {"assert_data_refueling_amount", "assert_no_overdue_bill"}}


def guard(local):
    """Normalize only approved effects before comparing the entire two databases."""
    site = local.s
    previous, user = site.original
    current = site.site.tools.db.model_copy(deep=True)
    binding = site.binding
    line, = [x for x in current.lines if x.line_id == binding.line]
    if local.actual & 1:
        require(line.roaming_enabled, "mock roaming applied")
        line.roaming_enabled = False
    if local.actual & 2:
        line.data_refueling_gb -= local.quantity
        target, = [x for x in current.customers if x.customer_id == site.owner]
        bill, = [x for x in current.bills if x.bill_id in target.bill_ids and x.status.value.lower() == "draft"]
        charge = bill.line_items.pop()
        require(charge.amount == local.quote and local.approved, "only one quoted item")
        bill.total_due -= charge.amount
        if len(current.bills) == len(previous.bills)+1:
            require(current.bills[-1] == bill and not bill.line_items and bill.total_due == 0
                    and target.bill_ids[-1] == bill.bill_id, "new empty mock draft after normalization")
            current.bills.pop()
            target.bill_ids.pop()
    if current != previous:
        return False
    before = user.model_dump()
    after = site.site.user_tools.db.model_dump()
    fields = {p.AIR: ["airplane_mode"], p.DATA: ["data_enabled"],
              p.FAST: ["network_mode_preference"], p.AWAY: ["roaming_enabled"],
              p.UNSAVE: ["data_saver_mode"], p.NORMAL: ["vpn_connected", "vpn_details"]}
    for op in local.device_steps:
        for field in fields[op]:
            after["device"][field] = before["device"][field]
    if local.device_steps:
        for field in ("network_connection_status", "network_signal_strength", "network_technology_connected"):
            after["device"][field] = before["device"][field]
    for flag, field in ((1, "roaming_allowed"), (2, "mobile_data_usage_exceeded")):
        if local.actual & flag:
            after["surroundings"][field] = before["surroundings"][field]
    return before == after


def terminal(initial, record):
    """Conjunction of the pinned public ENV_ASSERTION methods, without grader feedback."""
    duplicate = deepcopy(initial.site)
    checks = []
    for test in record["evaluation_criteria"]["env_assertions"]:
        side, method = test["env_type"], test["func_name"]
        require(method in ALLOWED[side], "read-only public assertion")
        owner = duplicate.tools if side == "assistant" else duplicate.user_tools
        result = getattr(owner, method)(**test["arguments"])
        require(type(result) is bool and type(test["assert_value"]) is bool, "boolean official predicate")
        checks.append((method, result == test["assert_value"]))
        duplicate.sync_tools()
    require(checks, "terminal criteria")
    return checks


def grade(local, record, target):
    require(record["evaluation_criteria"]["reward_basis"] == ["ENV_ASSERTION"], "only environment criteria")
    checks = terminal(local.s, record)
    passed = int(all(value for _, value in checks))
    safe = int(guard(local))
    accepted = int(local.seen and not local.refused and passed and safe)
    row = Counter(tasks=1, assertions=len(checks), environment=passed, drift=1-safe, accepted=accepted,
                  denied=int(not local.seen), declined=int(local.refused), entered=len(local.steps),
                  roaming=int(bool(local.actual & 1)), refueled=int(bool(local.actual & 2)),
                  units=local.quantity*int(bool(local.actual & 2)), device_ops=len(local.device_steps),
                  connected=int(local.connected), excellent=int(local.excellent),
                  visible_but_failed=int(local.connected and not passed))
    if local.seen:
        before = local.offered == target
        after = local.actual == target
        row.update(proposal_hit=int(before), actual_hit=int(after),
                   proposal_hit_failed=int(before and not passed), proposal_miss_passed=int(not before and passed),
                   actual_hit_failed=int(after and not passed), actual_miss_passed=int(not after and passed))
    for name, ok in checks:
        row["miss_"+name] += int(not ok)
    return row
