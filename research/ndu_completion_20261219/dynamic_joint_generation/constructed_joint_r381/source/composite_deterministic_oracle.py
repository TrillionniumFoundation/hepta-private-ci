"""SOURCE_ONLY: complete empirical-context deterministic oracle, before backward.

No model forward, gate forward, sampler, optimizer, or parameter adoption.
The unchanged one-atom NDU kernel supplies numerical H estimates, not outward
bounds. Empirical targets enter table terminal values: this is not a live gate.
"""
from fractions import Fraction
import math
import torch
from composite_refinement import CompositePrefixTable, CompositeState, FixedMask
from composite_costs import CostContract
from composite_training import PROFILE, TICK_RATE
from training_implicit_ndu import Trace, ndu_backup
from deterministic_bellman_table import ROOT, MASKS, all_states, action_children, solve_float_table


def _rational(value):
    if type(value) is not Fraction:
        raise TypeError("explicit exact reference fee")
    return {"n": str(value.numerator), "d": str(value.denominator)}


def _scalar(value):
    if (type(value) is not torch.Tensor or value.device.type != "cpu"
            or value.dtype != torch.float64 or tuple(value.shape) != ()
            or not bool(torch.isfinite(value))):
        raise ValueError("one finite CPU float64 scalar")
    return float(value.detach())


def _error(error):
    return dict(type=type(error).__name__, message=str(error))


def evaluate_deterministic_oracle(table, costs, reference_setup_cost, trace, journal):
    """Return the full numerical Markov comparator at the same fixed context.

    Run in torch.no_grad(), after table.prepare(), before differentiate_context.
    A separate empty Trace with capacity >=15 is mandatory. The reference setup
    invoice is explicit and policy-independent for this comparison. The intended
    driver uses the frozen learned-half full-path counts (4 gate,5 backup) for
    costs.setup_cost(table.completed_work()["declared_dense_macs"],4,5)[0].
    Those reference counts are a contract, not unobserved completed work.

    Returns policy with tuple keys and FixedMask objects for an optional later
    evaluation, plus policy_rows for JSON retention. Do not feed target-based
    oracle choices into a live gate or count their value as a learned benefit.
    """
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-retained oracle journal")
    journal.update(
        status="STARTED", first_error=None, table_journal={},
        terminal_rows=[], fee_rows=[], kernel_attempts=[], trace=[],
        setup=None, source_call_bound=15, model_calls=0, gate_calls=0,
        backward_calls=0, extra_signed_density_diagnostic_sqrt_calls=0,
        parameter_updates=0, oracle_uses_empirical_targets=True,
        numeric_is_strict_upper_certificate=False,
        no_encode_pre_setup_STOP_included=False,
    )
    bound_trace = False
    try:
        if torch.is_grad_enabled() or torch.is_inference_mode_enabled():
            raise ValueError("explicit no_grad; preserve the prepared graph for unique backward")
        if (type(table) is not CompositePrefixTable
                or table.journal.get("status") != "COMPLETE"
                or table.journal.get("backward_started", False)):
            raise ValueError("complete unconsumed original table before backward")
        if type(costs) is not CostContract:
            raise TypeError("unchanged frozen cost contract")
        if type(reference_setup_cost) is not Fraction or reference_setup_cost < 0:
            raise ValueError("explicit nonnegative common reference setup fee")
        if (type(trace) is not Trace or trace.records
                or type(trace.maximum_calls) is not int
                or not 15 <= trace.maximum_calls <= 4096):
            raise ValueError("separate empty Trace with capacity for 15 scalar backups")
        if (PROFILE.delta, PROFILE.rho, PROFILE.lam, PROFILE.beta,
                PROFILE.bound, PROFILE.rate_bound) != (1., .02, .005, .1, 4., .02):
            raise ValueError("do not change the original F/H profile")
        if TICK_RATE != -1. / 64:
            raise ValueError("unchanged continue tick penalty")
        bound_trace = True
        journal["trace"] = trace.records
        journal["context"] = dict(table.metadata)
        journal["reference_setup_cost"] = _rational(reference_setup_cost)
        table.fence.check(content=True)
        states = all_states()
        terminal, fee_values = {}, {}
        prototype = None
        for key in states:
            state = CompositeState(*key)
            value_tensor = table.terminal_value(state)
            value = _scalar(value_tensor)
            terminal[key] = value
            if prototype is None:
                prototype = value_tensor.detach()
            journal["terminal_rows"].append(dict(
                state=key, value=value, value_hex=value.hex(),
                source="same prepared empirical-target terminal scalar",
            ))
            expected_children = tuple(
                (mask, (state.child(*mask).image_steps,
                        state.child(*mask).speech_steps,
                        state.child(*mask).budget,
                        state.child(*mask).ticks_left))
                for mask, _ in action_children(key)
            )
            if expected_children != action_children(key):
                raise ValueError("pure table graph differs from original CompositeState.child")
        for mask in MASKS:
            exact_fee = costs.mask_cost(mask, gate_evaluated=False)
            fee = float(exact_fee)
            if not math.isfinite(fee) or fee < 0:
                raise ValueError("finite nonnegative deterministic event fee")
            fee_values[mask] = fee
            journal["fee_rows"].append(dict(
                mask=mask, exact_fee=_rational(exact_fee), binary64_fee=fee,
                binary64_fee_hex=fee.hex(),
                binary64_fee_exact_lift=_rational(Fraction.from_float(fee)),
                gate_evaluated=False,
            ))

        def backup(payoff, rate, attempt):
            # Record the attempted call before any tensor construction or kernel.
            attempt.update(kernel_status="STARTED", trace_index=len(trace.records))
            journal["kernel_attempts"].append(attempt)
            values = prototype.new_tensor([payoff])
            rate_tensor = prototype.new_tensor(rate)
            output = ndu_backup(values, torch.zeros_like(values), rate_tensor, PROFILE, trace)
            attempt["kernel_status"] = "KERNEL_RETURNED"
            result = _scalar(output)
            attempt.update(kernel_status="COMPLETE", kernel_result_hex=result.hex())
            return result

        values, selected = solve_float_table(
            terminal, fee_values, backup, journal["table_journal"]
        )
        root = values[ROOT]
        setup_fee = float(reference_setup_cost)
        if not math.isfinite(setup_fee):
            raise ValueError("finite explicit setup fee")
        setup_payoff = root - setup_fee
        setup = dict(
            status="STARTED", root_before_charge=root, root_before_charge_hex=root.hex(),
            exact_fee=_rational(reference_setup_cost), binary64_fee=setup_fee,
            binary64_fee_hex=setup_fee.hex(),
            binary64_fee_exact_lift=_rational(Fraction.from_float(setup_fee)),
            payoff=setup_payoff, payoff_hex=setup_payoff.hex(), tick_rate=0.,
        )
        journal["setup"] = setup
        if not -4.0 <= setup_payoff <= 0.0:
            raise ValueError("common setup payoff outside unchanged profile")
        value = backup(setup_payoff, 0., setup)
        if not -4.0 <= value <= 0.0:
            raise ValueError("setup result outside unchanged invariant bracket")
        setup.update(status="COMPLETE", value=value, value_hex=value.hex())
        table.fence.check(content=True)
        if table.journal["status"] != "COMPLETE":
            raise ValueError("oracle must leave the attached table unconsumed")
        policy = {s: ("STOP" if a == "STOP" else FixedMask(*a))
                  for s, a in selected.items()}
        policy_rows = [dict(state=s, choice=selected[s],
                            value=values[s], value_hex=values[s].hex())
                       for s in states]
        journal.update(
            status="COMPLETE", root_before_setup_charge_numerical=root,
            root_before_setup_charge_hex=root.hex(),
            common_setup_numerical_value=value, common_setup_value_hex=value.hex(),
            policy_rows=policy_rows,
            exact_global_model_optimum=False, certified_argmax=False,
            extra_oracle_planner_work_charged_in_reference_invoice=False,
            complete_physical_cost_established=False,
            scalar_iteration_tariff=_rational(costs.scalar_iteration_price),
        )
        return dict(
            root_before_setup_charge_numerical=root,
            common_setup_numerical_value=value,
            policy=policy, policy_rows=policy_rows, journal=journal,
            numerical_estimate_only=True, target_oracle=True,
            no_encode_pre_setup_STOP_included=False,
        )
    except BaseException as error:
        journal.update(status="FAILED", first_error=_error(error))
        raise
    finally:
        # Trace is the retained actual prefix; never substitute the full-path cap.
        rows = trace.records if bound_trace else []
        forwards = [r for r in rows if r.get("phase") == "forward"]
        succeeded = [r for r in forwards if r.get("status") == "SUCCEEDED"]
        incomplete = [r for r in forwards if r.get("status") != "SUCCEEDED"]
        journal["actual_work"] = dict(
            kernel_call_attempt_records=len(journal["kernel_attempts"]),
            trace_forward_started=len(forwards),
            trace_forward_succeeded=len(succeeded),
            trace_backward_started=sum(r.get("phase") == "backward" for r in rows),
            scalar_bisection_iterations=sum(r.get("scalar_iterations", 0) for r in forwards),
            risk_scale_sqrt_for_completed_forwards=len(succeeded),
            incomplete_forward_scale_sqrt_count_unknown=bool(incomplete),
            H_scalar_evaluations_for_completed_forwards_source_path=83 * len(succeeded),
            incomplete_forward_H_scalar_evaluations_unknown=bool(incomplete),
            successful_path_counts_are_source_derived_not_instruction_tracing=True,
            extra_signed_density_diagnostic_sqrt_calls=0,
            model_calls=0, gate_calls=0, backward_requested=0,
            parameter_updates=0,
        )
