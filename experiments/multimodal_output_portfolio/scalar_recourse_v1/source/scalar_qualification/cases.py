"""Fixed qualification menu. No actor training or natural-data entry."""
from dataclasses import asdict
import hashlib
import math
import time

import numpy as np
from scipy.optimize import minimize

import scalar_control as candidate
from qualified_31d.finite_ndu_hcsn_bridge_20261229 import finite_control as finite
from qualified_31d.residual_controller_20261229 import policy_residual as policy
from . import config as C


def checked_batch(e, model, q, check_feasible=True):
    e.take("policy_batch_evaluations")
    return model.evaluate(np.asarray(q, dtype=float)[None],
                          tolerance=C.ROOT_TOLERANCE, check_feasible=check_feasible)


def one(result):
    return {name: (value[0] if hasattr(value, "shape") else value)
            for name, value in result.items()}


def threshold_cases(e, oracle):
    for ai, alpha in enumerate((1/8, 51/80)):
        m0 = oracle.marginal(0., alpha, 0.)
        for j, ratio in enumerate((0., 1-2**-20, 1., 1+2**-20)):
            name = f"threshold-{ai}-{j}"
            row = e.case(name)
            price = ratio*m0
            row.update(alpha=alpha, price=price, generic_scalar_helper_only=True)
            actual = candidate.target_threshold(alpha, price)
            row["actual"] = actual
            reference = oracle.late_share(alpha, price)
            row["independent_brent_share"] = reference
            e.check(name+"-share", abs(actual["share"]-reference) <= C.TOL["late_share"],
                    dict(actual=actual["share"], reference=reference))
            expected = "zero_price" if j == 0 else ("interior" if j == 1 else "no_service")
            e.check(name+"-branch", actual["case"] == expected, actual["case"])
            e.finish_case()
    for ai, alpha in enumerate((2**-40, 2**-600)):
        m0 = oracle.marginal(0., alpha, 0.)
        for j, ratio in enumerate((.5, 1-2**-20)):
            name = f"threshold-tiny-{ai}-{j}"
            row = e.case(name)
            price = ratio*m0
            row.update(alpha=alpha, price=price, price_over_m0=ratio,
                       generic_scalar_helper_only=True)
            actual = candidate.target_threshold(alpha, price)
            row["actual"] = actual
            reference = oracle.late_share(alpha, price)
            row["independent_brent_share"] = reference
            e.check(name+"-share", abs(actual["share"]-reference) <= C.TOL["late_share"],
                    dict(actual=actual["share"], reference=reference))
            e.check(name+"-branch", actual["case"] == "interior", actual["case"])
            e.finish_case()


def seam_cases(e, oracle):
    alpha = 51*2/160
    quarter_price = oracle.marginal(.25, alpha, 0.)
    definitions = [
        ("carry", dict(budget=1., service_cost=.15), "interior-carry"),
        ("no-late", dict(budget=2., service_cost=1.), "interior-no-late"),
        ("quarter", dict(budget=2., service_cost=quarter_price/2), "left-endpoint"),
    ]
    for label, changes, kind in definitions:
        row = e.case("seam-"+label)
        p = candidate.Profile(**C.DRIVER, **changes)
        old = finite.Profile(**asdict(p), noise_profile="complete")
        e.take("policy_batch_constructions")
        model = policy.PolicyBatch([old])
        share = oracle.late_share(p.alpha, p.price)
        center = (1-share)/3 if kind == "interior-carry" else share
        if kind == "left-endpoint":
            center = .25
        points = [center-C.SEAM_STEP, center]
        if kind != "left-endpoint":
            points.append(center+C.SEAM_STEP)
        row.update(profile=asdict(p), independent_share=share, center=center,
                   kind=kind, observations=[])
        e.check("seam-"+label+"-location", 0 < center <= .25,
                dict(center=center, share=share))
        for u in points:
            e.take("candidate_reduced_calls")
            reduced = candidate.reduced(u, p, root_tolerance=C.ROOT_TOLERANCE)
            q = np.asarray(candidate.full_policy(u, reduced["v"]))
            full = one(checked_batch(e, model, q))
            reference_value = oracle.value(q, old)
            h0 = 1+p.dt*p.discount+p.dt*p.utility_curvature*math.tanh(float(full["value"]))
            chain = (full["gradient"][0].sum()
                     +reduced["v_derivative"]*np.trace(full["gradient"][1:]))*h0
            observation = dict(reduced=reduced, full=full, oracle_value=reference_value,
                               full_policy_rhs_chain=float(chain))
            row["observations"].append(observation)
            e.check("seam-"+label+"-value", abs(reference_value-full["value"]) <= C.TOL["value"],
                    reference_value-float(full["value"]))
            e.check("seam-"+label+"-derivative", abs(chain-reduced["rhs_derivative"]) <= C.TOL["slope"],
                    float(chain-reduced["rhs_derivative"]))
        slopes = [x["reduced"]["rhs_derivative"] for x in row["observations"]]
        e.check("seam-"+label+"-continuity-observation", max(slopes)-min(slopes) < C.TOL["seam"], slopes)
        if kind == "interior-carry":
            expected = ("target_interior", "carry_binding")
        elif kind == "interior-no-late":
            expected = ("target_interior", "no_late_service")
        else:
            expected = None
        if expected is not None:
            observed = tuple(row["observations"][i]["reduced"]["activity"] for i in (0, -1))
            e.check("seam-"+label+"-activities", observed == expected, observed)
        else:
            e.check("quarter-left-derivative-negative", slopes[-1] < 0, slopes[-1])
        e.finish_case()


def slsqp(e, oracle, model, p, start, profile_index, start_index):
    e.take("slsqp_attempts")
    local = dict(profile_index=profile_index, start_index=start_index,
                 function_calls=0, callbacks=0, last_trial=None)
    e.state["active_optimizer"] = local
    matrix = np.zeros((4, 20)); matrix[:, :4] = 1
    for j in range(4):
        matrix[j, 4+4*j:8+4*j] = 1
    def objective(flat):
        if local["function_calls"] >= 384:
            raise RuntimeError("per-SLSQP objective-call cap")
        e.take("slsqp_objective_calls")
        local["function_calls"] += 1
        q = np.asarray(flat).reshape(5, 4)
        local["last_trial"] = q.copy()
        result = one(checked_batch(e, model, q, check_feasible=False))
        value = float(result["value"])
        if not math.isfinite(value) or not np.isfinite(result["gradient"]).all():
            raise ArithmeticError("nonfinite SLSQP objective/gradient")
        e.event("f", dict(p=profile_index, s=start_index, n=local["function_calls"],
                           v=value, q=hashlib.sha256(q.astype("<f8").tobytes()).hexdigest()), 256)
        return -value, -result["gradient"].ravel()
    def callback(flat):
        if local["callbacks"] >= C.SLSQP_ITERATIONS:
            raise RuntimeError("per-SLSQP callback cap")
        e.take("slsqp_callbacks")
        local["callbacks"] += 1
        q = np.asarray(flat).reshape(5, 4)
        result = one(checked_batch(e, model, q, check_feasible=False))
        e.event("i", dict(p=profile_index, s=start_index, n=local["callbacks"],
                           q=q, v=float(result["value"]), g=float(result["gap"])), 768)
    started_ns = time.monotonic_ns()
    try:
        result = minimize(objective, np.asarray(start).ravel(), jac=True, method="SLSQP",
                          bounds=[(0., 1.)]*20,
                          constraints=dict(type="ineq", fun=lambda x: 1-matrix@x,
                                           jac=lambda x: -matrix),
                          callback=callback,
                          options=dict(maxiter=C.SLSQP_ITERATIONS, ftol=C.SLSQP_FTOL))
    finally:
        local["wall_ns"] = time.monotonic_ns()-started_ns
    q = result.x.reshape(5, 4)
    full = one(checked_batch(e, model, q, check_feasible=False))
    row = dict(success=bool(result.success), status=int(result.status),
               message=str(result.message), nit=int(result.nit), nfev=int(result.nfev),
               njev=int(result.njev), returned_objective=float(result.fun),
               policy=q.copy(), full=full,
               oracle_value=oracle.value(q, p),
               constraints=(1-matrix@result.x), minimum_coordinate=float(q.min()),
               work=dict(function_calls=local["function_calls"], callbacks=local["callbacks"]),
               wall_ns=local["wall_ns"], wall_scope="Single minimize call; descriptive only.")
    e.state.pop("active_optimizer", None)
    return row


def profile_cases(e, oracle):
    known = None
    for index, spec in enumerate(C.profiles()):
        row = e.case(f"profile-{index:02d}")
        row["input"] = spec
        settings = {k:v for k,v in spec.items() if k != "label"}
        p = candidate.Profile(**C.DRIVER, **settings)
        old = finite.Profile(**asdict(p), noise_profile="complete")
        e.take("policy_batch_constructions")
        model = policy.PolicyBatch([old])
        e.take("candidate_solves")
        started_ns = time.monotonic_ns()
        try:
            result = candidate.solve(p, bisection_steps=C.BISECTION_STEPS,
                                     root_tolerance=C.ROOT_TOLERANCE)
        finally:
            row["candidate_wall_ns"] = time.monotonic_ns()-started_ns
            row["wall_scope"] = "Single candidate.solve call; descriptive only."
        row["candidate"] = result
        reported = e.state.setdefault("completed_candidate_reported_counts", {})
        for key, value in result["counts"].items():
            if key != "maximum_observed_root_residual":
                reported[key] = reported.get(key, 0) + value
        q = np.asarray(result["policy"], dtype=float)
        full = one(checked_batch(e, model, q))
        row["full_policy_batch"] = full
        independent = oracle.value(q, old)
        gamma, vertex = oracle.gamma(full["gradient"], q)
        row.update(independent_value=independent, independent_gamma=gamma,
                   independent_support_vertex=vertex)
        prefix = f"profile-{index:02d}"
        e.check(prefix+"-feasible", policy.feasible(q), q)
        e.check(prefix+"-value", max(abs(independent-result["value"]),
                                    abs(full["value"]-result["value"])) <= C.TOL["value"],
                dict(candidate=result["value"], batch=float(full["value"]), independent=independent))
        e.check(prefix+"-gamma", abs(gamma-full["gap"]) <= C.TOL["gamma"],
                dict(enumerated=gamma, batch=float(full["gap"])))
        e.check(prefix+"-small-full-gap", -C.TOL["gamma"] <= gamma <= C.TOL["candidate_gap"], gamma)
        share = oracle.late_share(p.alpha, p.price)
        row["independent_late_share"] = share
        e.check(prefix+"-late-share", abs(share-result["threshold"]["share"]) <= C.TOL["late_share"], share)
        right = result["trace"][1]
        e.check(prefix+"-upper-left-negative", right["rhs_derivative"] < 0,
                dict(derivative=right["rhs_derivative"], activity=right["activity"],
                     v_derivative=right["v_derivative"]))
        if share > .25+C.TOL["late_share"]:
            e.check(prefix+"-upper-carry-tangent", right["v_derivative"] == -4, right["v_derivative"])
        e.check(prefix+"-reachable-status", result["status"] in
                ("observed_left_boundary", "observed_interior_bracket"), result["status"])
        e.check(prefix+"-no-formal-certificate", not result["formal_bracket_guarantee"]
                and not result["formal_derivative_enclosure"], result["observed_early_interval"])
        reduced = result["final_reduced"]
        h0 = 1+p.dt*p.discount+p.dt*p.utility_curvature*math.tanh(float(full["value"]))
        chain = (full["gradient"][0].sum()+reduced["v_derivative"]*np.trace(full["gradient"][1:]))*h0
        e.check(prefix+"-full-gradient-chain", abs(chain-reduced["rhs_derivative"]) <= C.TOL["slope"],
                float(chain-reduced["rhs_derivative"]))
        interior = np.asarray(C.interior_policy())
        interior_full = one(checked_batch(e, model, interior))
        plus_values, minus_values, fd = [], [], np.zeros((5, 4))
        for coordinate in range(20):
            e.take("finite_difference_coordinates")
            plus, minus = interior.copy(), interior.copy()
            plus.flat[coordinate] += C.FD_STEP; minus.flat[coordinate] -= C.FD_STEP
            if not policy.feasible(plus) or not policy.feasible(minus):
                raise AssertionError("predeclared interior finite-difference policy left domain")
            yp, ym = oracle.value(plus, old), oracle.value(minus, old)
            plus_values.append(yp); minus_values.append(ym)
            fd.flat[coordinate] = (yp-ym)/(2*C.FD_STEP)
        row["gradient_check"] = dict(policy=interior, full=interior_full,
                                      plus_values=plus_values, minus_values=minus_values,
                                      finite_difference=fd)
        error = float(np.max(abs(fd-interior_full["gradient"])))
        e.check(prefix+"-all20-independent-gradient", error <= C.TOL["gradient"], error)
        row["slsqp"] = []
        for start_index, start in enumerate(C.optimizer_starts()):
            ref = slsqp(e, oracle, model, old, start, index, start_index)
            row["slsqp"].append(ref)
            e.check(prefix+f"-slsqp-{start_index}-termination", ref["success"],
                    dict(status=ref["status"], message=ref["message"], nit=ref["nit"]))
            e.check(prefix+f"-slsqp-{start_index}-feasible",
                    ref["minimum_coordinate"] >= -C.TOL["feasible"] and
                    float(np.min(ref["constraints"])) >= -C.TOL["feasible"], ref["constraints"])
            difference = ref["oracle_value"]-result["value"]
            e.check(prefix+f"-slsqp-{start_index}-value", abs(difference) <= C.TOL["slsqp_value"], difference)
            e.check(prefix+f"-slsqp-{start_index}-gap", abs(ref["full"]["gap"]) <= C.TOL["slsqp_gap"],
                    float(ref["full"]["gap"]))
        if spec["label"] == "known_regression":
            known = dict(profile=asdict(old), value=result["value"])
        e.finish_case()
    return known


def grid_cases(e, oracle, known):
    for units in (1, 2, 4):
        row = e.case(f"grid-lower-{units}")
        p = finite.Profile(**{**known["profile"], "units": units})
        e.take("dp_calls")
        result = finite.solve(p)
        early, final = result["early_counts"], result["late_final_counts"]
        q = np.vstack((early, final-early[None, :]))/units
        replay = oracle.value(q, p)
        row.update(units=units, early=early, final=final, full_policy=q,
                   grid_value=result["value"], oracle_replay_value=replay,
                   root_values=result["root_values"], diagnostics=result["diagnostics"],
                   continuous_value=known["value"],
                   signed_continuous_minus_grid=known["value"]-result["value"],
                   scope="Finite grid is a lower-bound comparison, never continuous ground truth.")
        e.check(f"grid-{units}-replay", abs(replay-result["value"]) <= C.TOL["value"],
                replay-result["value"])
        e.check(f"grid-{units}-below-continuous", result["value"] <= known["value"]+C.TOL["grid"],
                known["value"]-result["value"])
        e.finish_case()
