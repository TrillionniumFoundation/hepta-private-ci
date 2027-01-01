"""Check the recovered envelope path against the second fixed-weight problem."""
from four_modal_joint_v1 import four_contract as old
from h36_weight_terminal_v1.common import need
from h36_weight_terminal_v1.contract import require_point
from .contract import require_envelope


def bind_path(envelope, point, point_trace, session, m):
    require_envelope(envelope, session, m.work)
    family = session.family
    require_point(point, family)
    need(point.weights == envelope.selected_weights, "RECOVERED_COMMON_WEIGHT")
    nodes = point_trace["compiled_nodes"]
    need(type(nodes) is list and len(nodes) == len(envelope.nodes) == 2478,
         "BOTH_COMPLETE_COMPILED_GRAPHS")
    rows = []
    m.p["same_weight_path_binding"] = rows
    progress, tail_mode = family.binding.progress, family.binding.tail_mode
    for offset, row in enumerate(envelope.current_path):
        def one():
            nonlocal progress, tail_mode
            slot, before, label, after, fee, cost = row
            need(slot == family.binding.slot+offset and before == progress,
                 "EXACT_RECOVERED_SLOT_AND_PROGRESS")
            node = nodes[family.ids[before]]
            original = envelope.nodes[node.index]
            need((node.progress, node.layer, node.edges, node.wait_ticks, node.wait_fee) ==
                 (original.progress, original.layer, original.edges,
                  original.wait_ticks, original.wait_fee), "SAME_RAW_FEE_AND_TOPOLOGY")
            legal = old.ndu_legal_actions(slot, before, old.FULL_PHYSICAL_COST, tail_mode)
            need([p for action, p in legal if action == label] == [after]
                 and tuple(cost) == old.NEXT_COST[label]
                 and fee == old.slot_fee(before, label), "SAME_ACTUAL_PATH_COST")
            if label == "wait":
                need(fee == node.wait_ticks, "SAME_CURRENT_WAIT_FEE")
            else:
                edges = [edge for edge in node.edges if edge.action == label]
                need(len(edges) == 1 and edges[0].child == family.ids[after]
                     and edges[0].fee_ticks == fee, "SAME_SERVICE_EDGE")
            rows.append((slot, before, label, after, fee, tuple(cost)))
            progress, tail_mode = after, label == "wait"
            return rows[-1]
        m.step("path_slot", 256, one)
    need(len(rows) == 36-family.binding.slot and progress == envelope.final_progress,
         "COMPLETE_SAME_WEIGHT_PATH")
    mask = int(progress[1] == 2)+2*int(progress[2] == 2)
    fixed, original = nodes[family.ids[progress]], envelope.nodes[family.ids[progress]]
    need(mask == envelope.terminal_mask
         and tuple(point_trace["terminal_masks"][mask]) == envelope.selection.masks[mask]
         and fixed.terminal_ticks == original.terminal_ticks == envelope.final_terminal_ticks
         and fixed.terminal == original.terminal, "EXACT_COMPLETE_RAW_AND_TICK_TERMINAL")
    need(point.cn_upper_units == envelope.cn_upper_units, "SAME_REMAINING_POWER")
    need(envelope.tick_value.lo <= point.tick_value.hi,
         "FIXED_OPTIMUM_CONTAINS_RECOVERED_ENVELOPE_POLICY")
    return dict(mask=mask, weights=[[w.numerator, w.denominator] for w in point.weights],
        slots=len(rows), path=rows, terminal_ticks=fixed.terminal_ticks,
        terminal_interval=[fixed.terminal.lo, fixed.terminal.hi],
        original_terminal_row=envelope.selection.masks[mask],
        raw_terminal_equal=True, complete_fees_equal=True,
        off_path_envelope_values_not_relabelled=True)
