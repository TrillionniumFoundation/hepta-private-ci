"""The first complete graph is an envelope, never fixed-weight PointEvidence."""
from h36_weight_terminal_v1.common import Meter, S, T, ceildiv, need
from h36_weight_terminal_v1.contract import MAX_POINTS
from h36_weight_terminal_v1.terminals import compile_terminals
from h36_weight_terminal_v1.point_binding import _path
from h36_weight_table_v1.point import current
from h36_weight_table_v1.originals import point_originals, pair, action_row
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from h36_p256_table_graph_v1 import numeric
from h36_p256_table_graph_v1.meter import Meter as TableMeter
from .types import Q, VERSION, SHARED_GENERATION, EnvelopeEvidence, _issue
from .guards import require_selection, remember


def enclose_envelope(session, selection, *, work, trace):
    m = Meter(work, trace, (session, selection))
    try:
        def shared():
            require_selection(selection, session, work)
            trace["library_before"] = _counters()
            _counter_gate(trace["library_before"])
        m.step("point_binding", 4096, shared)
        family, log = session.family, session.family.journal
        def reserve():
            need(log.point_attempts < MAX_POINTS, "POINT_ATTEMPT_CAP")
            log.point_attempts += 1
            return log.point_attempts
        number = m.step("family_check", 128, reserve)
        trace["point_attempt_number"] = number
        prefix = "point."+str(number)+"."
        nodes, ticks = compile_terminals(family, selection.masks, m)
        terminal = dict(schema="hepta.h36-bank-attained-envelope-terminals.v1",
            problem="PER_MASK_GRID_OPTIMAL_TERMINAL_GRAPH",
            family_digest=family.digest, binding_digest=family.binding.digest,
            session_digest=session.digest, selector_digest=selection.digest,
            shared_table_digest=session.grid.digest, backend=VERSION,
            shared_basis_generation=SHARED_GENERATION, point_attempt=number,
            selected_mask_rows=selection.masks, ordered_terminal_ticks=ticks,
            each_mask_weights=[[[w.numerator, w.denominator] for w in c.weights]
                               for c in selection.choices],
            q=Q, denominator_bits=256, ticks_per_unit=T,
            fixed_weight_node_values=False, source_authenticity=None,
            actual_owner_admission=None, execution_permission="DENY_ALL")
        terminal_raw, scope = log.record(prefix+"terminal.json", terminal, 262144, m)
        local = {}
        trace["numeric_trace"] = local
        tm = TableMeter(work, local, (session, selection, scope, nodes))
        local["scope_digest"], local["grid"] = scope, session.grid
        values = numeric.sweep(nodes, scope, session.grid, tm)
        need(len(values) == 2478 and local["service_actions"] == 7844
             and local["tail_actions"] == 2415, "COMPLETE_ENVELOPE_GRAPH")
        tick, current_raw, current_version, tail = m.step("current", 64, lambda:
            current(session, nodes, values, scope, tm))
        trace["current_value"], trace["current_tail_action"] = tick, tail
        path, terminal_ticks = _path(family, nodes, values, m)

        def recover():
            need(len(path) == 36-family.binding.slot and bool(path),
                 "ALL_REAL_ENVELOPE_PATH_SLOTS")
            final_progress = path[-1][3]
            mask = int(final_progress[1] == 2)+2*int(final_progress[2] == 2)
            final_node = nodes[family.ids[final_progress]]
            need(final_node.terminal_ticks == terminal_ticks
                 and selection.choices[mask].mask == mask,
                 "SELECTED_COMPLETE_PATH_TERMINAL")
            trace["recovered_mask"], trace["final_progress"] = mask, final_progress
            trace["recovered_weights"] = selection.choices[mask].weights
            return final_progress, mask, selection.choices[mask].weights
        final_progress, mask, weights = m.step("point_binding", 1024, recover)

        def bounds():
            remaining = 36-family.binding.slot
            cn = local["tables"].minus[remaining][0].hi
            need(0 <= cn <= S, "REAL_REMAINING_OUTWARD_CONTRACTION")
            tick_error, grid_error = ceildiv(cn, T), ceildiv(7*cn, 5*Q)
            upper = min(0, tick.hi+tick_error+grid_error)
            width = 1+36*(session.grid.eta+session.grid.error+3)
            need(-4*S <= tick.lo <= tick.hi <= 0
                 and tick.hi-tick.lo <= width, "ENVELOPE_TICK_WIDTH")
            need(tick.lo <= upper <= 0, "ENVELOPE_RAW_UPPER_ORDER")
            trace["conditional_upper_provisional"] = dict(
                upper_units=upper, denominator_bits=256, scope_digest=scope,
                cn_upper_units=cn, terminal_correction=tick_error,
                grid_correction=grid_error, fixed_weight_lower=None)
            return cn, tick_error, grid_error, upper
        cn, tick_error, grid_error, upper = m.step("point_binding", 5120, bounds)
        storage_raw, storage_digest = point_originals(
            session, nodes, values, prefix, scope, m, tm)
        wrapper = dict(schema="hepta.h36-bank-attained-envelope-layout.v1",
            envelope_digest=scope, selector_digest=selection.digest,
            session_digest=session.digest, family_digest=family.digest,
            storage_layout=(prefix+"numeric.json", len(storage_raw), storage_digest),
            storage_schema="hepta.h36-weight-table-numeric-layout.v1",
            storage_point_digest_field_means="this envelope scope, not a fixed weight",
            fixed_weight_node_values=False, envelope_problem=terminal["problem"],
            current_tail_original="current_tail_action in this envelope result",
            denominator_bits=256, execution_permission="DENY_ALL")
        numeric_raw, numeric_digest = log.record(
            prefix+"envelope_layout.json", wrapper, 16384, m)

        def result():
            after = _counters()
            _counter_gate(after)
            delta = {key:after[key]-value for key, value in trace["library_before"].items()}
            trace["library_after_before_record"] = after
            return dict(schema="hepta.h36-bank-attained-envelope-result.v1",
                family_digest=family.digest, binding_digest=family.binding.digest,
                envelope_digest=scope, selector_digest=selection.digest,
                session_digest=session.digest, table_digest=session.grid.digest,
                numeric_digest=numeric_digest, denominator_bits=256,
                tick_value=pair(tick), cn_upper_units=cn,
                terminal_correction=tick_error, grid_correction=grid_error,
                joint_raw_upper_units=upper, q=Q, terminal_rounding_denominator=T,
                current_node=family.ids[family.binding.progress],
                actual_slot=family.binding.slot, tail_mode=family.binding.tail_mode,
                current_policy_raw=current_raw.decode("ascii"),
                current_policy_digest=current_version,
                current_tail_action=None if tail is None else action_row(tail),
                complete_path=path, final_progress=final_progress,
                final_terminal_ticks=terminal_ticks, selected_mask=mask,
                selected_weights=[[w.numerator, w.denominator] for w in weights],
                selected_terminal_row=selection.masks[mask],
                all_nodes=len(values), service_actions=local["service_actions"],
                tail_actions=local["tail_actions"], query_attempts=local["query_attempts"],
                query_local_returns=local["query_returns"], actual_numeric_delta=delta,
                original_h1_calls_this_envelope=delta["tree.solves"],
                library_before=trace["library_before"], library_after=after,
                entry_units_before=trace["entry_units_before"], work_before=trace["work_before"],
                work_after=work.snapshot(), originals_before_result=log.snapshot(),
                work_snapshot_stage="inside record, before hash and final check",
                off_path_fixed_weight_claim=False, fixed_weight_policy_lower=None,
                source_authenticity=None, actual_owner_admission=None,
                physical_bank_cost=None, natural_calibration_error=None,
                execution_permission="DENY_ALL")
        result_raw, unused_key = log.build_record(prefix+"result.json", result, 262144, m)

        def finish():
            require_selection(selection, session, work)
            after = _counters()
            _counter_gate(after)
            trace["library_after"] = after
            need(after == trace["library_before"], "NO_EXTRA_H1_IN_ENVELOPE")
            out = _issue(EnvelopeEvidence, session=session, selection=selection,
                scope_digest=scope, nodes=nodes, values=values, tick_value=tick,
                cn_upper_units=cn, terminal_correction=tick_error,
                grid_correction=grid_error, raw_upper_units=upper,
                current_path=path, final_progress=final_progress,
                terminal_mask=mask, selected_weights=weights,
                final_terminal_ticks=terminal_ticks,
                complete_policy=tuple((v.index, v.selected, v.policy_raw, v.policy_version)
                                      for v in values),
                terminal_record=terminal_raw, numeric_record=numeric_raw,
                result_record=result_raw, originals=log.snapshot(), work_snapshot=work.snapshot())
            trace["provisional"] = out
            return out
        out = m.step("point_return", 32768, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        remember(m, error)
        raise
