"""Four frozen contractions of one existing direction; no parameter proposals."""
import time

import numpy as np

PRODUCTS = (
    ("Fh_d", (3976, 75), (75,), (3976,), 298200),
    ("Ch_d", (104, 75), (75,), (104,), 7800),
    ("Dht_d", (104, 75), (75,), (104,), 7800),
    ("Q_correction", (994, 26), (26, 4), (994, 4), 103376),
)


class Contractions:
    def __init__(self, cost, retained, partial):
        self.cost, self.retained, self.partial = cost, retained, partial
        self.operations, self.product_index = [], 0
        partial["operations"] = self.operations

    def add(self, name, amount):
        self.cost[name] = self.cost.get(name, 0) + amount

    def keep(self, name, value):
        began, cpu = time.perf_counter(), time.process_time()
        array = np.asarray(value, dtype=np.float64).copy(order="C")
        self.retained[name] = array
        self.add("new_retained_raw_array_bytes", array.nbytes)
        self.add("capture_wall_seconds", time.perf_counter() - began)
        self.add("capture_CPU_seconds", time.process_time() - cpu)
        began, cpu = time.perf_counter(), time.process_time()
        self.add("output_finite_check_positions", array.size)
        try:
            if not np.isfinite(array).all():
                raise ArithmeticError("nonfinite original-direction diagnostic return")
        finally:
            self.add("output_finite_check_wall_seconds", time.perf_counter() - began)
            self.add("output_finite_check_CPU_seconds", time.process_time() - cpu)
        return array

    def execute(self, name, kind, function, count, counter):
        self.partial["stage"] = name
        entry = {"name": name, "kind": kind, "charged_positions": count, "status": "ATTEMPTED"}
        self.operations.append(entry)
        self.add(kind + "_attempts", 1)
        self.add(counter, count)
        began, cpu = time.perf_counter(), time.process_time()
        try:
            value = function()
            entry["status"] = "RETURNED"
            self.add(kind + "_returns", 1)
        except BaseException as error:
            entry.update({"status": "FAILED", "error_type": type(error).__name__, "error": str(error)})
            raise
        finally:
            entry["wall_seconds"] = time.perf_counter() - began
            entry["CPU_seconds"] = time.process_time() - cpu
            self.add(kind + "_wall_seconds", entry["wall_seconds"])
            self.add(kind + "_CPU_seconds", entry["CPU_seconds"])
        return self.keep(name, value)

    def product(self, name, left, right):
        if self.product_index >= 4:
            raise RuntimeError("no extra direction contraction permitted")
        wanted, left_shape, right_shape, output_shape, count = PRODUCTS[self.product_index]
        if (name, left.shape, right.shape) != (wanted, left_shape, right_shape):
            raise ValueError("frozen matrix order and complete shapes differ")
        self.product_index += 1
        value = self.execute(name, "matrix", lambda: left @ right, count, "matrix_scalar_multiplies")
        if value.shape != output_shape:
            raise ArithmeticError("unexpected frozen matrix result shape")
        return value

    def multiply(self, name, left, right, count):
        value = self.execute(name, "elementwise_multiply", lambda: left * right, count, "other_scalar_multiplies")
        if value.size != count:
            raise ArithmeticError("frozen elementwise output size differs")
        return value

    def total(self, name, value, axis=None):
        return self.execute(name, "reduce_sum", lambda: np.sum(value, axis=axis), value.size, "reduction_positions")

    def dot(self, name, left, right):
        if left.shape != (3976,) or right.shape != (3976,):
            raise ValueError("exact saved-residual dot shape required")
        self.add("reduction_positions", 3976)
        return self.execute(name, "dot", lambda: np.dot(left, right), 3976, "other_scalar_multiplies")


def diagnose(original, point, cost, retained, partial):
    began, cpu = time.perf_counter(), time.process_time()
    op = Contractions(cost, retained, partial)
    try:
        q, u = original["target_scale"], original["output_scale"]
        op.add("unit_positive_check_positions", 8)
        if np.any(q <= 0) or np.any(u <= 0):
            raise ArithmeticError("original frozen positive units required")
        direction = original["direction"]
        direct = op.product("Fh_d", original["Fh"], direction)
        head_projection = op.product("Ch_d", original["Ch"].reshape(104, 75), direction)
        residual_head = op.product("Dht_d", original["Dh"].T, direction)
        joint = op.execute("head_correction_sum", "elementwise_add", lambda: head_projection + residual_head,
            104, "add_subtract_positions")
        correction = op.product("Q_correction", original["Qa"], joint.reshape(26, 4))
        slope = op.execute("residual_direction", "elementwise_subtract", lambda: direct - correction.ravel(),
            3976, "add_subtract_positions")
        ratio = op.execute("frozen_q_over_u", "elementwise_divide", lambda: q / u, 4, "scalar_divisions")
        weights = op.multiply("risk_weights", ratio, ratio, 4)
        residual = original["r"].reshape(994, 4)
        derivative = slope.reshape(994, 4)
        weighted = op.multiply("weighted_data_residual", residual[:512], weights, 2048)
        risk_products = op.multiply("risk_baseline_products", weighted, residual[:512], 2048)
        slope_products = op.multiply("risk_slope_products", weighted, derivative[:512], 2048)
        risk = op.total("risk_per_view_family", risk_products.reshape(2, 256, 2, 2), axis=(1, 3))
        risk_half = op.total("risk_half_directional", slope_products.reshape(2, 256, 2, 2), axis=(1, 3))
        risk_slope = op.multiply("risk_directional", risk_half, 2.0, 4)
        mesh_products = op.multiply("mesh_baseline_products", residual[512:768], residual[512:768], 1024)
        mesh_slope_products = op.multiply("mesh_slope_products", residual[512:768], derivative[512:768], 1024)
        mesh = op.total("mesh_baseline", mesh_products)
        mesh_half = op.total("mesh_half_directional", mesh_slope_products)
        mesh_slope = op.multiply("mesh_directional", mesh_half, 2.0, 1)
        op.add("same_point_saved_residual_J_reductions", 1)
        j = op.dot("saved_residual_J", original["r"], original["r"])
        op.add("same_point_J_directional_reductions", 1)
        j_half = op.dot("saved_residual_J_half_directional", original["r"], slope)
        j_slope = op.multiply("saved_residual_J_directional", j_half, 2.0, 1)
        op.add("protected_baseline_components", 5)
        op.add("protected_directional_components", 5)
        if op.product_index != 4:
            raise RuntimeError("all four prescribed contractions required")
        before, endpoint = point["original_initial"], point["original_endpoint"]
        summaries = []
        for view in range(2):
            for family, label in enumerate(("L", "N")):
                summaries.append(summarize(f"view{view}_{label}", float(risk[view, family]),
                    float(risk_slope[view, family]), before["risk_per_view_family"][view][family],
                    endpoint["risk_per_view_family"][view][family], op))
        summaries.append(summarize("weighted_mesh", float(mesh), float(mesh_slope), before["mesh"], endpoint["mesh"], op))
        total = summarize("total_J", float(j), float(j_slope), before["J"], endpoint["J"], op)
        cached = point["original_direction"]["gradient_dot"]
        op.add("metadata_scalar_formula_operations", 1)
        partial.update({"status": "RAW_APPROXIMATE_DIRECTIONAL_DIAGNOSTIC" if all(item["identity_check"] for item in [*summaries, total]) else "IDENTITY_UNRESOLVED",
            "protected_components": summaries, "total_J": total, "original_cached_gradient_dot": cached,
            "raw_J_directional_minus_cached_gradient_dot": float(j_slope) - cached,
            "interval_certificate": False, "strict_cause_identified": False,
            "head_corrected_or_refit": False, "new_directions": 0, "new_candidates": 0, "future_queries": 0,
            "old_qr_estimates_are_not_risk_gradient_error_bounds": True})
        return partial
    finally:
        op.add("diagnostic_wall_seconds", time.perf_counter() - began)
        op.add("diagnostic_CPU_seconds", time.process_time() - cpu)


def summarize(name, baseline, directional, original, endpoint, op):
    # These finite scalar operations are descriptive. They never change an array,
    # select a point, certify a sign or create a candidate.
    gap = baseline - original
    tolerance = 2e-12 + 2e-11 * max(abs(baseline), abs(original))
    identity = abs(gap) <= tolerance
    endpoint_change = endpoint - original
    raw_sign = "RAW_POSITIVE" if directional > 0 else "RAW_NEGATIVE" if directional < 0 else "RAW_ZERO_NOT_MATHEMATICAL_ZERO"
    ratio = directional / baseline if baseline > 0 else None
    if not identity:
        relation = "IDENTITY_UNRESOLVED"
    elif endpoint_change > 0 and directional > 0:
        relation = "RAW_INITIAL_SLOPE_AND_ORIGINAL_ENDPOINT_BOTH_INCREASE"
    elif endpoint_change > 0 and directional < 0:
        relation = "RAW_INITIAL_SLOPE_AND_ORIGINAL_ENDPOINT_HAVE_DIFFERENT_SIGNS"
    elif directional == 0:
        relation = "RAW_ZERO_UNRESOLVED"
    else:
        relation = "OTHER_DESCRIPTIVE_SIGN_PAIR"
    # Charge a fixed conservative 24 scalar operations, including comparisons,
    # abs/max and the optional division, per component; at most 145 per point.
    op.add("metadata_scalar_formula_operations", 24)
    return {"name": name, "saved_residual_baseline": baseline, "original_baseline": original,
        "identity_absolute_error": abs(gap), "identity_tolerance": tolerance, "identity_check": bool(identity),
        "original_endpoint": endpoint, "original_endpoint_change": endpoint_change,
        "raw_directional": directional, "raw_sign_NOT_CERTIFIED": raw_sign,
        "raw_directional_over_baseline": ratio, "relation_NOT_A_CAUSAL_CERTIFICATE": relation}
