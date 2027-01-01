"""Same-family complete weight point using the privately shared inverse table."""
from h36_weight_terminal_v1.common import Meter, S, T, need, ceildiv
from h36_weight_terminal_v1.binding import admit_weights
from h36_weight_terminal_v1.contract import PointEvidence, MAX_POINTS, _issue
from h36_weight_terminal_v1.terminals import terminal_masks, compile_terminals
from h36_weight_terminal_v1.point_binding import _path
from h36_p256_full_graph_v1.policy import version
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from h36_p256_table_graph_v1 import numeric
from h36_p256_table_graph_v1.meter import Meter as TableMeter
from .contract import VERSION, require_session
from .originals import pair, action_row, point_originals


def current(session, nodes, values, point_digest, tm):
    family, binding = session.family, session.family.binding
    index = family.ids[binding.progress]
    if binding.tail_mode:
        row = numeric.query_row(nodes[index], binding.slot, tm, purpose="current_tail")
        action = numeric.tail(nodes[index], binding.slot, tm.p["tables"], session.grid, tm)
        row["waits"] = 36-binding.slot
        numeric.close_row(row, tm)
        raw, key = version(nodes[index], (action,), 0, point_digest, tm, slot=binding.slot)
        return action.value, raw, key, action
    value = values[index]
    return value.value, value.policy_raw, value.policy_version, None


def evaluate_point(session, weights, *, expected_session_digest, work, trace):
    m = Meter(work, trace, (session, weights, expected_session_digest))
    try:
        def shared():
            require_session(session, work, expected_session_digest)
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
        integers, denominator = m.step("weights", 512, lambda:
            admit_weights(family.binding, weights, m))
        masks = terminal_masks(family, integers, denominator, m)
        nodes, ticks = compile_terminals(family, masks, m)
        terminal = dict(schema="hepta.h36-weight-shared-table-terminal.v1",
            family_digest=family.digest, binding_digest=family.binding.digest,
            evidence_kind=family.binding.evidence_kind, point_attempt=number,
            weights=[[w.numerator, w.denominator] for w in weights],
            common_denominator=denominator, integer_weights=integers,
            masks=masks, ordered_terminal_ticks=ticks, backend=VERSION,
            session_digest=session.digest, shared_table_digest=session.grid.digest,
            raw_rule="(base_terminal_ticks*mask_den-mask_extra_num)/(T*mask_den)",
            tick_rule="base_terminal_ticks-ceil(mask_extra_num/mask_den)",
            raw_and_tick_box=[-4, 0], ticks_per_unit=T,
            model="same fixed original deterministic successful service graph",
            source_authenticity=None, actual_owner_admission=None, physical_bank_cost=None)
        terminal_raw, point_digest = log.record(prefix+"terminal.json", terminal, 262144, m)
        local = {}
        trace["numeric_trace"] = local
        tm = TableMeter(work, local, (session, point_digest, nodes))
        local["scope_digest"], local["grid"] = point_digest, session.grid
        values = numeric.sweep(nodes, point_digest, session.grid, tm)
        need(len(values) == 2478 and local["service_actions"] == 7844
             and local["tail_actions"] == 2415, "COMPLETE_NEW_WEIGHT_GRAPH")
        tick_value, current_raw, current_version, tail_action = m.step("current", 64,
            lambda: current(session, nodes, values, point_digest, tm))
        trace["current_tail_action"] = tail_action
        trace["current_value"] = tick_value
        path, terminal_ticks = _path(family, nodes, values, m)

        def bounds():
            remaining = 36-family.binding.slot
            cn_hi = local["tables"].minus[remaining][0].hi
            need(0 <= cn_hi <= S, "SAME_ACTUAL_REMAINING_CONTRACTION")
            extra = ceildiv(cn_hi, T)
            raw_upper = min(0, tick_value.hi+extra)
            limit = 1+36*(session.grid.eta+session.grid.error+3)
            need(-4*S <= tick_value.lo <= tick_value.hi <= 0
                 and tick_value.hi-tick_value.lo <= limit,
                 "UNIFORM_SHARED_TABLE_TICK_WIDTH")
            need(tick_value.lo <= raw_upper <= 0
                 and raw_upper-tick_value.lo <= limit+extra
                 and 1000*(raw_upper-tick_value.lo) < S,
                 "WHOLE_RAW_POINT_WIDTH")
            trace["tick_width_limit"], trace["terminal_rounding_upper"] = limit, extra
            return cn_hi, raw_upper
        cn_hi, raw_upper = m.step("point_binding", 1024, bounds)
        numeric_raw, numeric_digest = point_originals(
            session, nodes, values, prefix, point_digest, m, tm)

        def result():
            observed = _counters()
            trace["library_after_before_record"] = observed
            _counter_gate(observed)
            observed_delta = {key:observed[key]-value
                              for key, value in trace["library_before"].items()}
            return dict(schema="hepta.h36-weight-shared-table-point-result.v1",
                family_digest=family.digest, binding_digest=family.binding.digest,
                point_digest=point_digest, session_digest=session.digest,
                table_digest=session.grid.digest, numeric_digest=numeric_digest,
                numeric_schema="hepta.h36-weight-table-numeric-layout.v1",
                weights=[[w.numerator, w.denominator] for w in weights],
                tick_value=pair(tick_value), raw_lower_units=tick_value.lo,
                raw_upper_units=raw_upper, cn_upper_units=cn_hi,
                denominator_bits=256, terminal_rounding_denominator=T,
                tick_width_limit=trace["tick_width_limit"],
                terminal_rounding_upper=trace["terminal_rounding_upper"],
                current_node=family.ids[family.binding.progress],
                actual_slot=family.binding.slot, tail_mode=family.binding.tail_mode,
                current_policy_raw=current_raw.decode("ascii"),
                current_policy_digest=current_version,
                current_tail_action=None if tail_action is None else action_row(tail_action),
                complete_path=path, final_terminal_ticks=terminal_ticks,
                all_nodes=len(values), service_actions=local["service_actions"],
                tail_actions=local["tail_actions"], query_attempts=local["query_attempts"],
                query_local_returns=local["query_returns"],
                original_h1_calls_this_point=observed_delta["tree.solves"],
                observed_numeric_delta=observed_delta,
                shared_h1_construction_delta=session.construction_delta,
                library_before=trace["library_before"], library_after=observed,
                entry_units_before=trace["entry_units_before"], work_before=trace["work_before"],
                work_after=work.snapshot(),
                work_snapshot_stage="inside result encoding before hash and final check",
                originals_before_result=log.snapshot(), source_authenticity=None,
                actual_owner_admission=None, physical_bank_cost=None,
                natural_calibration_error=None, true_policy_regret=None,
                execution_permission="DENY_ALL")
        result_raw, unused_key = log.build_record(prefix+"result.json", result, 262144, m)

        def finish():
            after = _counters()
            _counter_gate(after)
            trace["library_after"] = after
            need(after == trace["library_before"], "NO_NEW_H1_OR_NONLINEAR_CALLS")
            out = _issue(PointEvidence, family=family, point_digest=point_digest,
                weights=weights, common_denominator=denominator,
                integer_weights=integers, tick_value=tick_value, cn_upper_units=cn_hi,
                raw_upper_units=raw_upper,
                complete_policy=tuple((v.index, v.selected, v.policy_raw, v.policy_version)
                                      for v in values),
                current_path=path, terminal_record=terminal_raw, numeric_record=numeric_raw,
                result_record=result_raw, originals=log.snapshot(), work_snapshot=work.snapshot())
            trace["provisional"] = out
            return out
        out = m.step("point_return", 32768, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
