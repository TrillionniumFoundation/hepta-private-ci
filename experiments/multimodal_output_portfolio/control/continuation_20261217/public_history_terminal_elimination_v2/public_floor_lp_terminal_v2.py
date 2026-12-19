"""Public-history LP lower bound plus independently checked integer upper bound.
This is a fixed-generator, information-constrained relaxation, not NN training.
"""
import hashlib
from fractions import Fraction as F
import public_history_floor as original
import empirical_entropic_interval as interval
import bounded_rational_lp as lp
import public_history_flow_terminal_v2 as flow

MAX_SEEDS = 4


def solve(raw, budget, seed_policies=(), pivot_cap=lp.MAX_PIVOTS):
    original.need(type(budget) is original.Budget, "one original shared Budget")
    original.need(type(pivot_cap) is int and 0 <= pivot_cap <= lp.MAX_PIVOTS, "pivot cap")
    original.need(type(seed_policies) in (tuple, list) and len(seed_policies) <= MAX_SEEDS,
                  "bounded predeclared seed policies")
    ops = lp.Ops(budget)
    report = {"schema": "hepta.public-history-floor-flow-lp-terminal-v2",
              "status": "unknown_resource", "input_validated": False,
              "input_provenance_verified": False, "deployment_authority": False,
              "original_B_gate_changed": False, "shared_NN_optimum_claimed": False,
              "floor_scope": None, "input_sha256": None, "flow": None, "lp": None,
              "full_dual": None, "full_farkas": None, "terminal_substitution": "exact_nonroot",
              "seeds": [], "continuous": None, "hamilton": None,
              "discrete_feasibility": "unknown", "selected": None,
              "partition_bound": None, "ce_bound": None, "ce_regret_upper": None,
              "ce_transform_unavailable": None, "approximate_pruning": False,
              "core_git": flow.CORE_GIT, "interval_git": flow.INTERVAL_GIT,
              "proof_git": flow.PROOF_GIT}
    prepared, best, lower, infeasible = None, None, None, False
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    initial_work = budget.work

    def consider(record, origin):
        nonlocal best
        if record["feasible"]:
            candidate = {"origin": origin, "counts": record["counts"], "moments": record["moments"]}
            if best is None or record["moments"][5] < best["moments"][5]:
                best = candidate

    try:
        original.need(type(raw) is bytes and raw, "nonempty original input bytes")
        if len(raw) > original.MAX_INPUT:
            raise original.Exhausted("original input byte capacity")
        report["input_sha256"] = hashlib.sha256(raw).hexdigest()
        parsed = original.compile_input(raw, budget)
        report.update(input_validated=True, floor_scope=parsed[0]["floor_scope"],
                      binding=parsed[0]["binding"], declared_floor=parsed[0]["floor"])
        lower = F(1, 16)  # Verified reward domain: exp(-(1+R)) >= exp(-2) > 1/16.
        prepared = flow.build(raw, parsed, ops, work)
        report["flow"] = flow.public_summary(prepared)
        matrix = prepared["matrix"]
        zero_v, zero_lam = (F(0),) * len(matrix.equal), (F(0),) * len(matrix.greater)
        flow.lift_and_verify_dual(prepared, {"v": zero_v, "lambda": zero_lam,
                                             "value": F(0)}, ops)
        for i, seed in enumerate(seed_policies):
            try:
                checked = flow.check_counts(prepared, seed, ops)
                seed_record = {"index": i, **checked,
                    "counts_sha256": hashlib.sha256(original.canonical(checked["counts"])).hexdigest()}
                report["seeds"].append(seed_record)
                consider(checked, "predeclared_seed_" + str(i))
            except original.Invalid as exc:
                report["seeds"].append({"index": i, "rejected": str(exc)[:256]})
        ops.tick(len(matrix.greater))
        empty = next((i for i, (row, rhs) in enumerate(matrix.greater) if not row and rhs > 0), None)
        if empty is None:
            outcome = lp.solve(matrix, ops, pivot_cap)
        else:
            certificate = {"v": zero_v,
                "lambda": tuple(F(int(i == empty)) for i in range(len(matrix.greater))),
                "value": matrix.greater[empty][1]}
            lp.verify_dual(matrix, certificate["v"], certificate["lambda"], ops, farkas=True)
            outcome = {"status": "infeasible_exact", "primal": None, "dual": None,
                "farkas": certificate, "phase_i_value": None, "pivots": 0,
                "optimal_lower_problem": False, "independently_checked_empty_row": empty}
        report["lp"] = outcome
        if outcome["farkas"] is not None:
            report["full_farkas"] = flow.lift_and_verify_dual(prepared, outcome["farkas"], ops, True)
            original.need(best is None, "feasible integer witness contradicts Farkas")
            infeasible = True
            report["status"] = "continuous_infeasible_exact"
        else:
            if outcome["dual"] is not None:
                report["full_dual"] = flow.lift_and_verify_dual(prepared, outcome["dual"], ops)
                lower = max(lower, report["full_dual"]["value"])
            if outcome["primal"] is not None:
                continuous = flow.verify_flow(prepared, outcome["primal"]["vector"], ops)
                report["continuous"] = continuous
                rounded = flow.hamilton(prepared, continuous["policy"], ops)
                checked = flow.check_counts(prepared, rounded["counts"], ops)
                tau = rounded["trajectory_tv_bound"]
                original.need(all(abs(checked["moments"][k] - continuous["moments"][k]) <= tau
                                  for k in (0, 1, 2, 3, 6)), "actual same-law TV consequences")
                report["hamilton"] = {**rounded, "floor_feasible": checked["feasible"],
                                      "moments": checked["moments"]}
                consider(checked, "checked_Hamilton")
            report["status"] = ("bounded_feasible" if best is not None else "continuous_only")
            if outcome["status"] == "unknown_resource":
                report["status"] = "unknown_resource"
                report["resource_stop"] = outcome.get("error")
    except original.Exhausted as exc:
        report.update(status="unknown_resource", resource_stop=str(exc))
    except (original.Invalid, UnicodeError, ValueError, RecursionError) as exc:
        report.update(status=("unknown_checked_state" if report["input_validated"]
                              else "rejected_input"), error=str(exc)[:512])

    report["verified_partition_lower"] = lower
    report["reward_domain_partition_lower"] = F(1, 16) if report["input_validated"] else None
    report["discrete_feasibility"] = "infeasible" if infeasible else ("feasible" if best else "unknown")
    if best is not None:
        report["selected"] = best
        upper = best["moments"][5]
        original.need(lower is not None and 0 < lower <= upper <= 1, "same-query L/U order")
        report["partition_bound"] = (lower, upper)
        try:
            ops.tick(3 * interval.LOG_TERMS)
            log_two = interval.log_unit(F(2), work)
            log_l = interval.log_positive(lower, log_two, work)
            log_u = interval.log_positive(upper, log_two, work)
            ops.tick(0)
            report["ce_bound"] = (max(F(-1), -1 - F(log_u[1], interval.GRID)),
                                  min(F(1), -1 - F(log_l[0], interval.GRID)))
            report["ce_regret_upper"] = min(F(2), F(log_u[1] - log_l[0], interval.GRID))
            original.need(report["ce_bound"][0] <= report["ce_bound"][1] and
                          report["ce_regret_upper"] >= 0, "directed CE bounds")
        except (original.Exhausted, interval.Rejected, original.Invalid) as exc:
            report["ce_transform_unavailable"] = str(exc)[:256]
    report.update(work={"start": initial_work, "end": budget.work, "limit": budget.limit},
                  transcendental_work=work,
                  limits={"variables": lp.MAX_VARIABLES, "rows": lp.MAX_ROWS,
                          "nonzero": lp.MAX_NONZERO, "tableau_cells": lp.MAX_TABLEAU_CELLS,
                          "LP_rational_bits": lp.MAX_BITS, "parser_bits": original.MAX_BITS,
                          "pivots": pivot_cap, "output_bytes": original.MAX_OUTPUT},
                  optimality_scope="one behavior policy per complete public history; fixed generator",
                  integer_infeasibility_requires_checked_Farkas=True,
                  rounding_never_waives_quality_floors=True)
    public = lp.rational_json(report)
    original.need(len(original.canonical(public)) <= original.MAX_OUTPUT, "output byte capacity")
    return public
