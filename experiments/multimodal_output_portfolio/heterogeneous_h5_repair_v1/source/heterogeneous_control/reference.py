"""Independent full-law Brent evaluator. No candidate reduction or old PolicyBatch."""
import itertools
import math
import time
import numpy as np
from scipy.optimize import brentq, minimize


class Oracle:
    def __init__(self, profile, maximum=900, deadline=None):
        self.profile = profile
        self.maximum, self.deadline = maximum, deadline
        self.counts = {"value_attempts": 0, "value_completions": 0,
                       "implicit_brent_attempts": 0, "implicit_residual_calls": 0,
                       "threshold_brent_attempts": 0, "threshold_marginal_calls": 0}
        self.rows, self.current = [], None

    def check_time(self):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise TimeoutError("original absolute scientific deadline")

    def root(self, rhs):
        p = self.profile
        self.counts["implicit_brent_attempts"] += 1
        context = {"rhs": rhs, "bracket": None, "endpoint_residuals": None,
                   "residual_queries": [], "calls": 0, "method": "zero_and_wide_far_v2"}
        try:
            if not math.isfinite(rhs):
                raise ValueError("finite independent implicit rhs required")
            a, b = p.h_linear, p.h_curvature
            if not math.isfinite(a) or not math.isfinite(b) or not a > b >= 0:
                raise ValueError("independent implicit coefficients outside monotone domain")
            if rhs == 0:
                self.counts["implicit_zero_rhs"] = self.counts.get("implicit_zero_rhs", 0)+1
                return 0.0
            if b == 0:
                value = rhs/a
                if not math.isfinite(value):
                    raise ArithmeticError("nonfinite independent linear inverse")
                self.counts["implicit_linear_inverse"] = self.counts.get("implicit_linear_inverse", 0)+1
                return value
            magnitude = max(abs(rhs), 2*(abs(rhs)/(a-b)))
            far = math.copysign(magnitude, rhs)
            if not math.isfinite(far) or far == 0:
                raise ArithmeticError("unrepresentable independent wide endpoint")
            low, high = (far, 0.0) if rhs < 0 else (0.0, far)
            context["bracket"] = [low, high]

            def residual(v):
                self.check_time()
                context["calls"] += 1
                self.counts["implicit_residual_calls"] += 1
                if context["calls"] > 100:
                    raise RuntimeError("independent implicit residual cap")
                log_cosh = (math.log1p(2*math.sinh(v/2)**2) if abs(v) <= 20
                            else float(np.logaddexp(v, -v))-math.log(2))
                value = a*v+b*log_cosh-rhs
                context["residual_queries"].append({"x": v, "residual": value})
                if not math.isfinite(value):
                    raise ArithmeticError("nonfinite independent implicit residual")
                return value

            left, right = residual(low), residual(high)
            context["endpoint_residuals"] = [left, right]
            if not left < 0 < right:
                raise ArithmeticError("observed wide bracket does not straddle zero")
            value = float(brentq(residual, low, high, xtol=1e-14,
                                 rtol=4*np.finfo(float).eps, maxiter=96))
            if not math.isfinite(value) or not low <= value <= high:
                raise ArithmeticError("independent Brent result outside observed bracket")
            self.counts["implicit_wide_completions"] = self.counts.get("implicit_wide_completions", 0)+1
            return value
        except BaseException as error:
            context["cause"] = getattr(error, "diagnostics", None)
            context["oracle_counts"] = dict(self.counts)
            error.diagnostics = context
            raise

    def threshold(self, i):
        p = self.profile
        alpha, price = p.alpha[i], p.price[i]
        denominator = -math.expm1(-alpha)
        self.counts["threshold_brent_attempts"] += 1
        calls = 0

        def residual(s):
            nonlocal calls
            self.check_time()
            calls += 1
            self.counts["threshold_marginal_calls"] += 1
            if calls > 100:
                raise RuntimeError("independent threshold marginal cap")
            g = -math.expm1(-alpha*s)/denominator
            return 2*(1-g)*(alpha/denominator)*math.exp(-alpha*s)-price

        if price == 0:
            return 1.0
        if residual(0.0) <= 0:
            return 0.0
        return float(brentq(residual, 0.0, 1.0, xtol=1e-14,
                            rtol=4*np.finfo(float).eps, maxiter=96))

    def evaluate(self, policy, label):
        self.check_time()
        if self.counts["value_attempts"] >= self.maximum:
            raise RuntimeError("independent value cap")
        self.counts["value_attempts"] += 1
        q = np.asarray(policy, dtype=float).reshape(5, 4)
        self.current = {"label": label, "policy": q.tolist()}
        if not np.all(np.isfinite(q)) or np.max(np.abs(q)) > 3:
            raise ValueError("oracle finite bounded trial policy required")
        p = self.profile
        probability = np.asarray(p.probability)
        alpha, price = np.asarray(p.alpha), np.asarray(p.price)
        denominator = -np.expm1(-alpha)
        early_g = -np.expm1(-alpha*q[0])/denominator
        early_gp = (alpha/denominator)*np.exp(-alpha*q[0])
        terminal_g = -np.expm1(-alpha*(q[0]+q[1:]))/denominator
        terminal_gp = (alpha/denominator)*np.exp(-alpha*(q[0]+q[1:]))
        residual = np.eye(4)-terminal_g
        dvalue = -np.sum((np.eye(4)-early_g)**2, axis=1)
        net = -np.sum(residual**2, axis=1)-q[1:] @ price
        lvalue = np.asarray([self.root(float(v)) for v in net])
        z = np.concatenate((dvalue, lvalue))
        mean = float(probability @ z)
        # Pairwise variance supplies an independent form of the complete law.
        variance = math.fsum(float(probability[e]*probability[f]*(z[e]-z[f])**2)
                             for e in range(8) for f in range(e+1, 8))
        scale = math.sqrt(1+variance/p.dt)
        rhs = mean-p.risk_weight*variance/(scale+1)-float(price @ q[0])
        value = self.root(rhs)
        root_slope = p.h_linear+p.h_curvature*math.tanh(value)
        event_weights = np.asarray([float(probability[e])-p.risk_weight/scale*math.fsum(
            float(probability[e]*probability[f]*(z[e]-z[f])) for f in range(8)) for e in range(8)])
        event_weights /= root_slope
        late_factors = event_weights[4:] / (p.h_linear+p.h_curvature*np.tanh(lvalue))
        deadline_derivative = 2*(np.eye(4)-early_g)*early_gp
        terminal_derivative = 2*residual*terminal_gp
        early_gradient = event_weights[:4] @ deadline_derivative + late_factors @ terminal_derivative
        early_gradient -= price/root_slope
        late_gradient = late_factors[:, None]*(terminal_derivative-price)
        gradient = np.vstack((early_gradient, late_gradient))
        if not math.isfinite(value) or not np.all(np.isfinite(gradient)):
            raise ArithmeticError("nonfinite independent full-law result")
        row = {"label": label, "policy": q.tolist(), "value": value, "gradient": gradient.tolist(),
               "deadline": dvalue.tolist(), "late": lvalue.tolist(), "root_rhs": rhs,
               "pairwise_variance": variance, "event_weights": event_weights.tolist()}
        self.rows.append(row)
        self.counts["value_completions"] += 1
        self.current = None
        return row


def vertex_support(gradient):
    """Enumerate all 629 vertices independently of the compact support formula."""
    scores = list(gradient[0])
    for choices in itertools.product(range(5), repeat=4):
        scores.append(math.fsum(0.0 if choices[j] == 0 else gradient[j+1][choices[j]-1]
                               for j in range(4)))
    if len(scores) != 629:
        raise AssertionError("fixed full-polytope vertex count")
    return {"support": max(scores), "scores": scores, "vertex_count": len(scores)}


def slsqp(oracle, initial, name):
    started = time.monotonic()
    output = {"name": name, "complete": False, "first_error": None, "callbacks": [],
              "objective_attempts": 0, "maximum_attempts": 384}
    cache_x, cache_row = None, None

    def evaluate(flat):
        nonlocal cache_x, cache_row
        if cache_x is not None and np.array_equal(flat, cache_x):
            return cache_row
        if output["objective_attempts"] >= output["maximum_attempts"]:
            raise RuntimeError("SLSQP objective cap")
        output["objective_attempts"] += 1
        cache_x, cache_row = None, None
        row = oracle.evaluate(flat, name+":"+str(output["objective_attempts"]))
        cache_x, cache_row = np.array(flat, copy=True), row
        output["last_evaluation"] = row
        return row

    matrix = np.zeros((4, 20))
    matrix[:, :4] = 1
    for j in range(4):
        matrix[j, 4+4*j:8+4*j] = 1

    def callback(flat):
        output["callbacks"].append({"policy": np.asarray(flat).reshape(5, 4).tolist(),
                                    "slacks": (1-matrix @ flat).tolist()})

    try:
        result = minimize(lambda x: -evaluate(x)["value"], np.asarray(initial).reshape(20),
                          jac=lambda x: -np.asarray(evaluate(x)["gradient"]).reshape(20),
                          method="SLSQP", bounds=[(0.0, 1.0)]*20,
                          constraints={"type": "ineq", "fun": lambda x: 1-matrix @ x,
                                       "jac": lambda x: -matrix}, callback=callback,
                          options={"maxiter": 100, "ftol": 1e-13, "disp": False})
        final = evaluate(result.x)
        output.update(complete=True, optimizer_success=bool(result.success), status=int(result.status),
                      message=str(result.message), iterations=int(result.nit),
                      reported_function_evaluations=int(result.nfev), final=final,
                      minimum_slack=float(np.min(1-matrix @ result.x)),
                      minimum_coordinate=float(np.min(result.x)))
    except BaseException as error:
        output["first_error"] = {"type": type(error).__name__, "message": str(error),
                                 "diagnostics": getattr(error, "diagnostics", None)}
    finally:
        output["wall_seconds"] = time.monotonic()-started
    return output
