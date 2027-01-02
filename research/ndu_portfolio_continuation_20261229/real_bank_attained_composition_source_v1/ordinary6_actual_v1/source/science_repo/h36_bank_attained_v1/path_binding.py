"""Bind the attained policy at one weight; no second graph or inverse call."""
from four_modal_joint_v1 import four_contract as old
from h36_weight_terminal_v1.common import S, T, need, bounded_int, ceildiv
from h36_weight_terminal_v1.binding import admit_weights
from .types import Q
from .guards import require_envelope


def bind_attained_path(envelope, session, envelope_trace, m):
    family, rows = session.family, []
    pending = dict(rows=rows, terminal=None, renderer_numerator0=None, returned=False)
    m.p["attained_path_binding"] = pending

    def admit():
        require_envelope(envelope, session, m.work)
        need(envelope_trace.get("provisional") is envelope
             and envelope_trace.get("returned") is True,
             "COMPLETED_LOCAL_ENVELOPE_REQUIRED")
        choice = envelope.selection.choices[envelope.terminal_mask]
        need(choice.weights == envelope.selected_weights and 0 <= choice.k <= Q,
             "SAME_SELECTED_MASK_AND_WEIGHT")
        integers, denominator = admit_weights(family.binding, choice.weights, m)
        need((integers, denominator) == (choice.integers, choice.denominator),
             "SAME_REDUCED_WEIGHT_FORMAT")
        w0, w1 = choice.weights
        need(Q % w0.denominator == 0 and w0+w1 == 1
             and w0.numerator*(Q//w0.denominator) == choice.k,
             "EXACT_RENDERER_Q127_NUMERATOR")
        pending["renderer_numerator0"] = choice.k
        index = family.ids[family.binding.progress]
        if family.binding.tail_mode:
            origin = envelope_trace["current_tail_action"]
            need(origin is not None and origin.label == "TAIL"
                 and origin.wait_slots == 36-family.binding.slot
                 and origin.value == envelope.tick_value, "CURRENT_REAL_TAIL_ORIGIN")
        else:
            need(envelope.values[index].value == envelope.tick_value,
                 "CURRENT_COMPLETE_ENVELOPE_ORIGIN")
        return choice
    choice = m.step("point_binding", 4096, admit)
    progress, tail_mode = family.binding.progress, family.binding.tail_mode
    need(type(envelope.current_path) is tuple
         and len(envelope.current_path) == 36-family.binding.slot,
         "ALL_ATTAINED_REAL_SLOTS")
    for offset, source in enumerate(envelope.current_path):
        def one():
            nonlocal progress, tail_mode
            slot, before, label, after, fee_ticks, cost = source
            need(slot == family.binding.slot+offset and before == progress,
                 "ATTAINED_PATH_PREFIX")
            node = envelope.nodes[family.ids[before]]
            value = envelope.values[node.index]
            selected = None if tail_mode else value.actions[value.selected]
            expected = "wait" if tail_mode or selected.label == "TAIL" else selected.label
            need(label == expected, "LOWER_ATTAINING_ACTION")
            legal = old.ndu_legal_actions(slot, before, old.FULL_PHYSICAL_COST, tail_mode)
            need([p for action, p in legal if action == label] == [after]
                 and tuple(cost) == old.NEXT_COST[label]
                 and fee_ticks == old.slot_fee(before, label),
                 "SAME_COMPLETE_LEGAL_ACTION_AND_FEE")
            if label == "wait":
                fee, child_version = node.wait_fee, None
                need(fee_ticks == node.wait_ticks, "EXACT_WAIT_FEE")
            else:
                edges = [e for e in node.edges if e.action == label]
                need(len(edges) == 1 and edges[0].child == family.ids[after]
                     and edges[0].fee_ticks == fee_ticks
                     and selected.child == edges[0].child
                     and selected.child_version == envelope.values[selected.child].policy_version,
                     "SAME_SELECTED_CHILD_POLICY")
                fee, child_version = edges[0].fee, selected.child_version
            row = dict(slot=slot, before=before, action=label, after=after,
                fee_ticks=fee_ticks, fee_pair=[fee.lo, fee.hi], resource_cost=tuple(cost),
                envelope_policy_version=value.policy_version, child_version=child_version)
            rows.append(row)
            progress, tail_mode = after, label == "wait"
            return row
        m.step("path_slot", 512, one)

    def terminal():
        need(progress == envelope.final_progress, "COMPLETE_ATTAINED_PROGRESS")
        mask = int(progress[1] == 2)+2*int(progress[2] == 2)
        need(mask == envelope.terminal_mask == choice.mask,
             "SAME_ATTAINED_TERMINAL_MASK")
        base = family.nodes[family.ids[progress]]
        final = envelope.nodes[base.index]
        selected = choice.all_masks[mask]
        need(selected == envelope.selection.masks[mask], "SAME_SELECTED_RAW_MASK")
        extra, den, extra_ticks, remainder, error_den = selected
        for x in selected:
            bounded_int(x, 1024, "TERMINAL_BINDING_INTEGER")
        need(den > 0 and extra_ticks == ceildiv(extra, den)
             and remainder == extra_ticks*den-extra and 0 <= remainder < den
             and error_den == den*T, "ONE_COMPLETE_TERMINAL_FLOOR")
        raw_n = bounded_int(base.terminal_ticks*den-extra, 1024, "RAW_TERMINAL_BITS")
        tick = base.terminal_ticks-extra_ticks
        need(-4*den*T <= raw_n <= 0 and -4*T <= tick <= 0
             and tick == final.terminal_ticks == envelope.final_terminal_ticks,
             "SAME_RAW_AND_TICK_TERMINAL")
        m.group("attained_terminal")
        expected = m.call("rational", tick, T)
        need(expected == final.terminal and -4*S <= expected.lo <= expected.hi <= 0,
             "SAME_P256_TERMINAL")
        row = dict(mask=mask, raw_numerator=raw_n, raw_denominator=den*T,
            terminal_ticks=tick, interval=[expected.lo, expected.hi],
            floor_remainder=remainder, floor_error_denominator=error_den,
            mask_row=selected)
        pending["terminal"] = row
        return row
    terminal_row = m.step("point_binding", 4096, terminal)
    value = dict(schema="hepta.h36-attained-path-binding.v1",
        session_digest=session.digest, envelope_digest=envelope.scope_digest,
        selector_digest=envelope.selection.digest, family_digest=family.digest,
        binding_digest=family.binding.digest, complete_path=rows, terminal=terminal_row,
        weights=[[w.numerator, w.denominator] for w in choice.weights],
        renderer_numerator0=choice.k, renderer_denominator=Q,
        lower_units=envelope.tick_value.lo, lower_origin="complete envelope attained policy",
        denominator_bits=256, path_inverse_calls=0, path_table_queries=0,
        second_full_graph_calls=0, complete_first_graph_nodes=2478,
        off_path_fixed_weight_values_claimed=False,
        actual_owner_admission=None, full_objective_value=None,
        execution_permission="DENY_ALL")
    raw, key = family.journal.record("bank_attained.path.json", value, 65536, m)
    pending.update(raw=raw, digest=key, returned=True)
    return value, raw, key
