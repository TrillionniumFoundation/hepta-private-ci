"""Two scans under one old Work: envelope upper, then a fixed-weight lower."""
from h36_weight_terminal_v1.common import Meter, need
from h36_weight_terminal_v1.contract import MAX_POINTS
from h36_weight_table_v1.contract import require_session
from h36_weight_table_v1.point import evaluate_point
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from .contract import (VERSION, Q, INTENT, RESULT, SHARED_PACKET, SHARED_GENERATION,
                       THEORY, JointEvidence, _issue, require_envelope)
from .selector import choose_masks
from .envelope import enclose_envelope
from .binding import bind_path


def solve_joint(session, *, expected_session_digest, work, trace):
    m = Meter(work, trace, (session, expected_session_digest))
    try:
        def admit():
            require_session(session, work, expected_session_digest)
            family = session.family
            need(len(family.members) == 2 and family.binding.paid == (True, True),
                 "TWO_PAID_COMPONENTS_REQUIRED")
            need(INTENT not in family.journal.names, "ONE_JOINT_ENVELOPE_ATTEMPT")
            need(family.journal.point_attempts <= MAX_POINTS-2,
                 "TWO_ORIGINAL_POINT_ATTEMPTS_REQUIRED")
            trace["library_before"] = _counters()
            _counter_gate(trace["library_before"])
        m.step("point_binding", 4096, admit)
        family, log = session.family, session.family.journal
        intent = dict(schema="hepta.h36-terminal-envelope-intent.v1",
            backend=VERSION, session_digest=session.digest, family_digest=family.digest,
            binding_digest=family.binding.digest, q=Q, theory=THEORY,
            prior_point_attempts=log.point_attempts, scans=2,
            work_binding=family.work_binding, earlier_units=work.units,
            shared_source_packet=SHARED_PACKET, shared_source_generation=SHARED_GENERATION,
            target="ENVELOPE_THEN_ORIGINAL_FIXED_WEIGHT_POINT",
            retries=False, source_authenticity=None, execution_permission="DENY_ALL")
        intent_raw, intent_digest = log.record(INTENT, intent, 16384, m)
        trace["intent_raw"], trace["intent_digest"] = intent_raw, intent_digest
        selection = m.step("point_binding", 1024, lambda: choose_masks(session, m))
        trace["completed_selection"] = selection
        envelope_trace = {}
        trace["envelope_trace"] = envelope_trace
        envelope = enclose_envelope(session, selection, work=work, trace=envelope_trace)
        trace["completed_envelope"] = envelope
        trace["conditional_joint_upper_units"] = envelope.raw_upper_units
        point_trace = {}
        trace["point_trace"] = point_trace
        point = evaluate_point(session, envelope.selected_weights,
            expected_session_digest=session.digest, work=work, trace=point_trace)
        trace["completed_point"] = point
        relation = m.step("point_binding", 4096, lambda:
            bind_path(envelope, point, point_trace, session, m))
        trace["completed_path_binding"] = relation

        def bounds():
            require_envelope(envelope, session, work)
            low, high = point.tick_value.lo, envelope.raw_upper_units
            width = (envelope.tick_value.hi-envelope.tick_value.lo
                     +point.tick_value.hi-point.tick_value.lo
                     +envelope.terminal_correction+envelope.grid_correction)
            need(low <= high and 0 <= high-low <= width, "ORDERED_JOINT_RAW_BOUNDS")
            trace["joint_bounds_provisional"] = dict(lower=low, upper=high,
                gap=high-low, width_bound=width, denominator_bits=256)
            return low, high, width
        low, high, width = m.step("coverage_bound", 4096, bounds)

        def document():
            after = _counters()
            _counter_gate(after)
            trace["library_after_before_record"] = after
            return dict(schema="hepta.h36-terminal-envelope-joint-result.v1",
                backend=VERSION, intent_digest=intent_digest,
                family_digest=family.digest, binding_digest=family.binding.digest,
                session_digest=session.digest, table_digest=session.grid.digest,
                selector_digest=selection.digest, envelope_digest=envelope.scope_digest,
                point_digest=point.point_digest, recovered_mask=envelope.terminal_mask,
                weights=[[w.numerator, w.denominator] for w in point.weights],
                denominator_bits=256, lower_units=low, upper_units=high,
                gap_units=high-low, numerical_width_bound_units=width,
                envelope_tick=[envelope.tick_value.lo, envelope.tick_value.hi],
                fixed_tick=[point.tick_value.lo, point.tick_value.hi],
                cn_upper_units=envelope.cn_upper_units,
                terminal_floor_correction=envelope.terminal_correction,
                continuous_grid_correction=envelope.grid_correction, q=Q,
                same_path_binding=relation, lower_origin="second fixed-weight complete policy",
                upper_domain="original128-bit K2 paid weight domain, bounded by continuous domain",
                common_problem="same deterministic successful graph, targets, fees, clock and family",
                complete_fixed_policy_digest=point.point_digest,
                program_source_verification="external frozen Runtime binding; IDs are declarations",
                library_before=trace["library_before"], library_after=after,
                entry_units_before=trace["entry_units_before"], work_before=trace["work_before"],
                work_after=work.snapshot(), originals_before_result=log.snapshot(),
                record_stage="encoded before hash and final source/work check",
                source_authenticity=None, actual_owner_admission=None, physical_bank_cost=None,
                natural_calibration_error=None, true_policy_regret=None,
                execution_permission="DENY_ALL")
        raw, digest = log.build_record(RESULT, document, 262144, m)

        def finish():
            require_session(session, work, expected_session_digest)
            require_envelope(envelope, session, work)
            after = _counters()
            _counter_gate(after)
            trace["library_after"] = after
            need(after == trace["library_before"], "NO_NEW_H1_DURING_TWO_SCANS")
            out = _issue(JointEvidence, session=session, envelope=envelope, point=point,
                weights=point.weights, lower_units=low, upper_units=high,
                gap_units=high-low, width_bound_units=width, record=raw, digest=digest,
                originals=log.snapshot(), work_snapshot=work.snapshot())
            trace["provisional"] = out
            return out
        out = m.step("point_return", 32768, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
