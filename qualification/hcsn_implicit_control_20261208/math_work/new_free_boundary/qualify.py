"""Qualification of the declared continuous-time endogenous reset QVI."""
from dataclasses import asdict, replace
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time

import numpy as np

from model import Contract, Solution
import oracle


HERE = Path(__file__).resolve().parent


def convert(v):
    if isinstance(v, np.ndarray):
        return v.tolist()
    if isinstance(v, (np.floating, np.integer)):
        return v.item()
    if isinstance(v, dict):
        return {k: convert(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [convert(x) for x in v]
    return v


def qualify():
    start = time.perf_counter()
    rows = []
    maxima = {"qvi_residual": 0., "reset_condition": 0., "smooth_fit": 0.,
              "continuous_oracle": 0., "boundary_derivative": 0.,
              "value_envelope_derivative": 0., "cost_compilation": 0.,
              "competitor_excess": 0.}
    for drift, sigma, r, c, pair in product((-.3, .2), (.35, .8), (.2, .7), (.08, .5), ((.5, 0.), (.5, .15), (-3., .5))):
        a, delay = pair
        p = Contract(drift=drift, volatility=sigma, discount=r, reward_slope=1.3,
                     reset_cost=c, reset_level=a, delay=delay)
        s = Solution(p)
        x = s.boundary+np.linspace(-1.5, 3., 101)
        fields = s.evaluate(x)
        qvi = np.maximum(fields["qvi_continuation_residual"], fields["qvi_intervention_residual"])
        qvi_error = float(np.max(np.abs(qvi)))
        reset_error = abs(s.intervention_value-(-c+s.refractory_value(delay)))
        fit = float(abs(s.evaluate(s.boundary)["value_state_derivative"]))
        assert qvi_error <= 3e-10 and reset_error <= 3e-10 and fit <= 3e-10
        assert np.all(fields["continuation_advantage"] >= -1e-12)
        assert np.all(fields["qvi_continuation_residual"][x <= s.boundary] < 0)
        maxima["qvi_residual"] = max(maxima["qvi_residual"], qvi_error)
        maxima["reset_condition"] = max(maxima["reset_condition"], float(reset_error))
        maxima["smooth_fit"] = max(maxima["smooth_fit"], fit)
        process_checks = []
        for gap in (.15, .65, 1.4):
            state = s.boundary+gap
            expected = s.evaluate(state)
            actual = oracle.threshold_value(state, s.boundary, p)
            error = max(abs(float(expected["value"])-actual["value"]),
                        abs(float(expected["discounted_events"])-actual["discounted_events"]))
            assert error <= 5e-8
            maxima["continuous_oracle"] = max(maxima["continuous_oracle"], error)
            process_checks.append({"state": state, "closed_value": float(expected["value"]),
                                   "closed_events": float(expected["discounted_events"]),
                                   "oracle": actual, "max_error": error})
        competitors = []
        optimum_from_reset = float(s.evaluate(a)["value"])
        for offset in (-.4, -.1, .15):
            candidate = s.boundary+offset
            if delay == 0 and candidate >= a:
                candidate = a-.01
            competitor = oracle.threshold_value(a, candidate, p)["value"]
            excess = competitor-optimum_from_reset
            assert excess <= 3e-8
            maxima["competitor_excess"] = max(maxima["competitor_excess"], excess)
            competitors.append({"boundary": candidate, "value_at_reset": competitor, "excess": excess})

        sensitivity_checks = []
        probe_state = max(a, s.boundary)+.4
        probe = s.evaluate(probe_state)
        for name, analytic_boundary, analytic_value in (
            ("reset_cost", s.boundary_cost_derivative, float(probe["value_cost_derivative"])),
            ("reward_slope", s.boundary_reward_slope_derivative, float(probe["value_reward_slope_derivative"])),
            ("reset_level", s.boundary_reset_level_derivative, None),
        ):
            for factor in (1e-4, 3e-5):
                h = factor*max(.1, abs(getattr(p, name)))
                plus = Solution(replace(p, **{name: getattr(p, name)+h}))
                minus = Solution(replace(p, **{name: getattr(p, name)-h}))
                bd = (plus.boundary-minus.boundary)/(2*h)
                b_error = abs(bd-analytic_boundary)
                assert b_error <= 3e-5
                maxima["boundary_derivative"] = max(maxima["boundary_derivative"], b_error)
                v_error, vd = None, None
                if analytic_value is not None:
                    vd = float((plus.evaluate(probe_state)["value"]-minus.evaluate(probe_state)["value"])/(2*h))
                    v_error = abs(vd-analytic_value)
                    assert v_error <= 3e-5
                    maxima["value_envelope_derivative"] = max(maxima["value_envelope_derivative"], v_error)
                sensitivity_checks.append({"parameter": name, "step": h,
                                           "analytic_boundary_derivative": analytic_boundary,
                                           "fd_boundary_derivative": bd, "boundary_error": b_error,
                                           "analytic_value_derivative": analytic_value,
                                           "fd_value_derivative": vd, "value_error": v_error})
        compiled_cost = s.cost_for_boundary(s.boundary)
        compile_error = abs(compiled_cost-c)
        assert compile_error <= 3e-10
        maxima["cost_compilation"] = max(maxima["cost_compilation"], compile_error)
        rows.append({"contract": asdict(p), "regime": s.regime, "boundary": s.boundary,
                     "gap": s.gap, "branch_test": s.branch_test,
                     "renewal_denominator": s.renewal_denominator,
                     "intervention_value": s.intervention_value,
                     "qvi_error": qvi_error, "reset_error": reset_error,
                     "process_checks": process_checks, "competitor_checks": competitors,
                     "sensitivity_checks": sensitivity_checks,
                     "compiled_cost": compiled_cost, "cost_error": compile_error})

    # Two branches meet at b=a and match their first parameter derivatives.
    p = Contract(reset_level=-2., delay=.5)
    seed = Solution(p)
    critical = -seed.one_minus_wait_discount*p.reward_slope/p.discount*(p.reset_level+seed.offset)
    assert critical > 0
    junctions = []
    for relative in (-1e-6, 0., 1e-6):
        s = Solution(replace(p, reset_cost=critical*(1+relative)))
        junctions.append({"relative_cost_offset": relative, "regime": s.regime,
                          "boundary": s.boundary, "gap": s.gap,
                          "boundary_cost_derivative": s.boundary_cost_derivative,
                          "boundary_reset_level_derivative": s.boundary_reset_level_derivative})
    assert abs(junctions[1]["boundary"]-p.reset_level) <= 1e-12
    assert abs(junctions[0]["boundary_cost_derivative"]-junctions[2]["boundary_cost_derivative"]) < 1e-3

    # Near zero cost at zero delay, smooth fit does not bound boundary gradients.
    conditioning = []
    for cost in (1e-2, 1e-6, 1e-10, 1e-14):
        p = Contract(delay=0., reset_cost=cost)
        s = Solution(p)
        asymptotic_gap = np.sqrt(2*p.discount*cost/(p.reward_slope*s.kappa))
        conditioning.append({"cost": cost, "gap": s.gap, "asymptotic_gap": asymptotic_gap,
                             "relative_asymptotic_error": abs(s.gap/asymptotic_gap-1),
                             "boundary_cost_derivative": s.boundary_cost_derivative,
                             "renewal_denominator": s.renewal_denominator})
    assert conditioning[-1]["relative_asymptotic_error"] < 1e-6
    assert abs(conditioning[-1]["boundary_cost_derivative"]) > 1e6

    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (HERE/"model.py", HERE/"oracle.py", HERE/"qualify.py", HERE/"PROTOCOL.md")}
    return {"schema": "hcsn.endogenous-reset-qvi.v1", "status": "PASS",
            "model_scope": "Continuous Brownian active state, linear reward, fixed physical reset, deterministic refractory delay",
            "environment": {"python": platform.python_version(), "numpy": np.__version__},
            "source_hashes": hashes,
            "summary": {"primary_contracts": len(rows),
                        "positive_gap_contracts": sum(r["regime"] == "positive_reset_gap" for r in rows),
                        "release_into_stopping_contracts": sum(r["regime"] == "release_into_stopping_region" for r in rows),
                        "continuous_oracle_states": sum(len(r["process_checks"]) for r in rows),
                        "sensitivity_checks": sum(len(r["sensitivity_checks"]) for r in rows),
                        "competitor_policies": sum(len(r["competitor_checks"]) for r in rows),
                        "maximum_errors": maxima, "elapsed_seconds": time.perf_counter()-start},
            "contracts": rows, "branch_junction": junctions, "small_cost_conditioning": conditioning}


if __name__ == "__main__":
    target = HERE/"RESULTS.json"
    if target.exists():
        raise SystemExit("Refusing to overwrite RESULTS.json")
    result = convert(qualify())
    target.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result["summary"], indent=2))
