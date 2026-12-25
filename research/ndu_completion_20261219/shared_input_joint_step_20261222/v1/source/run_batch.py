"""At most three accepted shared updates; all inputs and weights stay fixed."""
import time
from fractions import Fraction as F
import interval_math as im
import joint_interval_primitives as jp
import joint_history_graph as hg
import step_math as sm
from external_inputs import declared_contexts, INITIAL_THETA, MAX_ITERATIONS
from batch_math import aggregate_before, aggregate_record, aggregate_transfer, weighted_interval
from batch_core import Work, before_input, after_input


def run(ledger, absolute_deadline):
    contexts = declared_contexts()
    theta = tuple(INITIAL_THETA)
    radius = F(sm.RADIUS_TEXT)
    work = Work(ledger, absolute_deadline)
    started, cpu_started = time.monotonic(), time.process_time()
    im.COUNTS.clear(); jp.COUNTS.clear()
    steps, accepted_margins, committed_policy, committed_values = [], [], None, None
    initial_actual, final_actual = None, None
    status = "maximum_three_attempts_completed"
    work.save("DECLARED_BATCH.json", dict(inputs=[c.record() for c in contexts],
        theta=theta, theta_hex=[v.hex() for v in theta], budget=3, mask=sm.MASK,
        radius=radius, maximum_iterations=MAX_ITERATIONS,
        encoder="tanh(encoder_phi * public_feature)", default_feature=1,
        original_solver_and_history_graph_unchanged=True))
    for iteration in range(MAX_ITERATIONS):
        before_theta = theta
        before = [before_input(c, theta, radius, iteration, work) for c in contexts]
        aggregate = work.phase("iteration_" + str(iteration) + ".exact_aggregation",
            lambda: aggregate_before(contexts, before), "batch_aggregations")
        if committed_policy is None:
            committed_policy = [r["policy"] for r in before]
            committed_values = [r["fixed"] for r in before]
            initial_actual = weighted_interval(contexts, committed_values)
            final_actual = initial_actual
        else:
            # These values came from the preceding accepted point at the same theta.
            for record, policy in zip(before, committed_policy):
                work.phase("iteration_" + str(iteration) + ".retained_policy:" + record["input_id"],
                           lambda r=record, p=policy: hg.validate_policy(r["point_graph"], p),
                           "retained_policy_validations")
            cached = work.phase("iteration_" + str(iteration) + ".retained_actual_values",
                lambda: weighted_interval(contexts, committed_values), "cached_actual_aggregations")
            sm.require(cached == final_actual, "same_retained_actual_objective")
            work.calls["retained_value_inputs"] = work.calls.get("retained_value_inputs", 0) + len(contexts)
        proposal = work.phase("iteration_" + str(iteration) + ".single_shared_proposal",
            lambda: sm.propose(theta, aggregate["gradient"], aggregate["epsilon"],
                               aggregate["curvature"], radius), "shared_proposals")
        work.save("iteration_" + str(iteration) + ".proposal.json",
            dict(shared_theta=theta, inputs=[c.record() for c in contexts],
                 aggregate=aggregate_record(aggregate), proposal=proposal))
        row = dict(iteration=iteration, theta_before=theta, proposal=proposal,
                   accepted=False, transferred=False, input_count=len(contexts))
        if not proposal["actual_coordinates_changed"]:
            row.update(reason=proposal["reason"], primary_margin=None,
                       theta_after=theta, policy_retained=True)
            steps.append(row)
            work.save("iteration_" + str(iteration) + ".outcome.json", row)
            status = "stopped_at_first_null_or_rounded_zero_proposal"
            break
        after = [after_input(c, old, theta, proposal["new"], radius, iteration, work)
                 for c, old in zip(contexts, before)]
        transfer = work.phase("iteration_" + str(iteration) + ".batch_transfer",
            lambda: aggregate_transfer(contexts, before, after, aggregate, proposal),
            "batch_transfers")
        proposed_actual = weighted_interval(contexts, [r["selected"] for r in after])
        row.update(transferred=True, transfer=transfer, primary_margin=transfer["primary_margin"],
                   current_actual_value=sm.interval_record(final_actual),
                   proposed_actual_value=sm.interval_record(proposed_actual),
                   current_policy_equals_this_step_pi0=committed_policy == [r["policy"] for r in before],
                   actual_history_before=[r["actual_history"] for r in before],
                   actual_history_after=[r["actual_history"] for r in after],
                   per_input_gains=[dict(input_id=c.name, weight=c.weight,
                       actual_minus_old_optimal=sm.difference(n["selected"], o["optimal"]),
                       actual_minus_retained_actual=sm.difference(n["selected"], retained),
                       optimal_minus_old_optimal=sm.difference(n["optimal"], o["optimal"]))
                       for c, o, n, retained in zip(contexts, before, after, committed_values)])
        if transfer["accepted"]:
            candidate_total = sum(accepted_margins, F(0)) + transfer["primary_margin"]
            independent_gain = sm.difference(proposed_actual, initial_actual)
            sm.require(candidate_total <= independent_gain[1],
                       "contradiction_cumulative_margin")
            row.update(accepted=True, reason="strict_shared_margin",
                       theta_after=proposal["new"], policy_retained=False,
                       cumulative_margin=candidate_total,
                       independent_final_minus_initial=independent_gain)
            # In-process research iterate only; never a production adoption.
            # I/O or timeout failure propagates to the managed external driver.
            work.save("iteration_" + str(iteration) + ".outcome.json", row)
            theta = tuple(proposal["new"])
            committed_policy = [r["policy"] for r in after]
            committed_values = [r["selected"] for r in after]
            accepted_margins.append(transfer["primary_margin"])
            final_actual = proposed_actual
        else:
            row.update(reason="nonpositive_shared_transfer_margin", theta_after=theta,
                       policy_retained=True)
            work.save("iteration_" + str(iteration) + ".outcome.json", row)
            status = "stopped_at_first_nonpositive_margin"
        steps.append(row)
        sm.require(all(theta[i].hex() == INITIAL_THETA[i].hex() for i in (4, 5, 6)),
                   "same_preferences_across_all_iterations")
        if not transfer["accepted"]:
            break
        sm.require(before_theta == tuple(proposal["old"]), "same_current_shared_theta")
    total = sum(accepted_margins, F(0))
    independent = sm.difference(final_actual, initial_actual)
    sm.require(total <= independent[1], "final_cumulative_margin_consistent")
    maximum = dict(original_float_solves=18, original_reverse=9, point_graphs=18,
                   domain_graphs=9, point_fixed_folds=27, point_optimal_folds=18,
                   domain_folds=9, shared_proposals=3, batch_aggregations=3,
                   batch_transfers=3, gradient_pullbacks=9, input_mapping_calls=27,
                   retained_policy_validations=6, cached_actual_aggregations=2,
                   retained_value_inputs=6, default_face_comparisons=1)
    for name, bound in maximum.items():
        sm.require(work.calls.get(name, 0) <= bound, "declared_maximum_work:" + name)
    result = dict(schema="hepta.shared-external-input-joint-step.result.v1",
        passed=True, status=status, attempted_iterations=len(steps),
        accepted_iterations=len(accepted_margins), steps=steps,
        inputs=[c.record() for c in contexts], theta_initial=INITIAL_THETA, theta_final=theta,
        initial_actual_value=sm.interval_record(initial_actual),
        final_actual_value=sm.interval_record(final_actual), cumulative_margin=total,
        independent_final_minus_initial=independent, committed_policies=committed_policy,
        immutable_preferences=[theta[i].hex() for i in (4, 5, 6)],
        calls=dict(work.calls), maximum_calls=maximum, phase_costs=list(work.phases),
        primitive_work=dict(jp.COUNTS), interval_work=dict(im.COUNTS),
        wall_before_final_summary=time.monotonic()-started,
        cpu_before_final_summary=time.process_time()-cpu_started,
        cost_snapshot_excludes_final_summary_write=True,
        model_calls=0, FD_calls=0, RNG_calls=0, backtracking_attempts=0)
    work.save("BATCH_RESULT.json", result)
    return sm.json_ready(result)
