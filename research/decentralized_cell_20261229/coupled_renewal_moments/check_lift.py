"""Independent fixed qualification of the phase-coupled 30-state moment lift."""
from pathlib import Path
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
import os
import platform
import sys
import time

sys.dont_write_bytecode = True
import numpy as np
import scipy
import sympy
from threadpoolctl import threadpool_info
import lift
from reference import single_lift, moment_risk
from reference_count import count_law, payoff_moments
from independent_review.check_generator import check_generator

ROOT = Path(__file__).resolve().parent
PINS = {
    "lift.py": "361641fab7c099f33f33a6cf501452c84363ecc6a2af4a519fd78089c2598325",
    "THEORY_ZH.md": "cd6b232f3df5b5e34c305f4d9f4d132aebff982f3c99b24b134c1378955009df",
    "PROTOCOL_ZH.md": "edd72bf3ae2c8cc58c2b40a18c421b881210c43af87fb24f89e2b5cc9d60f3bb",
    "reference/single_lift.py": "809b9c823a1bc15baf4eccd29a1b203392557ab512864f1714ec0495337c5a3a",
    "reference/moment_risk.py": "a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec",
}
WEIGHTS = (.3, .7)
ETAS = ((.02, .2), (.5, 1.))
TIMES = (0., 1e-10, .5, 4., 16.)
INITIALS = {
    "independent": (.18, .12, .42, .28),
    "correlated": (.5, 0., 0., .5),
    "anticorrelated": (0., .5, .5, 0.),
}
TABLES = {
    "independent": np.array([[.4, .8] for phase in range(4)]),
    "exciting": np.array([[.1+.8*bool(phase & 2), .1+.8*bool(phase & 1)] for phase in range(4)]),
    "inhibitory": np.array([[.9-.8*bool(phase & 2), .9-.8*bool(phase & 1)] for phase in range(4)]),
    "one_way": np.array([[.2, .1+.8*bool(phase & 1)] for phase in range(4)]),
}


def record(result, name, passed, **details):
    result["checks"].append(dict(name=name, passed=bool(passed), **details))
    if not passed:
        raise AssertionError(name)


def core_and_generator_checks(result):
    symbolic = check_generator(lift)
    record(result, "independent-generator-identities", symbolic["all_passed"], **symbolic)
    conservation = np.zeros(30)
    for cell in range(2):
        for block in (lift.G.index((cell, cell)), 3+lift.T.index((cell, cell))):
            conservation[4*block:4*(block+1)] = WEIGHTS[cell]
    conservation[28] = 1.
    for name, table in TABLES.items():
        for eta in ETAS:
            generator = lift.generator(table, np.asarray(eta), WEIGHTS)
            off = generator.copy(); np.fill_diagonal(off, 0.)
            residual = float(np.max(np.abs(conservation @ generator)))
            record(result, "metzler-and-conservation", np.min(off) >= 0. and residual < 2e-15,
                   table=name, eta=eta, minimum_off_diagonal=float(np.min(off)),
                   maximum_conservation_residual=residual)


def grid_checks(result):
    driver = moment_risk.Driver()
    tolerance = 2e-12
    for table_name, hazards in TABLES.items():
        for initial_name, initial in INITIALS.items():
            for duration in TIMES:
                reference_id = f"{table_name}:{initial_name}:{duration:g}"
                law = count_law([(duration, hazards)], initial, cap=8)
                result["count_laws"][reference_id] = dict(cap=8, state_count=324,
                    state_index="((n0*9+n1)*4)+phase; phase bit i is ready_i",
                    duration=duration, hazards=hazards.tolist(), initial=initial,
                    probability=law["probability"].tolist(), diagnostics=law["diagnostics"],
                    cap_preserves_phase_jumps=True, probability_renormalized=False)
                for eta in ETAS:
                    actual = lift.moment_lift([(duration, hazards)], eta, WEIGHTS, initial)
                    capped = payoff_moments(law, eta, WEIGHTS)
                    utility = single_lift.bounded_utility(actual, driver, moment_risk.from_moments)
                    cap_utility = single_lift.bounded_utility(capped, driver, moment_risk.from_moments)
                    epsilon = capped["tail_bound"]
                    mean_gap = actual["mean"] - capped["mean"]
                    second_gap = actual["second_moment"] - capped["second_moment"]
                    variance_gap = actual["variance"] - capped["variance"]
                    value_gap = utility["value"] - cap_utility["value"]
                    mathematical_bound = driver.inverse_lipschitz * (1.+driver.beta) * epsilon
                    residual_budget = driver.inverse_lipschitz * (
                        utility["implicit_residual"]+cap_utility["implicit_residual"])
                    conditions = dict(mean_order=mean_gap >= -tolerance,
                        mean_tail=mean_gap <= epsilon+tolerance,
                        second_order=second_gap >= -tolerance,
                        second_tail=second_gap <= 2.*epsilon+tolerance,
                        variance_tail=abs(variance_gap) <= 4.*epsilon+tolerance,
                        utility_order=value_gap >= -residual_budget-tolerance,
                        utility_tail=value_gap <= mathematical_bound+residual_budget+tolerance)
                    record(result, "coupled-cap-tail-ndu", all(conditions.values()),
                           table=table_name, initial_name=initial_name, duration=duration, eta=eta,
                           reference_id=reference_id, lifted=actual, capped=capped,
                           utility=utility, capped_utility=cap_utility,
                           mean_gap=mean_gap, second_gap=second_gap, variance_gap=variance_gap,
                           utility_gap=value_gap, conditions=conditions,
                           mathematical_utility_tail_bound=mathematical_bound,
                           numerical_solver_residual_budget=residual_budget,
                           numerical_comparison_tolerance=tolerance)
    assert len(result["count_laws"]) == 60


def independent_product_checks(result):
    initial = INITIALS["independent"]
    for duration in TIMES:
        for eta in ETAS:
            pair = lift.moment_lift([(duration, TABLES["independent"])], eta, WEIGHTS, initial)
            singles = [single_lift.moment_lift([single_lift.Segment(duration, h)], e, ready)
                       for h, e, ready in zip((.4, .8), eta, (.4, .7))]
            mean = sum(weight * item["mean"] for weight, item in zip(WEIGHTS, singles))
            variance = sum(weight**2 * item["variance"] for weight, item in zip(WEIGHTS, singles))
            cross = singles[0]["pgf_q"] * singles[1]["pgf_q"]
            errors = dict(mean=abs(pair["mean"]-mean), variance=abs(pair["variance"]-variance),
                          cross_pgf=abs(pair["cross_pgf"]-cross))
            record(result, "independent-product-reduction", max(errors.values()) < 2e-12,
                   duration=duration, eta=eta, absolute_errors=errors,
                   coupled=pair, independent_singles=singles,
                   tolerance=2e-12, independence_is_special_case=True)


def structural_counterexamples(result):
    exact_rate = Fraction(1, 2) * Fraction(9, 10)
    independent_product = Fraction(1, 2) * Fraction(1, 2)
    initial = INITIALS["correlated"]
    eta = np.asarray((.5, 1.))
    state = np.zeros(30)
    for block in range(3): state[4*block:4*(block+1)] = initial
    actual = float((lift.generator(TABLES["exciting"], eta, WEIGHTS) @ state)[28])
    expected = float(exact_rate) * float(np.dot(WEIGHTS, -np.expm1(-eta)))
    record(result, "correlated-hazard-independent-mean-counterexample",
           exact_rate == Fraction(9, 20) and independent_product == Fraction(1, 4)
           and abs(actual-expected) < 1e-15,
           exact_rate_per_cell=str(exact_rate), false_independent_product=str(independent_product),
           actual_mean_derivative=actual, expected_mean_derivative=expected)
    original = (Fraction(3, 8), Fraction(3, 8))
    capped = (Fraction(1, 4), Fraction(3, 8))
    original_variance = (original[0]-original[1])**2/4
    capped_variance = (capped[0]-capped[1])**2/4
    record(result, "component-clipping-can-increase-variance",
           original_variance == 0 and capped_variance == Fraction(1, 256),
           original_payoff=list(map(str, original)), capped_payoff=list(map(str, capped)),
           original_variance=str(original_variance), capped_variance=str(capped_variance),
           not_claimed_to_be_a_fixed_ctmc_time_slice=True)


def ordered_schedule_and_negative_control(result):
    schedule = [(1.25, TABLES["exciting"]), (.75, TABLES["inhibitory"])]
    eta, initial = (.5, 1.), INITIALS["correlated"]
    ordered = []
    for segments in (schedule, list(reversed(schedule))):
        actual = lift.moment_lift(segments, eta, WEIGHTS, initial)
        law = count_law(segments, initial, cap=8)
        capped = payoff_moments(law, eta, WEIGHTS)
        assert abs(actual["mean"]-capped["mean"]) <= capped["tail_bound"]+2e-12
        assert abs(actual["second_moment"]-capped["second_moment"]) <= 2*capped["tail_bound"]+2e-12
        ordered.append(dict(lifted=actual, capped=capped, probability=law["probability"].tolist()))
    difference = ordered[0]["lifted"]["mean"]-ordered[1]["lifted"]["mean"]
    record(result, "schedule-order-is-not-interchangeable", abs(difference) > 1e-8,
           forward=ordered[0], reverse=ordered[1], signed_mean_difference=difference)
    segments = [(4., TABLES["one_way"])]
    initial = (0., 0., 0., 1.)
    correct = count_law(segments, initial, cap=1)
    frozen = count_law(segments, initial, cap=1, freeze_at_cap=True)
    cm, fm = payoff_moments(correct, eta, WEIGHTS), payoff_moments(frozen, eta, WEIGHTS)
    distance = float(np.abs(correct["probability"]-frozen["probability"]).sum())
    mean_difference = cm["mean"]-fm["mean"]
    record(result, "negative-control-freezing-capped-phase-changes-law",
           distance > 1e-4 and abs(mean_difference) > 1e-6,
           cap=1, duration=4., hazards=TABLES["one_way"].tolist(), initial=initial,
           correct_moments=cm, frozen_moments=fm, probability_l1_distance=distance,
           signed_payoff_difference=mean_difference,
           correct_probability=correct["probability"].tolist(),
           frozen_probability=frozen["probability"].tolist(),
           cap_preserves_phase_jumps_in_actual_reference=True)


def decimal_small_time_check(result):
    with localcontext() as context:
        context.prec = 80
        duration = Decimal("1e-12")
        x = duration / 2
        eta = (Decimal("1e-12"), Decimal("2e-12"))
        ready = (Decimal(".4"), Decimal(".7"))
        weights = (Decimal(".3"), Decimal(".7"))
        singles = []
        for e, probability_ready in zip(eta, ready):
            mass, mean, second = (-x).exp(), Decimal(0), Decimal(0)
            for jumps in range(9):
                y_ready = 1-(-e*((jumps+1)//2)).exp()
                y_inactive = 1-(-e*(jumps//2)).exp()
                mean += mass*(probability_ready*y_ready+(1-probability_ready)*y_inactive)
                second += mass*(probability_ready*y_ready**2+(1-probability_ready)*y_inactive**2)
                mass *= x/Decimal(jumps+1)
            singles.append((mean, second))
        mean = sum(w*pair[0] for w, pair in zip(weights, singles))
        second = sum(w*w*pair[1] for w, pair in zip(weights, singles))
        second += 2*weights[0]*weights[1]*singles[0][0]*singles[1][0]
        variance = second-mean*mean
        omitted_mass = x**9/Decimal(math.factorial(9))/(1-x/10)
        actual = lift.moment_lift([(float(duration), np.full((4, 2), .5))],
                                  tuple(map(float, eta)), WEIGHTS, INITIALS["independent"])
        targets = dict(mean=mean, second_moment=second, variance=variance)
        relative = {name: float(abs(Decimal(str(actual[name]))-value)/abs(value))
                    for name, value in targets.items()}
        naive_mean = float(1.-np.dot(WEIGHTS, actual["marginal_pgf"]))
        record(result, "decimal-80-small-time-poisson-phase-reference",
               max(relative.values()) < 1e-10 and mean > 0 and second > 0,
               decimal_digits=80, poisson_terms=9, omitted_probability_bound_per_cell=str(omitted_mass),
               reference={name: str(value) for name, value in targets.items()},
               actual=actual, relative_errors=relative, relative_tolerance=1e-10,
               naive_one_minus_weighted_pgf=naive_mean,
               independent_constant_half_hazards=True)


def main():
    start = time.perf_counter()
    result = dict(schema="hepta.coupled-renewal-moment-qualification.v1", completed=False,
                  planned_grid_cases=120, checks=[], count_laws={},
                  independent_users=0, bp_calls=0, production_adoption=False,
                  numerical_tolerances_are_not_certified_roundoff_bounds=True,
                  environment=dict(python=platform.python_version(), numpy=np.__version__,
                                   scipy=scipy.__version__, sympy=sympy.__version__,
                                   OPENBLAS_NUM_THREADS=os.getenv("OPENBLAS_NUM_THREADS"),
                                   OMP_NUM_THREADS=os.getenv("OMP_NUM_THREADS"),
                                   threadpools=threadpool_info()))
    try:
        frozen = json.loads((ROOT/"PRE_RUN_SOURCES.json").read_text())
        for path, digest in frozen.items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest() == digest, path
        for path, digest in PINS.items():
            assert frozen[path] == digest, path
        assert os.getenv("OPENBLAS_NUM_THREADS") == os.getenv("OMP_NUM_THREADS") == "2"
        assert all(pool["num_threads"] <= 2 for pool in threadpool_info())
        result["source_sha256"] = frozen
        core_and_generator_checks(result)
        grid_checks(result)
        independent_product_checks(result)
        structural_counterexamples(result)
        ordered_schedule_and_negative_control(result)
        decimal_small_time_check(result)
        result["completed"] = True
    except Exception as error:
        result["failure"] = dict(type=type(error).__name__, message=str(error))
    result["elapsed_seconds"] = time.perf_counter()-start
    result["checked"] = len(result["checks"])
    result["passed"] = sum(item["passed"] for item in result["checks"])
    result["grid_cases_checked"] = sum(item["name"] == "coupled-cap-tail-ndu" for item in result["checks"])
    result["all_checks_passed"] = result["completed"] and result["checked"] == result["passed"]
    with (ROOT/"RESULTS.json").open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False); handle.write("\n")
    print(json.dumps({key: result[key] for key in (
        "completed", "checked", "passed", "grid_cases_checked", "elapsed_seconds", "all_checks_passed")}
        | {"failure": result.get("failure")}))
    return 0 if result["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
