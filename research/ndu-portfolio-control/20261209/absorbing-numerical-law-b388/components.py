"""Exact finite mathematical qualification, zero neural or optimizer work."""

from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json

import failure_law as law
from proper_kernel import Interval
from positive_rr import Profile as RRProfile, harmonic, capped_mean


class Dual:
    def __init__(self, value, derivative=0):
        self.value, self.derivative = F(value), F(derivative)

    @staticmethod
    def lift(other):
        return other if isinstance(other, Dual) else Dual(other)

    def __add__(self, other):
        other = self.lift(other)
        return Dual(self.value + other.value, self.derivative + other.derivative)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, -self.derivative)

    def __sub__(self, other):
        return self + (-self.lift(other))

    def __rsub__(self, other):
        return self.lift(other) - self

    def __mul__(self, other):
        other = self.lift(other)
        return Dual(self.value * other.value, self.derivative * other.value + self.value * other.derivative)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.lift(other)
        return Dual(self.value / other.value,
                    (self.derivative * other.value - self.value * other.derivative) / other.value ** 2)

    def __rtruediv__(self, other):
        return self.lift(other) / self


SITES = ("encode", "core1", "core2", "core3", "terminal", "core.numeric.checked_domain")
PROFILE = law.Profile(2, 2, 2,
                      law.digest({"allowed_sites": list(SITES), "codes": list(law.REGISTERED_CODES)}),
                      law.digest({"pure_finite_atoms_only": True, "all_work_before_fuel_charge_forbidden": True}))
MODEL, PUBLIC = "1" * 64, "2" * 64
FAILURE = law.Failure("numeric_domain_rejection", "core.numeric.checked_domain", "core1", 1,
                      1, 2, MODEL, PUBLIC, law.digest(PROFILE.specification()))
BOTTOM = law.Outcome("numerical_failure", failure=FAILURE)
GOOD, BAD = law.Outcome("normal", observation="good_atom"), law.Outcome("normal", observation="other_atom")


def native_identity(left, right):
    return Interval.point(int(left == right))


def scalar(interval):
    assert interval.lower == interval.upper
    return interval.lower


def expect_exception(exception, callback):
    try:
        callback()
    except exception:
        return
    raise AssertionError("Expected " + exception.__name__)


def path_api():
    rows = []
    expected_order = ("encode", "core1", "core2", "core3", "terminal")

    def run(fail_at=None, unregistered=False, unknown_code=False, untyped=False, fuel_exhaustion=False):
        called = []
        def maybe(name, fuel):
            called.append(name)
            fuel.spend()
            if name == fail_at:
                if fuel_exhaustion:
                    fuel.spend()
                    fuel.spend()
                if untyped:
                    raise ArithmeticError("An unreviewed programming/numerical exception")
                raise law.NumericalRejection("unregistered_code" if unknown_code else "numeric_domain_rejection",
                                             "unregistered_site" if unregistered else name)
        def encode(public, streams, fuel):
            maybe("encode", fuel)
            return {"clock": 0, "public": public, "stream": streams}
        def core(state, clock, streams, fuel):
            maybe("core" + str(clock), fuel)
            assert state["clock"] == clock - 1
            return {**state, "clock": clock}
        def terminal(state, streams, fuel):
            maybe("terminal", fuel)
            assert state["clock"] == 3
            return "pure_finite_normal_atom_not_media"
        value = law.execute(PROFILE, MODEL, PUBLIC, "fixed_public_atom", "finite_stream_atom",
                            encode, core, terminal, SITES)
        return value, called

    for failure_site in (None,) + expected_order:
        result, called = run(failure_site)
        stop = len(expected_order) if failure_site is None else expected_order.index(failure_site) + 1
        assert result.final_logical_clock == 3
        assert tuple(called) == result.primitive_attempts == expected_order[:stop]
        assert result.actual_primitive_fuel == stop
        synthetic_receipts = []
        def write_normal(value):
            synthetic_receipts.append(("normal", value))
            return {"status": "delivered", "media_files": 4, "SYNTHETIC_COMPONENT_RECEIPT": True}
        def write_failure(value):
            synthetic_receipts.append(("failure", value))
            return {"status": "numerical_failure_reported", "media_files": 0, "SYNTHETIC_COMPONENT_RECEIPT": True}
        receipt = law.persist(result, write_normal, write_failure)
        if failure_site is not None:
            assert result.outcome.kind == "numerical_failure" and result.outcome.observation is None
            assert len(synthetic_receipts) == 1 and synthetic_receipts[0][0] == "failure"
            assert receipt["media_files"] == 0
            clock = result.outcome.failure.logical_clock
            identities = [row["clock"] for row in result.trace if row["primitive"] == "absorbed_identity"]
            assert identities == list(range(clock + 1, 4))
        else:
            assert result.outcome.kind == "normal" and receipt["media_files"] == 4
        rows.append({"failure_site": failure_site, "primitive_attempts": list(called),
                     "logical_clock": result.final_logical_clock,
                     "primitive_fuel": result.actual_primitive_fuel,
                     "outcome": result.outcome.kind, "synthetic_receipt_media_count": receipt["media_files"]})

    exhausted, called = run("core1", fuel_exhaustion=True)
    assert exhausted.outcome.failure.code == "algorithmic_fuel_exhausted"
    assert exhausted.outcome.failure.fuel_used == exhausted.outcome.failure.fuel_maximum == 2
    assert called == ["encode", "core1"]
    expect_exception(ValueError, lambda: run("core1", unregistered=True))
    expect_exception(ValueError, lambda: run("core1", unknown_code=True))
    expect_exception(ArithmeticError, lambda: run("core1", untyped=True))
    normal, _ = run()
    failed, _ = run("core1")
    def bad_io(_):
        raise OSError("A synthetic failed write, never a generator outcome")
    expect_exception(OSError, lambda: law.persist(normal, bad_io, bad_io))
    expect_exception(OSError, lambda: law.persist(failed, bad_io, bad_io))
    expect_exception(ValueError, lambda: law.persist(failed, bad_io,
                                                    lambda _: {"status": "delivered", "media_files": 4}))
    incomplete_sites = SITES[1:]
    incomplete_profile = law.Profile(2, 2, 2,
        law.digest({"allowed_sites": list(incomplete_sites), "codes": list(law.REGISTERED_CODES)}),
        PROFILE.primitive_contract_sha256)
    attempted = []
    def must_not_execute(*arguments):
        attempted.append(True)
        raise AssertionError("A missing fuel registry was checked only after execution")
    expect_exception(ValueError, lambda: law.execute(incomplete_profile, MODEL, PUBLIC, "public", "streams",
        must_not_execute, must_not_execute, must_not_execute, incomplete_sites))
    assert not attempted
    return {"normal_and_each_registered_phase": rows, "fuel_exhaustion_is_tagged": True,
            "six_non_numeric_or_false_receipt_cases_abort": True,
            "missing_builtin_fuel_site_aborts_before_any_primitive": True,
            "synthetic_finite_atoms_only": True, "files_or_dummy_media_created": 0}


def kernel_and_risk():
    assert scalar(law.extended_kernel(BOTTOM, BOTTOM, native_identity)) == 1
    assert scalar(law.extended_kernel(BOTTOM, GOOD, native_identity)) == 0
    assert scalar(law.extended_kernel(GOOD, BOTTOM, native_identity)) == 0
    assert scalar(law.terminal_inverse(BOTTOM, (GOOD,), (F(1),), native_identity)) == 1
    assert scalar(law.terminal_inverse(GOOD, (GOOD,), (F(1),), native_identity)) == F(1, 2)

    # Explicit nontrivial native 2x2 Gram block; the failure coordinate is orthogonal.
    gram = ((F(1), F(1, 2), F(0)), (F(1, 2), F(1), F(0)), (F(0), F(0), F(1)))
    checked = 0
    for vector in product(range(-3, 4), repeat=3):
        quadratic = sum(F(vector[i]) * vector[j] * gram[i][j] for i in range(3) for j in range(3))
        decomposition = F(1, 2) * (vector[0] + vector[1]) ** 2 + F(1, 2) * (vector[0] ** 2 + vector[1] ** 2) + vector[2] ** 2
        assert quadratic == decomposition >= 0
        checked += 1
    grid = []
    for good_n in range(9):
        for bad_n in range(9 - good_n):
            failure_n = 8 - good_n - bad_n
            masses = (F(good_n, 8), F(bad_n, 8), F(failure_n, 8))
            nonzero = [(outcome, mass) for outcome, mass in zip((GOOD, BAD, BOTTOM), masses, strict=True) if mass]
            value, _ = law.known_tagged_law_risk(tuple(y for y, _ in nonzero), tuple(p for _, p in nonzero),
                                               (GOOD,), (F(1),), native_identity)
            expected = (masses[0] - 1) ** 2 + masses[1] ** 2 + masses[2] ** 2
            assert scalar(value) == expected >= masses[2] ** 2
            grid.append(expected)

    # Risk can improve when some already-wrong normal output is replaced by failure.
    pure_wrong, _ = law.known_tagged_law_risk((BAD,), (F(1),), (GOOD,), (F(1),), native_identity)
    mixed_wrong, _ = law.known_tagged_law_risk((BAD, BOTTOM), (F(1, 2), F(1, 2)),
                                             (GOOD,), (F(1),), native_identity)
    assert scalar(pure_wrong) == 2 and scalar(mixed_wrong) == F(3, 2)
    targets = tuple(law.Outcome("normal", observation="target_" + str(j)) for j in range(4))
    lower, _ = law.tagged_four_particle_risk(targets, targets, (F(1, 4),) * 4, native_identity)
    upper, _ = law.tagged_four_particle_risk((BOTTOM,) * 4, (GOOD,), (F(1),), native_identity)
    assert scalar(lower) == F(-1, 4) and scalar(upper) == 2
    expect_exception(ValueError, lambda: law.terminal_inverse(GOOD, (BOTTOM,), (F(1),), native_identity))
    return {"explicit_Gram_quadratic_forms": checked, "exact_probability_grid_laws": len(grid),
            "risk_ge_squared_failure_probability": True,
            "risk_not_monotone_in_failure_probability": {"all_wrong_normal": "2", "half_same_wrong_half_failure": "3/2"},
            "terminal_failure_inverse": "1", "U4_lower_attained": "-1/4", "U4_upper_attained_by_failure": "2"}


def recursive_and_rr():
    hazards = (F(1, 4), F(1, 3), F(1, 5))
    good_given_success = F(2, 3)
    M = tuple(law.absorbed_inverse(PROFILE, t) for t in range(4))
    assert M == (F(16, 19), F(8, 9), F(16, 17), F(1))
    alive = F(1)
    for p in hazards:
        alive *= 1 - p
    fail = 1 - alive
    masses = (alive * good_given_success, alive * (1 - good_given_success), fail)
    assert masses == (F(4, 15), F(2, 15), F(3, 5))
    true = good_given_success / 2 + 1 - good_given_success
    incorrect_identity = true
    values = [None] * 4
    values[3] = true
    for t in range(2, -1, -1):
        true = harmonic(hazards[t] * M[t + 1] + (1 - hazards[t]) * true, F(1, 16), F(1))
        incorrect_identity = harmonic(hazards[t] + (1 - hazards[t]) * incorrect_identity, F(1, 16), F(1))
        values[t] = true
    assert incorrect_identity > true
    # Same final law, different information timing: reveal terminal reward now vs at the last clock.
    good_m = masses[0]
    late = 1 - good_m / 2
    for _ in range(3):
        late = harmonic(late, F(1, 16), F(1))
    good_cont, bad_cont = F(1, 2), F(1)
    for _ in range(2):
        good_cont, bad_cont = harmonic(good_cont, F(1, 16), F(1)), harmonic(bad_cont, F(1, 16), F(1))
    early = harmonic(good_m * good_cont + (1 - good_m) * bad_cont, F(1, 16), F(1))
    assert early != late

    population_risk, _ = law.known_tagged_law_risk((GOOD, BAD, BOTTOM), masses, (GOOD,), (F(1),), native_identity)
    expected_u4, worlds = F(0), 0
    for indices in product(range(3), repeat=4):
        probability = F(1)
        for j in indices:
            probability *= masses[j]
        value, receipt = law.tagged_four_particle_risk(tuple((GOOD, BAD, BOTTOM)[j] for j in indices),
                                                       (GOOD,), (F(1),), native_identity)
        assert receipt["normal_outcomes"] + receipt["failure_outcomes"] == 4
        expected_u4 += probability * scalar(value)
        worlds += 1
    assert expected_u4 == scalar(population_risk) == F(206, 225)

    cap_rows = []
    for cap in (0, 1, 2):
        rr = RRProfile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), cap)
        # k denotes normalized value 1-2**(-k); None denotes normalized value 1.
        distribution = {1: good_given_success, None: 1 - good_given_success}
        analytic = F(2, 3)
        support_counts = [len(distribution)]
        for t in range(2, -1, -1):
            children = defaultdict(F)
            for k, p in distribution.items():
                children[k] += (1 - hazards[t]) * p
            children[None] += hazards[t]
            assert sum(children.values()) == 1
            combined = defaultdict(F)
            for count, probability_n in rr.child_count_law(t):
                for combination in product(tuple(children), repeat=count):
                    probability = probability_n
                    for k in combination:
                        probability *= children[k]
                    key = None if None in combination else sum(combination)
                    combined[key] += probability
            distribution = dict(combined)
            analytic = capped_mean(hazards[t] * M[t + 1] + (1 - hazards[t]) * analytic, rr, t)
            direct = M[t] * sum(p * (1 if k is None else 1 - F(1, 2) ** k) for k, p in distribution.items())
            assert direct == analytic and sum(distribution.values()) == 1
            assert all(F(1, 2) <= (1 if k is None else 1 - F(1, 2) ** k) <= 1 for k in distribution)
            support_counts.append(len(distribution))
        bound = F(rr.bounds()["root_bias_bound"])
        assert 0 <= true - analytic <= bound
        cap_rows.append({"cap": cap, "support_sizes_terminal_to_root": support_counts,
                         "exact_capped_expectation": str(analytic), "population_minus_capped": str(true - analytic),
                         "registered_bias_upper": str(bound), "all_absorbed_root": str(M[0])})
    rr4 = RRProfile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), 4)
    return {"hazards": list(map(str, hazards)), "complete_output_masses_good_other_failure": list(map(str, masses)),
            "failure_continuation_by_clock": list(map(str, M)), "recursive_inverse_values": list(map(str, values)),
            "incorrect_remaining_identity_value": str(incorrect_identity),
            "same_terminal_marginal_different_information": {"early": str(early), "late": str(late)},
            "tagged_U4_worlds": worlds, "exact_population_risk": str(expected_u4),
            "capped_RR_distribution_checks": cap_rows, "L4_inherited_bias": rr4.bounds()["root_bias_bound"],
            "L4_original_no_absorption_cost_upper": rr4.expected_cost()}


def moving_boundary_and_gate():
    derivatives = []
    for theta in (F(1, 4), F(1, 2), F(3, 4)):
        parameter = Dual(theta, 1)
        expected_g = (1 - parameter) / 2 + parameter
        failure_score, success_score = 1 / theta, -1 / (1 - theta)
        full_discrete_score = theta * failure_score + (1 - theta) * F(1, 2) * success_score
        assert expected_g.derivative == full_discrete_score == F(1, 2)
        assert 0 != expected_g.derivative  # Old normal-only/pathwise-zero expression misses the boundary.
        continuation = (1 - parameter) * F(8, 17) + parameter * F(8, 9)
        root = continuation / (1 + continuation / 16)
        expected_derivative = (F(8, 9) - F(8, 17)) / (1 + continuation.value / 16) ** 2
        assert root.derivative == expected_derivative > 0
        derivatives.append({"theta": str(theta), "terminal_mean": str(expected_g.value),
                            "correct_terminal_derivative": str(expected_g.derivative),
                            "old_a_e_pathwise_or_unchanged_normal_score": "0",
                            "whole_discrete_failure_event_score": str(full_discrete_score),
                            "three_clock_inverse": str(root.value), "three_clock_derivative": str(root.derivative)})

    grid = tuple(F(2 * j + 1, 16) for j in range(8))
    def finite_seed_mean(theta):
        return sum(F(1) if u < theta else F(1, 2) for u in grid) / 8
    theta, step = F(2, 5), F(1, 100)
    finite_derivative = (finite_seed_mean(theta + step) - finite_seed_mean(theta - step)) / (2 * step)
    boundary = F(7, 16)
    jump = finite_seed_mean(boundary + F(1, 1000)) - finite_seed_mean(boundary - F(1, 1000))
    assert finite_derivative == 0 and jump == F(1, 16)

    old_theta, new_theta = F(1, 4), F(3, 4)
    old_risk, _ = law.known_tagged_law_risk((GOOD, BOTTOM), (1 - old_theta, old_theta),
                                          (GOOD,), (F(1),), native_identity)
    new_risk, _ = law.known_tagged_law_risk((GOOD, BOTTOM), (1 - new_theta, new_theta),
                                          (GOOD,), (F(1),), native_identity)
    assert scalar(old_risk) == F(1, 8) and scalar(new_risk) == F(9, 8)

    # At the genuine failure-law risk null R=rho=1/2, the legal capital factor has mean 1.
    theta, rho, lam = F(1, 2), F(1, 2), F(2, 3)
    factors, mean_factor = defaultdict(F), F(0)
    for bits in product((0, 1), repeat=4):
        probability = F(1, 16)
        value, _ = law.tagged_four_particle_risk(tuple(BOTTOM if b else GOOD for b in bits),
                                                (GOOD,), (F(1),), native_identity)
        factor = 1 - lam * (scalar(value) - rho)
        assert factor >= 0
        factors[factor] += probability
        mean_factor += probability * factor
        capital, S = 1234567890123456789, 2 ** 64
        lower_capital = capital * factor.numerator // factor.denominator
        assert F(lower_capital, S) <= F(capital, S) * factor
    assert mean_factor == 1
    return {"moving_boundary_cases": derivatives,
            "finite_seed_actual_law": {"points": list(map(str, grid)), "local_difference_derivative": str(finite_derivative),
                                        "jump_at_7_over_16": str(jump), "continuous_ideal_derivative_is_different": "1/2"},
            "biased_proposer_failure_increase": {"old_failure": str(old_theta), "new_failure": str(new_theta),
                                                 "old_risk": str(scalar(old_risk)), "new_risk": str(scalar(new_risk))},
            "tagged_risk_null_capital_factor_mass": {str(k): str(v) for k, v in sorted(factors.items())},
            "exact_expected_factor": str(mean_factor), "downward_integer_capital_checked": True,
            "proposer_gradient_not_used_in_factor_identity": True}


def main():
    result = {"schema": "hepta.numerical-absorbing-law.exact-components.v1", "status": "passed",
              "neural_paths": 0, "optimizer_updates": 0, "real_media_files_created": 0,
              "path_interface": path_api(), "kernel_and_risk": kernel_and_risk(),
              "recursive_clock_and_RR": recursive_and_rr(), "gradient_and_gate": moving_boundary_and_gate(),
              "does_not_qualify_real_neural_totality": True}
    directory = Path(__file__).resolve().parent
    result["source_sha256"] = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                                for name in ("failure_law.py", "positive_rr.py", "proper_kernel.py", "components.py")}
    (directory / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "neural_paths": 0, "optimizer_updates": 0,
                      "exact_U4_worlds": result["recursive_clock_and_RR"]["tagged_U4_worlds"],
                      "source_sha256": result["source_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
