"""Four fixed analytic-branch polynomial-defect checks, not a cycle proof.

The candidate path has exact coefficients on the dyadic grid 2**-384.
Arb series construct it, then independently enclose the entire real-time
Taylor-Lagrange remainder of Q'/h-F(Q).  No ODE package is trusted as a
rigorous integrator.  Exact binary64 input values define the frozen field.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from math import comb
from pathlib import Path
import platform
import sys
import time
import traceback


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encoded(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_only": float(value)}


def exact_arb(value):
    """Convert an exact finite Arb endpoint/midpoint to a Python rational."""
    mantissa, exponent = value.man_exp()
    mantissa, exponent = int(mantissa), int(exponent)
    return F(mantissa*2**exponent) if exponent >= 0 else F(mantissa, 2**(-exponent))


def upper_abs(value):
    if not value.is_finite():
        raise ArithmeticError("nonfinite ball cannot enclose a usable defect")
    return exact_arb(value.abs_upper())


def lower(value):
    if not value.is_finite():
        raise ArithmeticError("finite lower endpoint required")
    return exact_arb(value.lower())


def upper(value):
    if not value.is_finite():
        raise ArithmeticError("finite upper endpoint required")
    return exact_arb(value.upper())


class BranchField:
    """The same clean real field in coordinates (x,h,z,q=z-w/2)."""

    def __init__(self, table, parameters, arb, series):
        self.arb, self.series = arb, series
        self.rational = {name: F(value) for name, value in parameters.items()}
        self.matrix = [[self.ball(F(v)) for v in row]
                       for row in table["chebyshev_coefficients"]]
        self.half, self.scale = map(lambda v: self.ball(F(v)),
                                    (table["liquidity_half"], table["state_scale"]))
        self.low, self.high = map(F, table["margin_bounds"])
        self.core_low, self.core_high = F(-.12), F(.2)
        # These are the original already-rounded Python binary64 widths.
        self.width_low = F(float(self.core_low-self.low))
        self.width_high = F(float(self.high-self.core_high))
        self.weights = (F(1), F(7, 100), F(2), F(1))
        self.calls = 0
        self.minimum_denominator_lower = None

    def ball(self, value):
        value = F(value)
        denominator = value.denominator
        if denominator & (denominator-1) == 0:
            return self.arb((value.numerator, -(denominator.bit_length()-1)))
        # A rational string gives the exact rational meaning, not a decimal
        # reinterpretation of an original binary64 model parameter.
        return self.arb(str(value.numerator)+"/"+str(denominator))

    def constant(self, value, order):
        return self.series([self.ball(value)], prec=order)

    def inverse(self, value):
        first = value.coeffs()[0] if value.coeffs() else self.arb(0)
        endpoint = lower(first)
        if endpoint <= 0:
            raise ArithmeticError("analytic denominator is not strictly positive on the whole input ball")
        if self.minimum_denominator_lower is None or endpoint < self.minimum_denominator_lower:
            self.minimum_denominator_lower = endpoint
        return value.inv()

    def rhs(self, state, branch, order):
        self.calls += 1
        x, h, z, q = state
        gain, eta, amp, drive = (self.ball(self.rational[key]) for key in
                                 ("gain", "eta", "amplitude", "constant_drive"))
        alpha = eta*self.ball(self.rational["kappa"])
        one = self.constant(1, order)
        exponential = (2*z).exp()
        tangent = (exponential-one)*self.inverse(exponential+one)
        t = amp*tangent/self.half
        terms, derivatives = [one, t], [self.constant(0, order), one]
        for _ in range(2, 7):
            terms.append(2*t*terms[-1]-terms[-2])
            derivatives.append(2*terms[-2]+2*t*derivatives[-1]-derivatives[-2])
        rho = sum((terms[j]*self.matrix[j][1] for j in range(7)), self.constant(0, order))
        beta_t = sum((derivatives[j]*self.matrix[j][0] for j in range(7)), self.constant(0, order))
        bz = beta_t*(amp/self.half)*(one-tangent*tangent)
        if branch in ("negative_core", "negative_confinement"):
            call = self.constant(0, order)
            risk = one-rho*x.exp()
        elif branch in ("positive_core", "positive_confinement"):
            conditioned = [sum((terms[j]*self.matrix[j][k] for j in range(7)),
                               self.constant(0, order)) for k in range(2, 64)]
            u = x/self.scale
            p, risk_q = conditioned[30], conditioned[61]
            for j in range(29, -1, -1):
                p = p*u+conditioned[j]
                risk_q = risk_q*u+conditioned[31+j]
            call = x*x*p
            risk = one-rho-rho*x+x*x*risk_q
        else:
            raise ValueError("one of the four frozen analytic branches is required")
        k = one+self.ball(F(.25))*call*self.inverse(one+call)
        if branch == "negative_confinement":
            u = (self.ball(self.core_low)-x)/self.ball(self.width_low)
            confinement = 4*u*u*(3-2*u)
        elif branch == "positive_confinement":
            u = (x-self.ball(self.core_high))/self.ball(self.width_high)
            confinement = -4*u*u*(3-2*u)
        else:
            confinement = self.constant(0, order)
        dz = eta*(2*x-z)
        neural, eps, rest = (self.ball(F(v)) for v in (1.62, .03, .05))
        return [-k*(x-rest)-neural*risk+h+drive+gain*q-bz*dz+confinement,
                eps*(neural*risk-h), dz, alpha*(x-q)]

    def branch_interval(self, branch):
        return {"negative_confinement": (self.core_low-self.width_low, self.core_low),
                "negative_core": (self.core_low, F(0)),
                "positive_core": (F(0), self.core_high),
                "positive_confinement": (self.core_high, self.core_high+self.width_high)}[branch]


def coefficients(series, count, arb):
    values = series.coeffs()
    return values[:count]+[arb(0)]*max(0, count-len(values))


def polynomial_grid(field, initial, branch, degree, step, grid_bits, checkpoint):
    """Choose an exact polynomial; its correctness comes from later defect bounds."""
    grid = 2**grid_bits
    integers = []
    for value in initial:
        scaled = F(value)*grid
        if scaled.denominator != 1:
            raise ValueError("initial state must lie exactly on the predeclared dyadic grid")
        integers.append([scaled.numerator])
    scale_step = field.ball(step)
    for k in range(degree):
        order = k+1
        path = [field.series([field.arb((n, -grid_bits)) for n in row], prec=order)
                for row in integers]
        values = field.rhs(path, branch, order)
        for coordinate, value in enumerate(values):
            next_coefficient = scale_step*coefficients(value, order, field.arb)[k]/(k+1)
            if not next_coefficient.is_finite():
                raise ArithmeticError("finite polynomial-generation coefficient required")
            # This is an explicitly chosen dyadic midpoint. It is not itself
            # asserted to enclose an exact ODE Taylor coefficient.
            integers[coordinate].append(round(exact_arb(next_coefficient.mid())*grid))
        if (k+1) % 16 == 0:
            checkpoint("generated_order", {"branch": branch, "order": k+1})
    return integers


def shifted_polynomial_jets(field, integers, grid_bits, interval, degree):
    """Enclose Q^(k)(u)/k! simultaneously for every real u in interval."""
    result = []
    for row in integers:
        jets = []
        for k in range(degree+1):
            value = field.arb(0)
            for j in range(degree, k-1, -1):
                value = value*interval+field.arb((comb(j, k)*row[j], -grid_bits))
            jets.append(value)
        result.append(field.series(jets, prec=degree+1))
    return result


def enclose_defect(field, integers, branch, degree, step, grid_bits):
    """Uniform physical-time defect via real Taylor's theorem, not samples."""
    order, grid = degree+1, 2**grid_bits
    point_path = [field.series([field.arb((n, -grid_bits)) for n in row], prec=order)
                  for row in integers]
    point_rhs = field.rhs(point_path, branch, order)
    interval = field.arb((1, -1), (1, -1))  # exactly contains [0,1]
    interval_path = shifted_polynomial_jets(field, integers, grid_bits, interval, degree)
    interval_rhs = field.rhs(interval_path, branch, order)
    components, state_enclosures = [], []
    for coordinate in range(4):
        point_coeffs = coefficients(point_rhs[coordinate], order, field.arb)
        interval_coeffs = coefficients(interval_rhs[coordinate], order, field.arb)
        residual_coefficients = []
        for k in range(degree):
            derivative = F((k+1)*integers[coordinate][k+1], grid)/step
            residual_coefficients.append(upper_abs(field.ball(derivative)-point_coeffs[k]))
        finite_sum = sum(residual_coefficients, F(0))
        # Q'/h has degree p-1. The p-th Taylor coefficient of the residual
        # at ANY u is therefore minus the p-th coefficient of F(Q(u+v)).
        remainder = upper_abs(interval_coeffs[degree])
        total = finite_sum+remainder
        components.append({"coordinate": coordinate,
                           "finite_coefficient_absolute_bounds": [encoded(v) for v in residual_coefficients],
                           "finite_coefficient_sum": encoded(finite_sum),
                           "whole_interval_order_p_remainder": encoded(remainder),
                           "uniform_physical_defect_bound": encoded(total),
                           "weighted_bound": encoded(total/field.weights[coordinate])})
        constant = coefficients(interval_path[coordinate], order, field.arb)[0]
        state_enclosures.append((lower(constant), upper(constant)))
    bounds = [(field.low, field.high), (F(0), F(1.62)), (F(-2), F(.6)),
              (field.low, field.high)]
    inside = all(a <= lo <= hi <= b for (lo, hi), (a, b) in zip(state_enclosures, bounds))
    branch_low, branch_high = field.branch_interval(branch)
    pure_branch = branch_low < state_enclosures[0][0] and state_enclosures[0][1] < branch_high
    maximum = max(F(int(row["weighted_bound"]["numerator"]), int(row["weighted_bound"]["denominator"]))
                  for row in components)
    # The already proved global logarithmic norm is <=5/8 in this box.
    # exp(mu*h)<=1/(1-mu*h) gives an exact short-step error allowance.
    mu = F(5, 8)
    if not 0 <= mu*step < 1:
        raise ValueError("short-step rational amplification contract")
    local_error = maximum*step/(1-mu*step)
    return {"uniform_weighted_physical_defect_bound": encoded(maximum),
            "short_step_weighted_endpoint_error_bound": encoded(local_error),
            "whole_polynomial_inside_proof_box": inside,
            "whole_polynomial_inside_single_analytic_branch": pure_branch,
            "state_enclosures": [[encoded(v) for v in pair] for pair in state_enclosures],
            "analytic_denominator_lower_seen": encoded(field.minimum_denominator_lower),
            "components": components}


def numpy_reference(field, initial, branch, protocol):
    """A separate binary64 formula check only; not part of interval arithmetic."""
    import numpy as np
    sys.path.insert(0, str(ROOT/"learning"))
    from independent_review import IndependentField
    reference = IndependentField(ROOT/"reference/liquidity_field_table_v1.json", [[0.]], 4.)
    state = np.array([float(v) for v in initial])
    parameters = protocol["parameters"]
    neural, _, _ = reference.evaluate(state[:3],
        [parameters["gain"], parameters["eta"], parameters["amplitude"]], parameters["constant_drive"])
    expected = np.r_[neural, parameters["eta"]*parameters["kappa"]*(state[0]-state[3])]
    expected[0] += parameters["gain"]*state[3]
    values = field.rhs([field.constant(v, 1) for v in initial], branch, 1)
    actual = [float(exact_arb(coefficients(v, 1, field.arb)[0].mid())) for v in values]
    difference = float(np.max(np.abs(expected-np.asarray(actual))))
    return {"pass": difference <= protocol["binary64_rhs_reference_absolute_tolerance"],
            "maximum_absolute_error": difference, "ball_midpoints": actual,
            "independent_numpy_rhs": expected.tolist(),
            "scope": "Binary64 implementation congruence only, not a rigorous ball enclosure comparison."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(args.protocol.read_text())
    for name, expected in protocol["source_sha256"].items():
        if sha(ROOT/name) != expected:
            raise ValueError("frozen micro source changed: "+name)
    began, cpu_began = time.perf_counter(), time.process_time()
    records, runtime, fatal = [], {}, None

    def checkpoint(kind, record):
        elapsed = time.perf_counter()-began
        with (args.output_dir/"progress.jsonl").open("a") as stream:
            stream.write(json.dumps({"kind": kind, "seconds": elapsed, "record": record}, allow_nan=False)+"\n")
            stream.flush()
        print(json.dumps({"kind": kind, "seconds": elapsed, **record}), flush=True)
        if elapsed > protocol["cooperative_seconds"]:
            raise TimeoutError("frozen four-branch micro budget")

    try:
        import flint
        from flint import arb, arb_series, ctx
        if flint.__version__ != protocol["python_flint_version"]:
            raise ValueError("only the predeclared isolated python-flint version is accepted")
        ctx.prec, ctx.cap, ctx.threads = protocol["precision_bits"], protocol["degree"]+1, 1
        runtime = {"python": platform.python_version(), "python_flint": flint.__version__,
                   "module_path": flint.__file__, "precision_bits": ctx.prec,
                   "series_cap": ctx.cap, "threads": ctx.threads}
        table = json.loads((ROOT/"reference/liquidity_field_table_v1.json").read_text())
        target = F(protocol["pure_branch_defect_target_rational"])
        step = F(protocol["step_rational"])
        for case in protocol["cases"]:
            start, cpu_start = time.perf_counter(), time.process_time()
            try:
                initial = [F(v) for v in case["exact_transformed_initial_state_rational"]]
                field = BranchField(table, protocol["parameters"], arb, arb_series)
                congruence = numpy_reference(field, initial, case["branch"], protocol)
                generation_start = time.perf_counter()
                grid = polynomial_grid(field, initial, case["branch"], protocol["degree"],
                                       step, protocol["coefficient_grid_bits"], checkpoint)
                generation_seconds = time.perf_counter()-generation_start
                bound_start = time.perf_counter()
                bounds = enclose_defect(field, grid, case["branch"], protocol["degree"],
                                       step, protocol["coefficient_grid_bits"])
                bound_seconds = time.perf_counter()-bound_start
                bound = F(int(bounds["uniform_weighted_physical_defect_bound"]["numerator"]),
                          int(bounds["uniform_weighted_physical_defect_bound"]["denominator"]))
                checks = {"same_field_numpy_formula": congruence["pass"],
                          "entire_path_inside_proof_box": bounds["whole_polynomial_inside_proof_box"],
                          "entire_path_inside_declared_analytic_branch": bounds["whole_polynomial_inside_single_analytic_branch"],
                          "uniform_defect_below_frozen_target": bound <= target}
                row = {"name": case["name"], "complete": True, "pass": all(checks.values()),
                       "checks": checks, "case": case, "bounds": bounds,
                       "binary64_formula_check": congruence,
                       "coefficient_grid_bits": protocol["coefficient_grid_bits"],
                       "exact_coefficient_integer_rows": [[str(n) for n in values] for values in grid],
                       "exact_endpoint_grid_integers": [str(sum(values)) for values in grid],
                       "generation_seconds": generation_seconds, "bound_seconds": bound_seconds,
                       "field_series_evaluations": field.calls}
            except Exception as error:
                row = {"name": case["name"], "complete": False, "pass": False,
                       "error_type": type(error).__name__, "error": str(error),
                       "traceback": traceback.format_exc()}
            row.update(seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu_start)
            path = args.output_dir/(case["name"]+".json")
            with path.open("x") as stream:
                json.dump(row, stream, indent=2, allow_nan=False)
                stream.write("\n")
            records.append({"name": case["name"], "pass": row["pass"], "complete": row["complete"],
                            "seconds": row["seconds"], "cpu_seconds": row["cpu_seconds"],
                            "sha256": sha(path), "path": path.name})
            checkpoint("case_complete", records[-1])
    except Exception as error:
        fatal = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    complete = len(records) == len(protocol["cases"]) and fatal is None
    result = {"schema": "hcsn-arb-four-branch-defect-micro-v1", "complete": complete,
              "pass": complete and all(row["pass"] for row in records), "records": records,
              "runtime": runtime, "fatal": fatal, "protocol_sha256": sha(args.protocol),
              "source_sha256": protocol["source_sha256"], "seconds": time.perf_counter()-began,
              "cpu_seconds": time.process_time()-cpu_began,
              "training_executed": False, "full_return_map_computed": False,
              "whole_cycle_integrated": False, "periodic_orbit_existence_proven": False,
              "scope": "Four predeclared short polynomial paths from the old fixed far trajectory; uniform residual bounds and implementation cost only. No seam crossing, return map, full orbit, center correction, or variational-path proof is performed."}
    with (args.output_dir/"summary.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("complete", "pass", "seconds", "fatal")}), flush=True)
    if not result["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
