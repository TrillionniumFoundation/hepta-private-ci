"""Fixed-shape scalar global cost phase, with first-order ell derivatives.

The independent input ell=log(K/Kmax) retains a near-phase distance which a
rounded raw cost may no longer carry. This module neither edits previous
references nor reprices financial debt as the neural threshold moves.
"""
from dataclasses import asdict
import math

from scipy.optimize import brentq

from hx_exact_reference import Parameters
from hx_cost_boundary.cost_boundary import FrozenCostCell


EPS = math.ulp(1.0)
STATE_NAMES = ("boundary", "boundary_squared", "value_excess", "risk", "risk_cubed")


class PhaseDomainError(ValueError):
    """Outside the declared scalar numerical contract."""


def exp_value(log_value):
    value = math.exp(log_value)
    if not math.isfinite(value):
        raise PhaseDomainError("Nonfinite exponential in declared numerical domain")
    return value


def signed_log_sum(terms):
    """Return a signed sum and its log magnitude; retain natural underflow."""
    terms = [(sign, log_abs) for sign, log_abs in terms if sign]
    if not terms:
        return 0.0, None
    maximum = max(log_abs for _, log_abs in terms)
    scaled = math.fsum(sign*math.exp(log_abs-maximum) for sign, log_abs in terms)
    if scaled == 0:
        return 0.0, None
    log_abs = maximum+math.log(abs(scaled))
    return math.copysign(exp_value(log_abs), scaled), log_abs


class GlobalCostPhase:
    def __init__(self, parameters, *, reset_gap, delay):
        # The reused object supplies the qualified full-HX financial/extension
        # primitives. Its local inverse is not used by this global reference.
        self.cell = FrozenCostCell(parameters, reset_gap=reset_gap, delay=delay,
                                   span=.01)
        cell = self.cell
        self.parameters = Parameters(**asdict(parameters))
        self.b = cell.boundary
        self.r = cell.r
        self.sigma = cell.sigma
        self.mu = cell.mu
        self.a = cell.a
        self.tau = cell.tau
        self.gamma = cell.gamma
        self.eta = cell.eta
        self.s = cell.s
        self.a_minus = cell.negative_homogeneous
        self.b_minus = cell.positive_homogeneous
        self.f_minus = cell.f_minus
        self.k0 = cell.matched_cost
        self.t_reset = math.exp(-self.r*self.tau-self.gamma*self.a)
        self.f_reset = math.fsum(
            (cell.reset_equity, -self.a_minus*math.exp(-self.gamma*self.a)))
        self.kmax = math.fsum((self.s*self.f_reset, -self.f_minus/self.r))
        if not (math.isfinite(self.kmax) and self.kmax > self.k0 > 0):
            raise PhaseDomainError("Positive ordered K0<Kmax is not established")
        self.ell0 = math.log(self.k0/self.kmax)
        self.setup = {
            "boundary": self.b, "gamma": self.gamma, "eta": self.eta,
            "k0": self.k0, "kmax": self.kmax, "matched_ell": self.ell0,
            "a_minus": self.a_minus, "b_minus": self.b_minus,
            "cash_zero": cell.cash_zero, "f_minus": self.f_minus,
            "recovery_margin": min(cell.program.face.value,
                                   cell.program.amortized.value)-cell.recovery,
            "boundary_96digits": cell.boundary_identity,
        }
        self.solve_attempts = []

    def _negative_parts(self, c):
        """log Delta and Q/y, with no exploding homogeneous mode."""
        y_eta_minus_one = math.exp((self.eta-1)*c)
        y_gamma = math.exp(self.gamma*c)
        y_gamma_eta_minus_one = math.exp((self.gamma+self.eta-1)*c)
        coefficient = math.fsum((
            self.b*(self.gamma+1)/self.gamma,
            self.b_minus*(self.eta+self.gamma)/self.gamma*y_eta_minus_one,
            -self.t_reset*self.b/self.gamma*y_gamma,
            -self.t_reset*self.eta*self.b_minus/self.gamma*y_gamma_eta_minus_one,
        ))
        q_over_y = math.fsum((
            (self.gamma+1)*self.b,
            self.eta*(self.eta+self.gamma)*self.b_minus*y_eta_minus_one,
        ))
        if not (coefficient > 0 and q_over_y > 0
                and math.isfinite(coefficient) and math.isfinite(q_over_y)):
            raise PhaseDomainError("Nonpositive stable Delta or Q/y coefficient")
        return c+math.log(coefficient), q_over_y

    def _positive_curve(self, c):
        equity, derivative, second = self.cell.extension(c)
        rho = -math.expm1(-self.r*self.tau-self.gamma*(self.a-c))
        q_value = second+self.gamma*derivative
        cost = math.fsum((self.k0, -equity, -derivative*rho/self.gamma))
        if not (rho > 0 and q_value > 0 and math.isfinite(cost)):
            raise PhaseDomainError("Positive-branch monotonicity domain failed")
        return {"cost": cost, "q_over_y": q_value*math.exp(-c),
                "rho": rho, "equity": equity, "equity_x": derivative}

    def solve(self, ell):
        attempt = {"input": ell, "stage": "input"}
        self.solve_attempts.append(attempt)
        try:
            result = self._solve(ell, attempt)
        except Exception as exc:
            attempt.update(status="failed", failure_type=type(exc).__name__,
                           failure_message=str(exc))
            raise
        attempt.update(status="completed", result=result)
        return result

    def _solve(self, ell, attempt):
        ell = float(ell)
        if not (math.isfinite(ell) and -40 <= ell <= 4):
            raise PhaseDomainError("Require finite ell in [-40,4]")
        if ell < 0 and abs(ell) < 1e-200:
            raise PhaseDomainError("Active log-distance is below declared 1e-200 floor")
        log_k = math.log(self.kmax)+ell
        displayed_cost = self.kmax*math.exp(ell)
        if ell >= 0:
            attempt["stage"] = "nonintervention"
            return {
                "ell": ell, "phase": "no_intervention",
                "root_status": "exact_phase" if ell == 0 else "inactive",
                "threshold": None, "dc_dell": None,
                "displayed_cost": displayed_cost, "log_cost": log_k,
                "delta": 0.0, "rho": None, "q_over_y": None,
                "root_residual_normalized": 0.0,
                "root_cost_relative_residual": 0.0,
                "iterations": 0, "function_calls": 0,
            }

        delta = -self.kmax*math.expm1(ell)
        if not (math.isfinite(delta) and delta > 0):
            raise PhaseDomainError("Positive finite phase distance required")
        target_log_delta = math.log(delta)
        cost = exp_value(log_k)
        matched_residual = self.k0-cost
        matched_tolerance = 8*EPS*(1+abs(self.k0)+abs(self.kmax))
        if abs(matched_residual) <= matched_tolerance:
            attempt["stage"] = "matched_root"
            c = 0.0
            q_over_y = self._positive_curve(c)["q_over_y"]
            residual_absolute = abs(matched_residual)
            status, iterations, calls = "matched_root_within_float64_residual", 0, 1
        elif cost < self.k0:
            attempt["stage"] = "positive_inverse"
            c, info = brentq(lambda z: self._positive_curve(z)["cost"]-cost,
                             0.0, self.a, xtol=5e-15, rtol=4*EPS,
                             maxiter=100, full_output=True, disp=False)
            curve = self._positive_curve(c)
            if not info.converged:
                raise PhaseDomainError("Positive-branch root did not converge")
            q_over_y = curve["q_over_y"]
            residual_absolute = abs(curve["cost"]-cost)
            status, iterations, calls = "positive_full_HX", info.iterations, info.function_calls
        else:
            attempt["stage"] = "negative_inverse"
            def residual(z):
                return self._negative_parts(z)[0]-target_log_delta
            low = min(-1.0, target_log_delta-math.log(self.b*(self.gamma+1)/self.gamma)-1)
            expansions = 0
            while residual(low) >= 0 and expansions < 16:
                low -= max(1.0, abs(low))
                expansions += 1
            if not (residual(low) < 0 and residual(0.0) > 0):
                raise PhaseDomainError("Negative-branch logarithmic bracket failed")
            c, info = brentq(residual, low, 0.0, xtol=2e-13, rtol=4*EPS,
                             maxiter=100, full_output=True, disp=False)
            if not info.converged:
                raise PhaseDomainError("Negative-branch root did not converge")
            root_log_delta, q_over_y = self._negative_parts(c)
            residual_absolute = delta*abs(math.expm1(root_log_delta-target_log_delta))
            status, iterations, calls = "negative_stable_distance", info.iterations, info.function_calls
        rho = -math.expm1(-self.r*self.tau-self.gamma*(self.a-c))
        log_abs_c_ell = math.log(self.gamma)+log_k-math.log(rho)-c-math.log(q_over_y)
        dc_dell = -exp_value(log_abs_c_ell)
        result = {
            "ell": ell, "phase": "finite_threshold", "root_status": status,
            "threshold": float(c), "dc_dell": dc_dell,
            "log_abs_dc_dell": log_abs_c_ell,
            "displayed_cost": displayed_cost, "log_cost": log_k,
            "delta": delta, "log_delta": target_log_delta,
            "rho": rho, "q_over_y": q_over_y,
            "root_residual_normalized": residual_absolute/(1+cost),
            "root_cost_relative_residual": residual_absolute/cost,
            "iterations": int(iterations), "function_calls": int(calls),
            "matched_root_tolerance": matched_tolerance,
        }
        attempt.update(stage="invariants", partial_result=result)
        if not (c < self.a and rho > 0 and q_over_y > 0
                and result["root_residual_normalized"] <= 2e-11):
            raise PhaseDomainError("Finite-branch root invariant failed")
        return result

    def _phase_traces(self, x):
        boundary_left = -self.kmax*self.gamma/(self.gamma+1)
        if self.gamma < 1:
            risk_left, risk_status = "-infinity", "unbounded_left_derivative"
        elif self.gamma == 1:
            risk_left = -self.kmax*.5/(self.b*math.exp(x))
            risk_status = "unequal_one_sided_derivatives"
        else:
            risk_left, risk_status = 0.0, "differentiable"
        return {
            "boundary": {"left": boundary_left, "right": 0.0,
                         "status": "unequal_one_sided_derivatives"},
            "risk": {"left": risk_left, "right": 0.0, "status": risk_status},
        }

    def _activity(self, solution, x, time):
        if solution["phase"] != "finite_threshold":
            return {"time": time, "density": 0.0, "ell_derivative": 0.0,
                    "wrong_without_reset": 0.0, "log_density": None,
                    "log_abs_ell_derivative": None, "density_underflow": False,
                    "derivative_underflow": False, "generations": 0, "terms": []}
        c = solution["threshold"]
        terms, density_terms, derivative_terms, wrong_terms = [], [], [], []
        for n in range(math.floor(time/self.tau)+1):
            elapsed = time-n*self.tau
            if elapsed <= 0:
                continue
            z = math.fsum((x, n*self.a, -(n+1)*c))
            if z <= 0:
                raise PhaseDomainError("Positive initial and reset hitting gaps required")
            standardized = (z+self.mu*elapsed)/(self.sigma*math.sqrt(elapsed))
            log_h = (math.log(z)-math.log(self.sigma)-.5*math.log(2*math.pi)
                     -1.5*math.log(elapsed)-.5*standardized*standardized)
            factor = 1/z-(z+self.mu*elapsed)/(self.sigma*self.sigma*elapsed)
            density_terms.append((1, log_h))
            if factor:
                sign = math.copysign(1.0, factor)
                log_derivative = log_h+math.log(abs(factor))+solution["log_abs_dc_dell"]
                derivative_terms.append((sign, log_derivative+math.log(n+1)))
                wrong_terms.append((sign, log_derivative))
            terms.append({"generation": n, "elapsed": elapsed, "gap": z,
                          "log_density": log_h, "h_z_over_h": factor})
        density, log_density = signed_log_sum(density_terms)
        derivative, log_derivative = signed_log_sum(derivative_terms)
        wrong, _ = signed_log_sum(wrong_terms)
        return {
            "time": time, "density": density, "ell_derivative": derivative,
            "wrong_without_reset": wrong, "log_density": log_density,
            "log_abs_ell_derivative": log_derivative,
            "density_underflow": density == 0 and log_density is not None,
            "derivative_underflow": derivative == 0 and log_derivative is not None,
            "generations": len(terms), "terms": terms,
        }

    def positive_generation_count(self, time):
        ratio = time/self.tau
        if not math.isfinite(ratio) or ratio > 257:
            raise PhaseDomainError("More than 256 renewal generations refused")
        count = sum(time-n*self.tau > 0 for n in range(math.floor(ratio)+1))
        if count > 256:
            raise PhaseDomainError("More than 256 renewal generations refused")
        return count

    def evaluate(self, ell, *, x, times):
        x = float(x)
        times = list(map(float, times))
        if not (math.isfinite(x) and x > self.a):
            raise PhaseDomainError("This active-initial-state API requires finite x>a")
        if not times or not all(math.isfinite(t) and t > 0 for t in times):
            raise PhaseDomainError("Nonempty finite strictly positive times required")
        for time in times:
            self.positive_generation_count(time)
        solution = self.solve(ell)
        if solution["phase"] != "finite_threshold":
            values = dict.fromkeys(STATE_NAMES, 0.0)
            derivatives = dict.fromkeys(STATE_NAMES, 0.0)
            statuses = dict.fromkeys(STATE_NAMES, "inactive_constant")
            if solution["ell"] == 0:
                statuses = dict.fromkeys(STATE_NAMES, "phase_C1")
                derivatives["boundary"] = None
                statuses["boundary"] = "undefined_at_phase"
                if self.gamma <= 1:
                    derivatives["risk"] = None
                    statuses["risk"] = "undefined_at_phase"
            return {
                "ell": solution["ell"], "x": x, "solution": solution,
                "values": values, "ell_derivatives": derivatives,
                "derivative_status": statuses,
                "log_values": dict.fromkeys(STATE_NAMES),
                "log_abs_ell_derivatives": dict.fromkeys(STATE_NAMES),
                "value_underflow": dict.fromkeys(STATE_NAMES, False),
                "derivative_underflow": dict.fromkeys(STATE_NAMES, False),
                "phase_traces": self._phase_traces(x),
                "activity": [self._activity(solution, x, t) for t in times],
            }

        c, rho = solution["threshold"], solution["rho"]
        log_b = math.log(self.b)+c
        log_rho = math.log(rho)
        log_risk = -self.gamma*(x-c)-log_rho
        if c <= 0:
            coefficient = math.fsum((
                self.b, self.eta*self.b_minus*math.exp((self.eta-1)*c)))
            if coefficient <= 0:
                raise PhaseDomainError("Positive stable value-excess coefficient required")
            log_excess = ((self.gamma+1)*c+math.log(coefficient)
                          -math.log(self.gamma)-self.gamma*x)
        else:
            derivative = self.cell.extension(c)[1]
            coefficient = math.fsum((
                self.a_minus, derivative*math.exp(self.gamma*c)/self.gamma))
            if coefficient <= 0:
                raise PhaseDomainError("Positive value-excess coefficient required")
            log_excess = math.log(coefficient)-self.gamma*x
        log_values = {
            "boundary": log_b, "boundary_squared": 2*log_b,
            "value_excess": log_excess, "risk": log_risk, "risk_cubed": 3*log_risk,
        }
        log_boundary_derivative = (math.log(self.b)+math.log(self.gamma)
                                   +solution["log_cost"]-log_rho
                                   -math.log(solution["q_over_y"]))
        log_risk_derivative = (2*math.log(self.gamma)+solution["log_cost"]+log_risk
                               -2*log_rho-c-math.log(solution["q_over_y"]))
        log_derivatives = {
            "boundary": log_boundary_derivative,
            "boundary_squared": math.log(2)+log_b+log_boundary_derivative,
            "value_excess": solution["log_cost"]+log_risk,
            "risk": log_risk_derivative,
            "risk_cubed": math.log(3)+2*log_risk+log_risk_derivative,
        }
        values = {name: exp_value(value) for name, value in log_values.items()}
        derivatives = {name: -exp_value(value) for name, value in log_derivatives.items()}
        return {
            "ell": solution["ell"], "x": x, "solution": solution,
            "values": values, "ell_derivatives": derivatives,
            "derivative_status": dict.fromkeys(STATE_NAMES, "active_implicit"),
            "log_values": log_values, "log_abs_ell_derivatives": log_derivatives,
            "value_underflow": {name: value == 0 for name, value in values.items()},
            "derivative_underflow": {name: value == 0 for name, value in derivatives.items()},
            "phase_traces": self._phase_traces(x),
            "activity": [self._activity(solution, x, t) for t in times],
        }

