"""One complete envelope and an attained fixed-weight policy lower."""
from h36_weight_terminal_v1.common import Meter, need
from h36_weight_terminal_v1.contract import MAX_POINTS
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from .types import VERSION, Q, INTENT, SELECTOR, RESULT, THEORY, AttainedPathEvidence, _issue
from .guards import require_session, require_envelope, remember, source_kind
from .selector import choose_masks
from .envelope import enclose_envelope
from .path_binding import bind_attained_path


def solve_attained(session, *, expected_session_digest, work, trace):
    m = Meter(work, trace, (session, expected_session_digest))
    try:
        def admit():
            require_session(session, work, expected_session_digest)
            family = session.family
            need(len(family.members) == 2 and family.binding.paid == (True, True),
                 "TWO_ACQUIRED_COMPONENTS")
            need(INTENT not in family.journal.names
                 and SELECTOR not in family.journal.names
                 and RESULT not in family.journal.names,
                 "ONE_ATTAINED_SELECTION_ATTEMPT")
            need(family.journal.point_attempts < MAX_POINTS,
                 "ONE_COMPLETE_GRAPH_SLOT_REQUIRED")
            trace["library_before"] = _counters()
            _counter_gate(trace["library_before"])
        m.step("point_binding", 4096, admit)
        family, log = session.family, session.family.journal
        intent = dict(schema="hepta.h36-bank-attained-intent.v1",
            backend=VERSION, session_digest=session.digest, family_digest=family.digest,
            binding_digest=family.binding.digest, theory=THEORY, q=Q,
            source_kind=source_kind(session), complete_graph_scans=1,
            later_path_inverse_calls=0, later_path_table_queries=0,
            prior_point_attempts=log.point_attempts, work_binding=family.work_binding,
            earlier_units=work.units, retries=False, actual_owner_admission=None,
            execution_permission="DENY_ALL")
        intent_raw, intent_digest = log.record(INTENT, intent, 16384, m)
        trace["intent_raw"], trace["intent_digest"] = intent_raw, intent_digest
        selection = m.step("point_binding", 1024, lambda: choose_masks(session, m))
        trace["completed_selection"] = selection
        local = {}
        trace["envelope_trace"] = local
        envelope = enclose_envelope(session, selection, work=work, trace=local)
        trace["completed_envelope"] = envelope
        trace["conditional_joint_upper_units"] = envelope.raw_upper_units
        relation, path_raw, path_digest = bind_attained_path(envelope, session, local, m)
        trace["completed_path_binding"] = relation

        def bounds():
            require_envelope(envelope, session, work)
            low, high = envelope.tick_value.lo, envelope.raw_upper_units
            width = (envelope.tick_value.hi-envelope.tick_value.lo
                     +envelope.terminal_correction+envelope.grid_correction)
            need(low <= high and 0 <= high-low <= width, "ATTAINED_RAW_BOUND_ORDER")
            trace["bounds_provisional"] = dict(lower=low, upper=high,
                gap=high-low, numerical_width_bound=width, denominator_bits=256)
            return low, high, width
        low, high, width = m.step("coverage_bound", 4096, bounds)

        def document():
            after = _counters()
            _counter_gate(after)
            trace["library_after_before_record"] = after
            return dict(schema="hepta.h36-bank-attained-result.v1",
                backend=VERSION, intent_digest=intent_digest,
                session_digest=session.digest, table_digest=session.grid.digest,
                family_digest=family.digest, binding_digest=family.binding.digest,
                envelope_digest=envelope.scope_digest, selector_digest=selection.digest,
                path_binding_digest=path_digest, lower_units=low, upper_units=high,
                gap_units=high-low, numerical_width_bound_units=width,
                weights=[[w.numerator, w.denominator] for w in envelope.selected_weights],
                renderer_numerator0=relation["renderer_numerator0"], renderer_denominator=Q,
                recovered_mask=envelope.terminal_mask, denominator_bits=256,
                lower_origin="same-weight complete attained envelope policy",
                first_graph_nodes=2478, service_actions=7844, tail_actions=2415,
                fixed_weight_full_graph_calls=0, extra_path_inverse_calls=0,
                extra_path_table_queries=0, extra_path_p256_rational_calls=1,
                off_path_values_are_envelope=True, same_path_binding=relation,
                common_problem="fixed successful graph, targets, fees, clock and weight face",
                source_kind=source_kind(session), full_objective_value=None,
                acquisition_prefix_charged_in_objective=False,
                actual_owner_admission=None, full_monetary_fee=None,
                natural_calibration_error=None, true_policy_regret=None,
                library_before=trace["library_before"], library_after=after,
                entry_units_before=trace["entry_units_before"], work_before=trace["work_before"],
                work_after=work.snapshot(), work_binding=family.work_binding,
                originals_before_result=log.snapshot(),
                record_stage="before hash and the final shared Work check",
                execution_permission="DENY_ALL")
        raw, key = log.build_record(RESULT, document, 262144, m)

        def finish():
            require_session(session, work, expected_session_digest)
            require_envelope(envelope, session, work)
            after = _counters()
            _counter_gate(after)
            trace["library_after"] = after
            need(after == trace["library_before"], "NO_NEW_H1_OR_NONLINEAR_CALL")
            out = _issue(AttainedPathEvidence, session=session, envelope=envelope,
                weights=envelope.selected_weights,
                renderer_numerator0=relation["renderer_numerator0"],
                fixed_path=envelope.current_path, path_interval=None,
                lower_units=low, upper_units=high, gap_units=high-low,
                record=raw, digest=key, originals=log.snapshot(), work_snapshot=work.snapshot())
            trace["provisional"] = out
            return out
        out = m.step("point_return", 32768, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        remember(m, error)
        raise
