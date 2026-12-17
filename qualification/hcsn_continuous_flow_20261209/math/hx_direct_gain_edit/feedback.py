"""Actual scalar feedback through the unchanged stationary HX cost interface.

The edited financial shape is fixed. Targets are supplied internal thresholds.
No target field is substituted for a field at the current fixed-point iterate.
"""
import math
import time

import numpy as np
from scipy.optimize import brentq

from hx_cost_boundary.cost_boundary import FrozenCostCell
from hx_exact_reference import Parameters
from .qp import edit_controller, feasible_exact


def sigmoid(value):
    if value >= 0:
        term = math.exp(-value)
        return 1/(1+term)
    term = math.exp(value)
    return term/(1+term)


class FixedFeedback:
    def __init__(self, source_cases, roster):
        started, cpu_started = time.perf_counter(), time.process_time()
        self.roster = roster
        spec = roster["frozen_cost_cell"]
        config = next(item for item in source_cases["configurations"]
                      if item["name"] == spec["configuration_name"])
        values = dict(source_cases["base_parameters"])
        values.update({name: config[name] for name in ("maturity", "liquidity")})
        self.parameters = Parameters(**values)
        self.config = dict(config)
        self.cell = FrozenCostCell(self.parameters, reset_gap=config["reset_gap"],
                                   delay=config["delay"], span=config["span"])
        self.epsilon = float(roster["epsilon"])
        self.q_max = float(roster["q_max"])
        self.c_narrow = tuple(float(v) for v in spec["cost_threshold_interval"])
        self.c_wide = tuple(float(v) for v in spec["padded_bound_threshold_interval"])
        self.x_interval = tuple(float(v) for v in spec["active_x_interval"])
        self.minimum_gap = float(spec["minimum_active_gap"])
        if not (-self.cell.span < self.c_wide[0] < self.c_narrow[0]
                < self.c_narrow[1] < self.c_wide[1] < 0):
            raise ValueError("Fixed negative nested threshold intervals required")
        self.cost_low = self.cell.curve(self.c_narrow[1])["stationary_cost"]
        high_source = self.cell.curve(self.c_narrow[0])["stationary_cost"]
        self.delta_cost = high_source-self.cost_low
        self.cost_high = self.cost_low+self.delta_cost
        self.lipschitz_sigmoid = self.delta_cost/4
        if not (0 < self.cost_low < self.cost_high and self.delta_cost > 0):
            raise ArithmeticError("Positive ordered binary sigmoid cost window required")
        cl, ch = self.c_wide
        c = self.cell
        second_coefficient = c.eta*(c.eta+c.gamma)*c.positive_homogeneous
        q_raw = math.fsum(((1+c.gamma)*c.boundary*math.exp(cl),
                          min(second_coefficient, 0.0)*math.exp(c.eta*ch)))
        rho_intermediate = -math.expm1(-c.r*c.tau-c.gamma*(c.a-ch))
        if not (math.isfinite(q_raw) and q_raw > 0
                and math.isfinite(rho_intermediate) and rho_intermediate > 0):
            raise ArithmeticError("Predeclared wide-domain lower bound is not positive")
        safety = float(spec["bound_safety_factor"])
        if safety != 2.0:
            raise ValueError("This frozen protocol fixes all safety factors at two")
        q_min = q_raw/safety
        n_max = safety*math.exp(-c.gamma*(self.x_interval[0]-ch))/rho_intermediate
        m_n = safety*c.gamma*c.gamma*n_max/(rho_intermediate*rho_intermediate*q_min)
        m_b = safety*c.boundary*math.exp(ch)*c.gamma/(rho_intermediate*q_min)
        if not all(math.isfinite(v) and v > 0 for v in (q_min, n_max, m_n, m_b)):
            raise ArithmeticError("Nonfinite or nonpositive analytic bound")
        self.bounds = {"q_raw_float": q_raw, "Q_min": q_min,
                       "rho_positive_intermediate": rho_intermediate,
                       "N_max": n_max, "M_N": m_n, "M_b": m_b,
                       "q_bar": self.q_max*(1-self.epsilon),
                       "cost_low": self.cost_low, "cost_high": self.cost_high,
                       "delta_cost": self.delta_cost, "L_kappa": self.lipschitz_sigmoid,
                       "cost_high_curve_before_binary_subtract_add": high_source,
                       "wide_threshold_interval": list(self.c_wide),
                       "narrow_threshold_interval": list(self.c_narrow),
                       "active_x_interval": list(self.x_interval),
                       "minimum_active_gap": self.minimum_gap,
                       "bound_safety_factor": safety}
        self.operations = {"stationary_api_calls": 0, "target_curve_calls": 0,
                           "target_state_calls": 0, "controller_evaluations": 0,
                           "outer_root_solves": 0, "backward_calls": 0}
        self.cache_start = self.cell.solve_stationary.cache_info()._asdict()
        self.initialization_cost = {"wall_seconds": time.perf_counter()-started,
                                    "process_cpu_seconds": time.process_time()-cpu_started}

    def _state(self, cost, x):
        if not self.x_interval[0] <= float(x) <= self.x_interval[1]:
            raise ValueError("Observation outside the declared active interval")
        self.operations["stationary_api_calls"] += 1
        result = self.cell.stationary(float(cost), x=float(x))
        if result["risk_derivative_status"] != "continuation":
            raise ArithmeticError("Actual stationary evaluation left the active branch")
        return result

    def prepare_targets(self, data_set):
        started, cpu_started = time.perf_counter(), time.process_time()
        features = np.array(data_set["features"], dtype=np.float64)
        states = np.array(data_set["active_states"], dtype=np.float64)
        thresholds = np.array(data_set["target_thresholds"], dtype=np.float64)
        if features.ndim != 2 or len(states) != features.shape[0] or len(thresholds) != len(states):
            raise ValueError("Incompatible supplied target data shapes")
        B, target_logits, target_records = [], [], []
        for index, (x, threshold) in enumerate(zip(states, thresholds)):
            if not self.c_narrow[0] < threshold < self.c_narrow[1]:
                raise ValueError("A supplied target is not strictly inside the fixed window")
            curve = self.cell.curve(float(threshold))
            self.operations["target_curve_calls"] += 1
            cost = curve["stationary_cost"]
            probability = (cost-self.cost_low)/self.delta_cost
            if not 0 < probability < 1:
                raise ArithmeticError("The numerical target logit is not finite")
            logit = math.log(probability)-math.log1p(-probability)
            state = self._state(cost, x)
            self.operations["target_state_calls"] += 1
            B.append([self.q_max*state["value"]/(self.lipschitz_sigmoid*self.bounds["N_max"]),
                      -self.q_max*state["risk"]/(self.lipschitz_sigmoid*self.bounds["M_N"])])
            target_logits.append(logit)
            target_records.append({"index": index, "supplied_threshold": float(threshold),
                                   "active_state": float(x), "cost_target_float": cost,
                                   "probability_float": probability, "target_logit_float": logit,
                                   "curve": curve, "actual_target_state": state,
                                   "inverse_threshold_error": abs(state["solution"]["threshold"]-float(threshold))})
        H = np.column_stack((features, np.ones(features.shape[0])))
        return {"name": data_set["name"], "target_origin": data_set["target_origin"],
                "features": features.tolist(), "H": H.tolist(), "B": B,
                "z": target_logits, "records": target_records,
                "wall_seconds": time.perf_counter()-started,
                "process_cpu_seconds": time.process_time()-cpu_started}

    def edit(self, targets, regularization):
        return edit_controller(targets["features"], targets["B"], targets["z"],
                               regularization, self.epsilon)

    def materialize_gains(self, normalized_gains):
        if not feasible_exact(normalized_gains, self.epsilon):
            raise ValueError("Edited normalized gains are outside the exact binary triangle")
        u_e, u_n = (float(v) for v in normalized_gains)
        g_e = self.q_max*u_e/(self.lipschitz_sigmoid*self.bounds["N_max"])
        g_n = self.q_max*u_n/(self.lipschitz_sigmoid*self.bounds["M_N"])
        if not all(math.isfinite(v) and v > 0 for v in (g_e, g_n)):
            raise ArithmeticError("Materialized controller gains must be finite and positive")
        return {"u_E": u_e, "u_N": u_n, "g_E": g_e, "g_N": g_n,
                "q_materialized_float_diagnostic": self.lipschitz_sigmoid*math.fsum(
                    (g_e*self.bounds["N_max"], g_n*self.bounds["M_N"]))}

    def solve_record(self, H_row, x, w, gains):
        started, cpu_started = time.perf_counter(), time.process_time()
        row, weights = np.asarray(H_row, dtype=np.float64), np.asarray(w, dtype=np.float64)
        if row.shape != weights.shape or row.ndim != 1:
            raise ValueError("One compatible full feature-plus-bias row required")
        linear = float(row@weights)
        g_e, g_n = float(gains["g_E"]), float(gains["g_N"])
        trace = []

        def evaluate(cost):
            state = self._state(cost, x)
            self.operations["controller_evaluations"] += 1
            logit = math.fsum((linear, g_e*state["value"], -g_n*state["risk"]))
            probability = sigmoid(logit)
            output = self.cost_low+self.delta_cost*probability
            derivative = self.delta_cost*probability*(1-probability)*(
                g_e*state["value_cost_derivative"]-g_n*state["risk_cost_derivative"])
            record = {"input_cost": float(cost), "controller_cost": output,
                      "logit": logit, "probability": probability,
                      "cost_minus_controller": float(cost)-output,
                      "actual_controller_derivative": derivative, "state": state}
            if not all(math.isfinite(v) for v in (output, derivative, logit)):
                raise ArithmeticError("Nonfinite actual controller evaluation")
            trace.append(record)
            return record

        self.operations["outer_root_solves"] += 1
        try:
            root, info = brentq(lambda cost: evaluate(cost)["cost_minus_controller"],
                               self.cost_low, self.cost_high, xtol=5e-13,
                               rtol=4*np.finfo(float).eps, maxiter=128,
                               full_output=True, disp=False)
            final = evaluate(root)
        except Exception as exc:
            exc.evidence = {"partial_controller_trace": trace,
                            "operations": dict(self.operations),
                            "wall_seconds": time.perf_counter()-started,
                            "process_cpu_seconds": time.process_time()-cpu_started}
            raise
        residual_scale = 1+abs(root)+self.delta_cost
        return {"returned_cost": float(root), "linear_logit_float": linear,
                "root_converged": bool(info.converged), "root_flag": str(info.flag),
                "root_iterations": int(info.iterations), "root_function_calls": int(info.function_calls),
                "controller_calls_including_final": len(trace),
                "root_residual_normalized": abs(final["cost_minus_controller"])/residual_scale,
                "final": final, "trace": trace,
                "wall_seconds": time.perf_counter()-started,
                "process_cpu_seconds": time.process_time()-cpu_started}

    def operation_receipt(self):
        after = self.cell.solve_stationary.cache_info()._asdict()
        return {"operations": dict(self.operations), "inverse_cache_start": self.cache_start,
                "inverse_cache_end": after,
                "inverse_cache_misses_delta": after["misses"]-self.cache_start["misses"],
                "inverse_cache_hits_delta": after["hits"]-self.cache_start["hits"],
                "scope": "Wrapper/API calls and unchanged inverse cache misses; not a count of every internal price primitive."}
