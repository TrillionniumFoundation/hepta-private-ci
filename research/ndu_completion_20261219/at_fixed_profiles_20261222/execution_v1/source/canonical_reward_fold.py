"""Fold one authenticated canonical 320-slot law using the original reward formula."""
from canonical_reward_math import (PROFILE, D, FEE_NUMERATOR, FEE_DENOMINATOR, COMMON_MAC, ROUTE_MAC,
    NETWORK_CAPS, EXP_COUNTS, Account, need, new_work, target_record,
    pixel_numerator, ratio_record, interval_record, ceil_div)

ORDER = ("initial_baseline", "mean600", "full_root600")
Q52 = 1 << 52


def leaf_spec(k):
    if k < 10:
        return "STOP", k, k, None, (k, 0)
    if k < 210:
        base, route, last = (10, "T", 0) if k < 110 else (110, "TI", 2)
        i, j = divmod(k - base, 10)
        return route, j, i, j, (i, 1, j, last)
    if k < 220:
        i = k - 210
        return "I", i, i, None, (i, 2, 0)
    i, j = divmod(k - 220, 10)
    return "IT", j, i, j, (i, 2, 1, j)


def node_spec(prefix):
    need(type(prefix) is tuple and len(prefix) <= 3
         and all(type(v) is int for v in prefix), "reward_node_prefix")
    if not prefix:
        return "p0", 10, tuple(range(10))
    i = prefix[0]
    need(0 <= i < 10, "reward_initial_token")
    if len(prefix) == 1:
        return "a0/" + str(i), 3, (0, 1, 2)
    if len(prefix) == 2 and prefix[1] == 1:
        return "pt/" + str(i), 10, tuple(range(10))
    if len(prefix) == 2 and prefix[1] == 2:
        return "ai/" + str(i), 3, (0, 1)
    if len(prefix) == 3 and prefix[1] == 1 and 0 <= prefix[2] < 10:
        return "at/" + str(i) + "/" + str(prefix[2]), 3, (0, 2)
    if len(prefix) == 3 and prefix[1:] == (2, 1):
        return "pit/" + str(i), 10, tuple(range(10))
    raise ValueError("reward_terminal_node")


def admitted(group):
    need(type(group) is dict and group.get("schema") == "hepta.canonical-single-path-law.group.v1"
         and group.get("status") == "law_complete" and group.get("error") is None
         and group.get("policy") in ORDER, "complete_canonical_group")
    law, old_work = group["law"], group["work"]
    need(type(law) is dict and law["schema"] == "hepta.canonical-single-path-law.v1"
         and law["policy"] == group["policy"] and law["denominator_hex"] == hex(D),
         "canonical_q52_law_schema")
    need(type(old_work) is dict and old_work["schema"] == "hepta.canonical-single-path-law.work.v1"
         and old_work["policy"] == group["policy"]
         and old_work["completed"] is True and old_work["first_error"] is None
         and old_work["network_attempted"] == old_work["network_returned"]
         and old_work["aux_attempted"] == old_work["aux_returned"], "canonical_work_complete")
    leaves, source_nodes, calls = law["leaves"], law["nodes"], old_work["calls"]
    need(type(leaves) is list and len(leaves) == 320
         and type(source_nodes) is list and 1 <= len(source_nodes) <= 141
