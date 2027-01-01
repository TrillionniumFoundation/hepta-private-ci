"""Generate a new arithmetic graph from the fixed original integer service law."""
from itertools import product

from finite_census_interval_v2 import interval_fixed as f
from four_modal_joint_v1 import four_contract as old
from h36_p256_full_graph_v1.contract import Node, Edge
from .common import S, T, canonical, sha, ceildiv, need

WORDS = {"delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4010000000000000", "rate": "3fa0000000000000"}


def fee_clock_record():
    return dict(profile_words=WORDS, tariff=old.NEXT_COST,
        axes=old.AXES, prices=old.RESOURCE_PRICE_TICKS,
        dispatch_ticks=old.DISPATCH_TICKS, cleanup_ticks=old.CLEANUP_TICKS,
        holding_margin=old.HOLDING_MARGIN_TICKS,
        completion_ticks=old.COMPLETION_LOSS_TICKS, maximum_progress=old.MAX_PROGRESS,
        max_operations=old.MAXIMUM_OWNER_OPERATIONS, full_physical_cost=old.FULL_PHYSICAL_COST,
        horizon=36, ticks_per_unit=T,
        purpose="fixed original successful graph; external bank costs unproved")


def check_profile():
    need(f.BITS == 256 and f.SCALE == S and f.PROFILE_WORDS == WORDS
         and f.DELTA.lo == f.DELTA.hi == S and f.M.lo == f.M.hi == 4*S
         and f.RHO.lo == f.RHO.hi == 4*f.LAMBDA.lo
         and f.LAMBDA.lo == f.LAMBDA.hi > S//256
         and f.RATE.lo == f.RATE.hi == S//32, "PINNED_INTEGER_PROFILE")
    need(old.KINDS == ("text", "image", "speech", "video")
         and old.MAX_PROGRESS == (32, 2, 2, 8) and old.NDU_HORIZON == 36
         and old.SCALE == T, "PINNED_H36_AXES")
    need(old.DISPATCH_TICKS == old.CLEANUP_TICKS == 1_000_000
         and old.HOLDING_MARGIN_TICKS == 256
         and old.COMPLETION_LOSS_TICKS ==
             (6_000_000_000, 3_000_000_000, 4_000_000_000, 5_000_000_000),
         "PINNED_TERMINAL_AND_SLOT_CONSTANTS")


def build_topology(m):
    m.step("profile", 65536, check_profile)
    def axis():
        states = [p for p in product(range(33), range(3), range(3), range(9))
                  if sum(p) <= 36]
        states.sort(key=lambda p: (sum(p), p))
        need(len(states) == 2478, "COMPLETE_PROGRESS_COUNT")
        ids = {p: i for i, p in enumerate(states)}
        prices = {a: old.resource_price(a) for a in old.NEXT_COST}
        suffixes = []
        for kind, maximum in zip(old.KINDS, old.MAX_PROGRESS):
            rows = [0] * (maximum + 1)
            for i in range(maximum-1, -1, -1):
                a = old.next_action(kind, i)
                rows[i] = rows[i+1] + ceildiv(prices[a]*f.RHO.lo, S) + old.HOLDING_MARGIN_TICKS
            suffixes.append(tuple(rows))
        return tuple(states), ids, prices, tuple(suffixes)
    states, ids, prices, suffixes = m.step("topology_axis", 65536, axis)
    nodes, recorded = [], []
    m.p["topology_prefix"] = nodes
    for index, p in enumerate(states):
        m.group("topology_fee_conversion")
        def one():
            holding = sum(row[x] for row, x in zip(suffixes, p))
            def fee(action):
                ticks = old.DISPATCH_TICKS + holding + prices[action]
                need(0 <= ticks*S <= T*f.RATE.lo, "WHOLE_FIXED_FEE_DOMAIN")
                value = m.call("rational", ticks, T)
                need(0 <= value.lo <= value.hi <= f.RATE.lo,
                     "WHOLE_P256_FEE_DOMAIN")
                return ticks, value
            wt, wv = fee("wait")
            edges = []
            for action, after in old.ndu_legal_actions(sum(p), p, old.FULL_PHYSICAL_COST):
                if action != "wait":
                    ticks, value = fee(action)
                    child = ids[after]
                    need(child > index and sum(after) == sum(p)+1, "FORWARD_REAL_SLOT")
                    edges.append(Edge(action, child, ticks, value))
            node = Node(index, sum(p), p, -old.terminal_loss(p), wt, tuple(edges),
                        None, wv)
            nodes.append(node)
            recorded.append([index, node.layer, p, node.terminal_ticks, wt,
                             [[e.action, e.child, e.fee_ticks] for e in edges]])
            return node
        m.step("topology_node", 2048, one)
    def finish():
        need(sum(len(n.edges) for n in nodes) == 7844
             and sum(n.layer < 36 for n in nodes) == 2415, "FULL_H36_COUNTS")
        return tuple(nodes), ids, tuple(recorded)
    return m.step("topology_finish", 128, finish)
