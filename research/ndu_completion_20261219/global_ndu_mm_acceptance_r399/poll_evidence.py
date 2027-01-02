"""Check the mechanical joins around the unchanged MM adapter result."""
from fractions import Fraction as F

from cell_terminal_law import FrozenLaw, identity, require
from joint_moment_state import Work
from poll_plan import bounded_source
from poll_protocol import Observation, PollBlocked


def check_observation(request, intent, original_attempt, observation, journal):
    with Work(journal, "coordinate_materialization_join") as work:
        require(type(observation) is Observation, "exact Observation required")
        require(observation.original_attempt == original_attempt,
                "observation must bind the exact original attempt bytes")
        bounded_source(observation.checkpoint, "candidate checkpoint")
        bounded_source(observation.materialization_source, "actual parameter materialization")
        bounded_source(observation.accuracy_source, "direction error/debit source")
        require(type(observation.candidate) is FrozenLaw, "complete candidate FrozenLaw required")
        require(type(observation.coordinates) is tuple and
                len(observation.coordinates) == len(request.coordinates),
                "complete actual coordinate vector required")
        for value in observation.coordinates:
            work.number(value)
        if observation.coordinates != intent["coordinates"] or observation.checkpoint == request.checkpoint:
            raise PollBlocked("NUMERIC_LIMIT", "actual edit is not the exact nonzero frozen coordinate step")
        work.number(observation.extra_debit)
        require(observation.extra_debit >= 0, "nonnegative explicit extra debit required")
        if observation.new_gap_upper is not None:
            work.number(observation.new_gap_upper)
            require(observation.new_gap_upper >= 0, "nonnegative new gap enclosure required")
        return work.finish({"exact_coordinate_join": True,
                            "materialization_source_still_requires_boundary_verification": True})


def join_result(request, accuracy, prepared, observation, adapter, original, journal):
    with Work(journal, "coordinate_adapter_result_join") as work:
        require(type(adapter) is dict and original.get("status") == "COMPLETE",
                "complete original adapter return required")
        if adapter.get("decision") == "KEEP_UNRESOLVED":
            raise PollBlocked("UNKNOWN", adapter.get("reason", "unresolved adapter return"))
        require(adapter.get("schema") == "hepta.cell-global-terminal-adapter.v1" and
                adapter.get("finite_law_checked") is True and original.get("core_returned") is True,
                "complete finite-law core return required")
        core = adapter["core_result"]
        require(core == original["core_result"] and
                core["schema"] == "hepta.global-ndu.mm-edit-result.v1",
                "same original core result required")
        comparison = core["declared_comparison"]
        freeze = prepared["preimage"]
        require(comparison["objective_family"] == freeze["objective_family"],
                "frozen objective family required")
        for role in ("baseline", "candidate"):
            for name, value in freeze["common"].items():
                require(comparison[role][name] == value, "frozen input/terminal/cost/units required")
        for name, value in freeze["baseline"].items():
            require(comparison["baseline"][name] == value, "one exact old policy/execution law required")
        require(comparison["candidate"]["policy"] != comparison["baseline"]["policy"],
                "distinct edited policy identity required")
        require(original["parameter_freeze"] == comparison["parameter_freeze"] ==
                identity(original["parameter_freeze_preimage"]),
                "original full comparison freeze required")
        p = request.parameters
        require(core["common_auxiliary_parameters"] ==
                {"beta": p.beta, "delta": p.delta, "eta": p.eta, "scale": p.scale} and
                core["strict_threshold"] == prepared["forcing"] and
                core["baseline_root_interval"] == p.baseline_root,
                "frozen profile/root/forcing required")
        for flag in ("actual_coverage_admitted", "cost_ledger_admitted", "policy_activation",
                     "parameter_update_performed", "global_policy_optimum_claimed"):
            require(core[flag] is False, "original mathematical scope must remain unchanged")
        lower = work.op("sub", core["actual_J_gain_lower"], observation.extra_debit)
        width = work.op("sub", core["surrogate_G_difference"][1],
                        core["surrogate_G_difference"][0])
        errors = work.op("add", request.baseline.evaluation_error.bound,
                         observation.candidate.evaluation_error.bound)
        width = work.op("add", work.op("add", width, work.op("mul", F(2), errors)),
                        observation.extra_debit)
        old_gap = core["baseline_actual_anchor_gap_upper"]
        work.number(old_gap)
        ready = lower > prepared["forcing"]
        second_order = None
        if accuracy is not None and observation.new_gap_upper is not None:
            alpha2 = prepared["alpha_squared"]
            limits = (
                work.op("mul", accuracy.old_gap_coefficient, alpha2),
                work.op("mul", accuracy.new_gap_coefficient, alpha2),
                work.op("mul", accuracy.interval_coefficient, alpha2),
            )
            second_order = {"old_gap": old_gap, "new_gap": observation.new_gap_upper,
                            "difference_width_plus_debit": width, "limits": limits,
                            "within_limits": old_gap <= limits[0] and
                            observation.new_gap_upper <= limits[1] and width <= limits[2]}
        return work.finish({
            "adjusted_lower": lower, "forcing": prepared["forcing"],
            "accept_ready_numerically": ready, "second_order": second_order,
            "candidate_policy": comparison["candidate"]["policy"],
            "candidate_execution_law": comparison["candidate"]["execution_law"],
            "comparison_freeze": comparison["parameter_freeze"],
            "checkpoint": bounded_source(observation.checkpoint, "candidate checkpoint"),
            "actual_coverage_admitted": False, "cost_ledger_admitted": False,
            "policy_activation": False,
        })
