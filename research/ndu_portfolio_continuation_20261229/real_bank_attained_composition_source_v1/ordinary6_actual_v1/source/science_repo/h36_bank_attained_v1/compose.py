"""Real bank words through one graph and exact rendering, with live refusal."""
from h36_weight_terminal_v1.common import Meter, Journal, need, S, T, ceildiv
from h36_p256_fixed_family_v1.numerics import _counters, _counter_gate
from .types import CompositionEvidence, _issue
from .budget import admit_budget
from .optimized_source import acquire_optimized_bank_family
from .session import prepare_bank_table
from .entry import solve_attained
from .renderer_arguments import renderer_arguments
from .guards import remember
from .admission import MISSING


def compose_bank_arithmetic(owner, request, scope_raw, *,
                            expected_scope_digest, work, trace):
    """A conditional arithmetic return explicitly refuses any future owner dispatch."""
    m = Meter(work, trace, (owner, request, scope_raw, expected_scope_digest))
    try:
        log = Journal(work)
        trace["composition_journal"] = log
        plan = m.step("binding", 8192, lambda: admit_budget(
            request, work, trace["entry_units_before"]))
        trace["budget_plan"] = plan
        intent, intent_sha = log.record("composition.intent.json",
            dict(plan=plan, expected_scope_digest=expected_scope_digest,
                 producer_source_generation=request.expected_source_generation,
                 goal="OFFLINE_REAL_BANK_CONDITIONAL_H36_ARITHMETIC",
                 future_owner_admission="REFUSED", missing=MISSING,
                 owner_action_count_at_intent_creation=0,
                 owner_action_count_scope="prefix before acquire_bank; not final bank count"), 16384, m)
        trace["intent_raw"] = intent
        family_trace, table_trace, solve_trace = {}, {}, {}
        trace["bank_trace"], trace["table_trace"], trace["solve_trace"] = (
            family_trace, table_trace, solve_trace)
        family = m.step("bank_record", 4096, lambda: acquire_optimized_bank_family(
            owner, request, scope_raw, expected_scope_digest=expected_scope_digest,
            work=work, trace=family_trace))
        trace["completed_family"] = family
        session = m.step("family_check", 4096, lambda: prepare_bank_table(
            family, expected_family_digest=family.digest, work=work, trace=table_trace))
        trace["completed_session"] = session
        attained = m.step("point_binding", 4096, lambda: solve_attained(
            session, expected_session_digest=session.digest, work=work, trace=solve_trace))
        trace["completed_attained"] = attained
        rendered, render_traces = [], []
        trace["completed_rendered"], trace["render_traces"] = rendered, render_traces
        for kind, count in (("image", 784), ("speech", 4096)):
            args_trace, local = {}, {}
            render_traces.append(dict(kind=kind, arguments=args_trace, render=local))
            args = m.step("binding", 1024, lambda: renderer_arguments(
                attained, kind, work=work, trace=args_trace))
            def render():
                from dyadic_is_renderer_v1 import render_pair
                return render_pair(kind, args.left_raw, args.right_raw, args.numerator0,
                                   work=work, trace=local)
            value = m.step("point_binding", 4096, render)
            rendered.append(value)
            need(local.get("returned") is True and local.get("provisional") is value,
                 "COMPLETE_LOCAL_RENDER_BEFORE_COMPOSITION")
            log.put("rendered."+kind+".f32le", value.raw, 4*count, m)
            log.put("rendered."+kind+".json", value.metadata_raw, 8192, m)

        def bounds():
            from dyadic_is_renderer_v1.words import (
                MIX_DENOMINATOR_BITS, ABSOLUTE_ERROR_NUMERATOR)
            _counter_gate(_counters())
            need(len(rendered) == 2 and all(
                row["render"]["input_identity"]["numerator0"] == attained.renderer_numerator0
                for row in render_traces), "SAME_SELECTED_RENDER_WEIGHT")
            errors = tuple(row["render"]["maximum_error_numerator"] for row in render_traces)
            need(MIX_DENOMINATOR_BITS == 276 and all(
                type(x) is int and 0 <= x <= ABSOLUTE_ERROR_NUMERATOR for x in errors),
                 "ORIGINAL_EXACT_RENDER_ERROR_DOMAIN")
            den = 5 << MIX_DENOMINATOR_BITS
            selected = 3*errors[0] + 2*errors[1]
            uniform = 5*ABSOLUTE_ERROR_NUMERATOR
            cn = attained.envelope.cn_upper_units
            upper_shift = ceildiv(cn*uniform, den)
            selected_shift = ceildiv(cn*selected, den)
            final_floor = ceildiv(cn, T)
            upper = min(0, attained.upper_units+upper_shift)
            raw_low = max(-4*S, attained.lower_units-selected_shift)
            tick_low = max(-4*S, attained.lower_units-selected_shift-final_floor)
            need(tick_low <= raw_low <= upper, "CONDITIONAL_DELIVERED_BOUND_ORDER")
            return dict(denominator_bits=256, ideal_raw_lower=attained.lower_units,
                ideal_raw_upper=attained.upper_units, cn_upper_units=cn,
                selected_error_numerator=selected, uniform_error_numerator=uniform,
                error_denominator=den, selected_shift=selected_shift,
                global_uniform_shift=upper_shift, selected_final_floor=final_floor,
                delivered_raw_policy_lower=raw_low, delivered_tick_policy_lower=tick_low,
                delivered_objective_upper=upper, delivered_raw_gap=upper-raw_low,
                delivered_tick_gap=upper-tick_low,
                scope="same conditional deterministic graph and acquired words only",
                acquisition_prefix_in_objective=False, live_owner_policy_gap=None)
        transfer = m.step("coverage_bound", 16384, bounds)
        trace["conditional_delivery_transfer"] = transfer

        def result():
            used = work.units-trace["entry_units_before"]
            need(0 <= used <= plan["whole_upper"], "COMPLETE_PREFIX_WITHIN_DECLARED_BOUND")
            return dict(schema="hepta.bank-attained-conditional-composition.v1",
                status="ARITHMETIC_COMPLETE_LIVE_ADMISSION_REFUSED",
                future_owner_admission="REFUSED", missing=MISSING,
                intent_digest=intent_sha, family_digest=family.digest,
                session_digest=session.digest, attained_digest=attained.digest,
                original_bank_generation=request.expected_source_generation,
                render_metadata_sha256=[v.metadata_sha256 for v in rendered],
                conditional_transfer=transfer, plan=plan,
                used_units_before_record=used, record_is_before_hash_and_final_check=True,
                work=work.snapshot(), original_bank_owner_phase="TERMINAL",
                source_bank_actual_resources="retained in actual bank original",
                future_owner_calls=0, owner_reactivation_calls=0, remaining_budget_reset=False,
                physical_joint_law=None, full_objective_value=None, full_monetary_fee=None,
                family_originals=family.journal.snapshot(),
                composition_originals_before_result=log.snapshot(),
                source_authenticity="actual producers plus externally pinned Runtime source",
                execution_permission="DENY_LIVE_OWNER_DISPATCH")
        raw, key = log.build_record("composition.result.json", result, 65536, m)
        def finish():
            need((work.limit, work.deadline_ns, work.started_ns) == family.work_binding
                 and work.units-trace["entry_units_before"] <= plan["whole_upper"],
                 "UNCHANGED_FINAL_WORK_AND_DECLARED_COST")
            out = _issue(CompositionEvidence, family=family, session=session,
                attained=attained, rendered=tuple(rendered), record=raw, digest=key,
                originals=log.snapshot(), work_snapshot=work.snapshot(),
                live_admission="REFUSED")
            trace["provisional"] = out
            return out
        out = m.step("point_return", 16384, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        remember(m, error)
        raise
