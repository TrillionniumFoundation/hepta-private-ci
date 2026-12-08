"""Capture each attempted operation before later diagnostics; no model fits."""
import time

import numpy as np

TOLERANCE = 2e-12


class Operations:
    def __init__(self, cost, arrays, record, caps=None):
        self.cost, self.arrays, self.record = cost, arrays, record
        self.events = []
        self.caps = caps or {}
        record["operations"] = self.events

    def add(self, name, amount):
        if name in self.caps and self.cost.get(name, 0) + amount > self.caps[name]:
            self.record["cap_refusal"] = {"counter": name, "before": self.cost.get(name, 0),
                "requested_increment": amount, "maximum": self.caps[name]}
            raise RuntimeError("frozen operation cap refused before calculation: " + name)
        self.cost[name] = self.cost.get(name, 0) + amount

    def call(self, name, kind, function, positions=0, counter=None):
        event = {"name": name, "kind": kind, "status": "ATTEMPTED", "charged_positions": positions}
        self.events.append(event)
        self.record["active_operation"] = name
        began, cpu = time.perf_counter(), time.process_time()
        try:
            self.add(kind + "_attempts", 1)
            if counter:
                self.add(counter, positions)
            value = function()
            event["status"] = "RETURNED"
            self.add(kind + "_returns", 1)
            return value
        except BaseException as error:
            event.update({"status": "FAILED", "error_type": type(error).__name__, "error": str(error)})
            raise
        finally:
            event["wall_seconds"] = time.perf_counter() - began
            event["CPU_seconds"] = time.process_time() - cpu
            self.add(kind + "_wall_seconds", event["wall_seconds"])
            self.add(kind + "_CPU_seconds", event["CPU_seconds"])

    def keep(self, name, value):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            array = np.asarray(value).copy(order="C")
            self.arrays[name] = array  # Preserve raw return before any finite/rank test.
            self.add("captured_raw_bytes", array.nbytes)
            return array
        finally:
            self.add("capture_wall_seconds", time.perf_counter() - began)
            self.add("capture_CPU_seconds", time.process_time() - cpu)

    def finite(self, name, value):
        okay = self.call(name, "finite", lambda: np.isfinite(value).all(), value.size, "finite_positions")
        if not okay:
            raise ArithmeticError("nonfinite original operation return: " + name)
        return value

    def array(self, name, kind, function, positions=0, counter=None):
        value = self.keep(name, self.call(name, kind, function, positions, counter))
        return self.finite(name + "_finite", value)

    def mat(self, name, left, right):
        if left.ndim != 2 or right.ndim not in (1, 2) or left.shape[1] != right.shape[0]:
            raise ValueError("exact matrix multiplication shapes required")
        count = left.size * (right.shape[1] if right.ndim == 2 else 1)
        return self.array(name, "matrix", lambda: left @ right, count, "matrix_scalar_multiplies")

    def dot(self, name, left, right):
        if left.ndim != 1 or right.shape != left.shape:
            raise ValueError("exact vector dot shapes required")
        return float(self.array(name, "dot", lambda: np.dot(left, right), left.size, "dot_scalar_multiplies"))

    def norm(self, name, value):
        # Default vector Euclidean / matrix Frobenius norm; never another SVD.
        return float(self.array(name, "norm", lambda: np.linalg.norm(value), value.size, "norm_positions"))

    def element(self, name, kind, function, positions):
        return self.array(name, kind, function, positions, kind + "_positions")

    def assign(self, name, target, source):
        self.call(name, "assignment", lambda: np.copyto(target, source), source.size, "assignment_positions")

    def triangular(self, name, lower, rhs, transpose=False):
        if lower.shape != (75, 75) or rhs.shape != (75,):
            raise ValueError("fixed 75-dimensional triangular system required")
        solution = self.keep(name, np.zeros(75, dtype=np.float64))
        self.record[name + "_completed_rows"] = 0
        self.add("triangular_vector_attempts", 1)
        began, cpu = time.perf_counter(), time.process_time()
        try:
            for row in (range(74, -1, -1) if transpose else range(75)):
                left = lower[row + 1:, row] if transpose else lower[row, :row]
                right = solution[row + 1:] if transpose else solution[:row]
                partial = self.dot(name + f"_row{row:02d}_dot", left, right)
                self.add("triangular_scalar_subtractions", 1)
                self.add("triangular_scalar_divisions", 1)
                solution[row] = (rhs[row] - partial) / lower[row, row]
                self.record[name + "_completed_rows"] += 1
                self.add("triangular_rows", 1)
                self.finite(name + f"_row{row:02d}_finite", solution[row:row + 1])
            self.add("triangular_vector_returns", 1)
            return solution
        finally:
            self.add("triangular_wall_seconds", time.perf_counter() - began)
            self.add("triangular_CPU_seconds", time.process_time() - cpu)

    def backward(self, name, residual, matrix, solution, rhs, required=True):
        numerator = self.norm(name + "_residual_norm", residual)
        denominator = self.norm(name + "_matrix_norm", matrix) * self.norm(name + "_solution_norm", solution)
        denominator += self.norm(name + "_rhs_norm", rhs)
        operands = self.keep(name + "_backward_operands", np.asarray([numerator, denominator]))
        self.finite(name + "_backward_operands_finite", operands)
        self.add("scalar_metadata_operations", 4)
        value = numerator / denominator if denominator else (0.0 if numerator == 0 else float("inf"))
        self.record[name + "_backward"] = value
        if required and (not np.isfinite(value) or value > TOLERANCE):
            raise ArithmeticError(name + "_machine_backward_residual")
        return value
