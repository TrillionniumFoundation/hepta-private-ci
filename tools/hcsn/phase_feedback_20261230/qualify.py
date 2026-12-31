"""Interval Hopf coefficients, R11 comparison and numerical periodic orbits.

Only the coefficient enclosures are interval inclusion bounds. ODE integrations,
shooting, Floquet multipliers and plots are numerical evidence, not validated
global cycle proofs. Run: python qualify.py
"""

import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path

import mpmath as mp
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import root_scalar

from model import FeedbackCell, HXFormula, THETA


HERE = Path(__file__).resolve().parent
KERNEL = HERE.parent / "calibrated_operator_r11_20261031/numerics/kernel.py"
KERNEL_BLOB = "509a4811d9f6ac9b96ef8933e82bd8ad6045f040"


class IntervalJet:
    """Order-three Taylor coefficients with outward interval arithmetic."""

    def __init__(self, value=0, coefficients=None):
        self.c = ([mp.iv.mpf(value)] + [mp.iv.mpf(0) for _ in range(3)]
                  if coefficients is None else coefficients)

    def coerce(self, value):
        return value if isinstance(value, IntervalJet) else IntervalJet(value)

    def __add__(self, other):
        other = self.coerce(other)
        return IntervalJet(coefficients=[a + b for a, b in zip(self.c, other.c)])

    __radd__ = __add__

    def __neg__(self):
        return IntervalJet(coefficients=[-a for a in self.c])

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        other = self.coerce(other)
        return IntervalJet(coefficients=[sum(self.c[k] * other.c[n - k] for k in range(n + 1))
                                         for n in range(4)])

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.coerce(other)
        if other.c[0].a <= 0 <= other.c[0].b:
            raise ValueError("Interval denominator contains zero")
        reciprocal = [1 / other.c[0]]
        for n in range(1, 4):
            reciprocal.append(-sum(other.c[k] * reciprocal[n - k] for k in range(1, n + 1)) / other.c[0])
        return self * IntervalJet(coefficients=reciprocal)

    def __rtruediv__(self, other):
        return self.coerce(other) / self


class IntervalOps:
    number = staticmethod(IntervalJet)

    @staticmethod
    def sqrt(x):
        if any(coefficient != 0 for coefficient in x.c[1:]):
            raise ValueError("Only constant square roots are needed here")
        return IntervalJet(coefficients=[mp.iv.sqrt(x.c[0])] + [mp.iv.mpf(0)] * 3)

    @staticmethod
    def exp(x):
        coefficients = [mp.iv.exp(x.c[0])]
        for n in range(1, 4):
            coefficients.append(sum(k * x.c[k] * coefficients[n - k] for k in range(1, n + 1)) / n)
        return IntervalJet(coefficients=coefficients)

    @staticmethod
    def cdf(x):
        v = x.c[0]
        if not abs(v).b < 6:
            raise ValueError("Normal-CDF series inclusion is restricted to |argument| < 6")
        # Integrate the Gaussian Maclaurin series. Its tail from N onward is
        # alternating and decreasing for |v| <= 6, because N > 6^2 / 2.
        # Thus the first omitted absolute term bounds the exact remainder.
        terms, total, term = 160, mp.iv.mpf(0), v
        for k in range(terms):
            total += term / (2 * k + 1)
            term *= -v * v / (2 * (k + 1))
        normalizer = mp.iv.sqrt(2 * mp.iv.pi)
        remainder = (mp.iv.mpf(6) ** (2 * terms + 1)
                     / (mp.iv.mpf(2) ** terms * math.factorial(terms) * (2 * terms + 1) * normalizer))
        cdf0 = mp.iv.mpf(".5") + total / normalizer + mp.iv.mpf([-1, 1]) * remainder
        density = mp.iv.exp(-v * v / 2) / normalizer
        delta = IntervalJet(coefficients=[mp.iv.mpf(0)] + x.c[1:])
        return (IntervalJet(cdf0) + IntervalJet(density) * delta
                - IntervalJet(v * density / 2) * delta * delta
                + IntervalJet((v * v - 1) * density / 6) * delta * delta * delta)


class MpOps:
    number = staticmethod(mp.mpf)
    sqrt = staticmethod(mp.sqrt)
    exp = staticmethod(mp.exp)
    cdf = staticmethod(lambda x: mp.erfc(-x / mp.sqrt(2)) / 2)


def hopf_coefficients():
    mp.iv.dps = 60
    formula = HXFormula(IntervalOps)
    x = IntervalJet(coefficients=[mp.iv.mpf(".3"), mp.iv.mpf(1), mp.iv.mpf(0), mp.iv.mpf(0)])
    call, risk, _ = formula.channels(x)
    q = risk - call
    width, T, omega2 = mp.iv.mpf(".08"), mp.iv.mpf(".1"), mp.iv.mpf(".09")
    q1 = -width * q.c[1]
    q2 = width * width * 2 * q.c[2]
    q3 = -width * width * width * 6 * q.c[3] + 2 * width * q.c[1]
    gain = (1 + T) / q1
    radial = (gain * q3 + T * (gain * q2) * (gain * q2) / omega2) / 16
    values = dict(q1=q1, q2=q2, q3=q3, hopf_gain=gain, radial_cubic=radial)
    bounds = dict(q1=(".18039", ".18040"), q2=(".06505", ".06506"),
                  q3=("-.34534", "-.34532"), hopf_gain=("6.097", "6.099"),
                  radial_cubic=("-.121", "-.120"))
    inclusion = {}
    for name, value in values.items():
        lower, upper = bounds[name]
        passed = bool(value.a > mp.iv.mpf(lower).b and value.b < mp.iv.mpf(upper).a)
        inclusion[name] = dict(enclosure=str(value), containing_rational_bounds=[lower, upper], passed=passed)
    recovery = mp.iv.mpf(".6") * formula.b.c[0]
    inclusion["stopping_margins_positive"] = bool((mp.iv.mpf("61.68") - recovery).a > 0
                                                    and (mp.iv.mpf("6.39") - mp.iv.mpf(".09") * recovery).a > 0)
    references = []
    for precision in (70, 100):
        with mp.workdps(precision):
            ref = HXFormula(MpOps)

            def feedback(z):
                call, risk, _ = ref.channels(mp.mpf(".3") - mp.mpf(".08") * mp.tanh(z))
                return risk - call
            derivatives = [mp.diff(feedback, 0, order) for order in (1, 2, 3)]
            g = mp.mpf("1.1") / derivatives[0]
            coefficient = (g * derivatives[2] + mp.mpf(".1") * (g * derivatives[1]) ** 2 / mp.mpf(".09")) / 16
            references.append(dict(dps=precision, q_derivatives=[mp.nstr(v, 45) for v in derivatives],
                                   gain=mp.nstr(g, 45), radial_cubic=mp.nstr(coefficient, 45)))
    return inclusion, references


def r11_comparison(cell):
    raw = KERNEL.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != KERNEL_BLOB:
        raise ValueError("Registered R11 source does not match the audited blob")
    spec = importlib.util.spec_from_file_location("phase_reference_r11", KERNEL)
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    errors = []
    derivative_errors = []
    for x in np.linspace(cell.center - cell.width, cell.center + cell.width, 33):
        values, jac = reference.evaluate(reference.BASE, x, coordinate="log_distance")
        b, equity, _, risk, _ = values
        call = equity / (equity + b)
        actual_call, actual_risk, actual_equity = cell.financial.channels(x)
        errors.append(np.max(np.abs([cell.financial.b - b, actual_call - call,
                                     actual_risk - risk, actual_equity - equity])))
        target_derivative = jac[3, -1] - b * jac[1, -1] / (equity + b) ** 2
        complex_call, complex_risk, _ = cell.financial.channels(x + 1e-20j)
        derivative_errors.append(abs(np.imag(complex_risk - complex_call) / 1e-20 - target_derivative))
    return dict(source_git_blob=blob, points=33, max_value_abs_error=float(max(errors)),
                max_qx_derivative_abs_error=float(max(derivative_errors)))


def first_return(cell, gain, a0, tolerance):
    def section(_time, state):
        return state[0]
    section.direction = 1
    solution = solve_ivp(cell.rhs(gain), (0., 40.), [0., a0], method="DOP853",
                         rtol=tolerance, atol=tolerance / 100, max_step=.5,
                         dense_output=True, events=section)
    if not solution.success:
        raise RuntimeError(solution.message)
    indices = np.flatnonzero(solution.t_events[0] > 1e-6)
    if not len(indices):
        raise ValueError("No positive first return within the declared 40-unit window")
    index = indices[0]
    period = float(solution.t_events[0][index])
    return float(solution.y_events[0][index, 1]), period, solution


def periodic_orbit(cell, gain, ratio, radial, tolerance):
    beta = .55 * (ratio - 1)
    predicted_radius = math.sqrt(beta / -radial)
    predicted_a = .3 * predicted_radius

    def residual(a0):
        return first_return(cell, gain, a0, tolerance)[0] - a0
    bracket = (-1.8 * predicted_a, -.4 * predicted_a)
    solved = root_scalar(residual, bracket=bracket, xtol=2e-12, rtol=2e-12, method="brentq")
    if not solved.converged:
        raise RuntimeError("Periodic-orbit shooting did not converge")
    returned, period, solution = first_return(cell, gain, solved.root, tolerance)
    times = np.linspace(0., period, 4001)
    states = solution.sol(times)
    divergence = -1 + gain * cell.feedback_derivative(states[0]) - cell.epsilon * cell.adaptation
    multiplier = float(np.exp(np.trapezoid(divergence, times)))
    perturbation = max(1e-7, abs(solved.root) * 2e-5)
    plus = first_return(cell, gain, solved.root + perturbation, tolerance)[0]
    minus = first_return(cell, gain, solved.root - perturbation, tolerance)[0]
    map_derivative = (plus - minus) / (2 * perturbation)
    call, risk, _ = cell.financial.channels(cell.log_distance(states[0]))
    result = dict(gain_ratio=ratio, gain=gain, tolerance=tolerance, a_at_upcrossing=float(solved.root),
                  period=period, shooting_residual=abs(returned - solved.root),
                  z_half_range=float(np.ptp(states[0]) / 2), predicted_leading_radius=predicted_radius,
                  floquet_divergence=multiplier, poincare_derivative=map_derivative,
                  multiplier_agreement=abs(multiplier - map_derivative),
                  min_log_distance=float(np.min(cell.log_distance(states[0]))),
                  call_range=[float(np.min(call)), float(np.max(call))],
                  risk_range=[float(np.min(risk)), float(np.max(risk))])
    return result, times, states


def run():
    inclusion, references = hopf_coefficients()
    cell = FeedbackCell()
    comparison = r11_comparison(cell)
    gain = float(references[-1]["gain"])
    radial = float(references[-1]["radial_cubic"])
    cycles, plot_cycles = [], []
    for ratio in (1.002, 1.01, 1.04):
        for tolerance in (1e-9, 1e-11):
            result, times, states = periodic_orbit(cell, gain * ratio, ratio, radial, tolerance)
            cycles.append(result)
            if tolerance == 1e-11:
                plot_cycles.append((result, times, states))
    refinement = {key: max(abs(cycles[k][key] - cycles[k + 1][key]) for k in (0, 2, 4))
                  for key in ("period", "z_half_range", "floquet_divergence")}
    controls = []
    for name, test_cell, test_gain, horizon in (("below_hopf", cell, .98 * gain, 1800.),
                                               ("opposite_chart", FeedbackCell(orientation=1), 1.04 * gain, 180.),
                                               ("frozen_financial_feedback", cell, 0., 120.)):
        solution = solve_ivp(test_cell.rhs(test_gain), (0., horizon), [.1, 0.], method="DOP853",
                             rtol=1e-10, atol=1e-12, max_step=2., dense_output=True)
        eigenvalues = np.linalg.eigvals(test_cell.linearization(test_gain))
        controls.append(dict(name=name, gain=test_gain, horizon=horizon, success=solution.success,
                             maximum_equilibrium_eigenvalue_real=float(np.max(eigenvalues.real)),
                             final_norm=float(np.linalg.norm(solution.y[:, -1]))))
    contraction = all(c["success"] and c["maximum_equilibrium_eigenvalue_real"] < 0
                      and c["final_norm"] < 1e-7 for c in controls)
    acceptance = (all(v["passed"] for v in inclusion.values() if isinstance(v, dict))
                  and inclusion["stopping_margins_positive"]
                  and comparison["max_value_abs_error"] < 1e-9
                  and comparison["max_qx_derivative_abs_error"] < 1e-10
                  and contraction
                  and max(refinement.values()) < 1e-6
                  and all(c["shooting_residual"] < 1e-9 and 0 < c["floquet_divergence"] < 1
                          and c["multiplier_agreement"] < 1e-5 for c in cycles))
    result = dict(acceptance=bool(acceptance), financial_theta=list(THETA),
                  provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified CPU execution; no training-speed benchmark"),
                  boundary=float(cell.financial.b), reference_asset=cell.reference_asset,
                  guaranteed_log_distance_interval=[cell.center - cell.width, cell.center + cell.width],
                  interval_inclusion=inclusion, high_precision=references,
                  r11_comparison=comparison, cycles=cycles, tolerance_refinement=refinement,
                  negative_controls=controls,
                  versions=dict(numpy=np.__version__, scipy=scipy.__version__, mpmath=mp.__version__),
                  source_sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in (HERE / "model.py", HERE / "qualify.py", KERNEL)},
                  scope="Local supercritical Hopf with interval coefficient signs and numerical stable cycles. No global-cycle, biological-spike, moving-boundary first-passage, training or multimodal-performance claim.")
    (HERE / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for record, times, states in plot_cycles:
        label = f"g/gH={record['gain_ratio']:.3f}"
        axes[0].plot(states[0], states[1], label=label)
        _, risk, _ = cell.financial.channels(cell.log_distance(states[0]))
        axes[1].plot(times / record["period"], risk, label=label)
    axes[0].plot(0, 0, "ko", ms=4)
    axes[0].set(xlabel="Neural z", ylabel="Adaptation a", title="Numerical periodic orbits above local Hopf")
    axes[1].set(xlabel="Phase / period", ylabel="HX discounted first-passage G", title="Continuous financial risk readout")
    for ax in axes:
        ax.legend(fontsize=8)
        ax.grid(alpha=.2)
    fig.savefig(HERE / "phase_feedback.svg")
    plt.close(fig)
    print(json.dumps({key: result[key] for key in ("acceptance", "r11_comparison", "negative_controls")}, indent=2))
    print(json.dumps([{key: row[key] for key in ("gain_ratio", "tolerance", "period", "z_half_range", "floquet_divergence")}
                      for row in cycles], indent=2))
    return acceptance


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
