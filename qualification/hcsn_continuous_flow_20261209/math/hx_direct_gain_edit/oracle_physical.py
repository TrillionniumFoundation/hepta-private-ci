"""Independent high-precision exact-model feedback and fixed points.

Only the unchanged CostOracle is imported. No candidate cost inverse, pricing
program, QP solution algorithm or numerical root iterate is used here.
The supplied controller constants/weights/gains are its actual binary inputs.
"""
import time

import mpmath as mp

from hx_cost_boundary.oracle import CostOracle


def binary(value):
    return mp.mpf(float(value))


class PhysicalOracle:
    def __init__(self, parameters, config, bounds):
        started, cpu_started = time.perf_counter(), time.process_time()
        self.reference = CostOracle(parameters, reset_gap=config["reset_gap"],
                                    delay=config["delay"], span=config["span"])
        self.cost_low = binary(bounds["cost_low"])
        self.delta = binary(bounds["delta_cost"])
        self.lipschitz_sigmoid = self.delta/4
        self.wide = tuple(binary(v) for v in bounds["wide_threshold_interval"])
        self.equity_cache = {}
        self.operations = {"state_evaluations": 0, "positive_equity_cache_misses": 0,
                           "controller_evaluations": 0, "fixed_point_bisections": 0,
                           "bisection_function_evaluations": 0, "backward_calls": 0}
        self.initialization_cost = {"wall_seconds": time.perf_counter()-started,
                                    "process_cpu_seconds": time.process_time()-cpu_started}

    def analytic_domain(self, bounds):
        ref = self.reference
        cl, ch = self.wide
        xmin = binary(bounds["active_x_interval"][0])
        second_coefficient = ref.eta*(ref.eta+ref.gamma)*ref.positive
        q_raw = ((1+ref.gamma)*ref.b*mp.exp(cl)
                 +min(second_coefficient, mp.mpf(0))*mp.exp(ref.eta*ch))
        rho = ref.rho(ch)
        n_upper = mp.exp(-ref.gamma*(xmin-ch))/rho
        mn_upper = ref.gamma**2*n_upper/(rho**2*q_raw)
        mb_upper = ref.b*mp.exp(ch)*ref.gamma/(rho*q_raw)
        low = ref.cost(ch, "stationary")
        high = ref.cost(cl, "stationary")
        return {"q_raw_exact_shape": q_raw, "rho_lower_exact_shape": rho,
                "N_upper_exact_shape": n_upper, "M_N_upper_exact_shape": mn_upper,
                "M_b_upper_exact_shape": mb_upper,
                "wide_cost_low_exact_shape": low, "wide_cost_high_exact_shape": high,
                "sigmoid_low_exact_binary": self.cost_low,
                "sigmoid_high_exact_binary_sum": self.cost_low+self.delta,
                "binary_sigmoid_low_margin": self.cost_low-low,
                "binary_sigmoid_high_margin": high-self.cost_low-self.delta,
                "returned_Q_min_slack": q_raw-binary(bounds["Q_min"]),
                "returned_N_max_slack": binary(bounds["N_max"])-n_upper,
                "returned_M_N_slack": binary(bounds["M_N"])-mn_upper,
                "returned_M_b_slack": binary(bounds["M_b"])-mb_upper,
                "b0_exact_shape": ref.b, "gamma_exact_shape": ref.gamma,
                "eta_exact_shape": ref.eta,
                "positive_homogeneous_exact_shape": ref.positive}

    def q_materialized(self, gains, bounds):
        return self.lipschitz_sigmoid*(binary(gains["g_E"])*binary(bounds["N_max"])
                                      +binary(gains["g_N"])*binary(bounds["M_N"]))

    def state(self, threshold, x):
        ref = self.reference
        c, x = mp.mpf(threshold), mp.mpf(x)
        if not self.wide[0] <= c <= self.wide[1] or not x > c:
            raise ValueError("Independent state left the declared wide active branch")
        if x not in self.equity_cache:
            self.equity_cache[x] = ref.extension(x)
            self.operations["positive_equity_cache_misses"] += 1
        self.operations["state_evaluations"] += 1
        hit = mp.exp(-ref.gamma*(x-c))
        rho = ref.rho(c)
        derivative = ref.derivative(c)
        cost = ref.cost(c, "stationary")
        value = self.equity_cache[x]+derivative*hit/ref.gamma
        risk = hit/rho
        q = ((1+ref.gamma)*ref.b*mp.exp(c)
             +ref.eta*(ref.eta+ref.gamma)*ref.positive*mp.exp(ref.eta*c))
        risk_cost = -ref.gamma**2*risk/(rho**2*q)
        return {"threshold": c, "x": x, "cost": cost, "value": value, "risk": risk,
                "value_cost_derivative": -risk, "risk_cost_derivative": risk_cost,
                "physical_boundary": ref.b*mp.exp(c), "rho": rho, "Q": q,
                "active_gap": x-c}

    def controller(self, H_row, w, gains, threshold, x):
        state = self.state(threshold, x)
        linear = mp.fsum(binary(a)*binary(b) for a, b in zip(H_row, w))
        g_e, g_n = binary(gains["g_E"]), binary(gains["g_N"])
        logit = linear+g_e*state["value"]-g_n*state["risk"]
        probability = 1/(1+mp.exp(-logit))
        output = self.cost_low+self.delta*probability
        derivative = self.delta*probability*(1-probability)*(
            g_e*state["value_cost_derivative"]-g_n*state["risk_cost_derivative"])
        self.operations["controller_evaluations"] += 1
        return {"controller_cost": output, "linear_logit_exact_binary": linear,
                "logit": logit, "probability": probability,
                "cost_minus_controller": state["cost"]-output,
                "controller_cost_derivative": derivative, "state": state}

    def solve_fixed_point(self, H_row, w, gains, x):
        started, cpu_started = time.perf_counter(), time.process_time()
        left, right = self.wide
        self.operations["fixed_point_bisections"] += 1
        trace = []

        def evaluate(c):
            self.operations["bisection_function_evaluations"] += 1
            result = self.controller(H_row, w, gains, c, x)
            trace.append({"threshold": c, "cost_minus_controller": result["cost_minus_controller"]})
            return result

        at_left, at_right = evaluate(left), evaluate(right)
        if not (at_left["cost_minus_controller"] > 0 and at_right["cost_minus_controller"] < 0):
            failure = ArithmeticError("Independent padded fixed-point bracket failed")
            failure.evidence = {"initial_left": at_left, "initial_right": at_right,
                                "partial_trace": trace}
            raise failure
        final, converged, iterations = None, False, 0
        for iterations in range(1, 257):
            midpoint = (left+right)/2
            final = evaluate(midpoint)
            residual = final["cost_minus_controller"]
            scale = 1+abs(final["state"]["cost"])+self.delta
            if abs(residual)/scale <= mp.mpf("1e-60"):
                converged = True
                break
            if residual > 0:
                left = midpoint
            else:
                right = midpoint
        return {"method": "independent threshold-domain bracketed bisection at 80 digits",
                "initial_left": at_left, "initial_right": at_right,
                "iterations": iterations, "function_evaluations": len(trace),
                "converged": converged, "final_bracket": [left, right], "final": final,
                "residual_normalized": abs(final["cost_minus_controller"])/(
                    1+abs(final["state"]["cost"])+self.delta),
                "trace": trace, "wall_seconds": time.perf_counter()-started,
                "process_cpu_seconds": time.process_time()-cpu_started}
