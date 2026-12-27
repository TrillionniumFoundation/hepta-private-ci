"""Frozen 27-coordinate tanh family and matrix-free derivative interfaces.

No evaluation occurs on import. The driver requires an external frozen GO
manifest before calling any scientific function in this module.
"""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time

import numpy as np


class BudgetExceeded(RuntimeError):
    pass


class SnapshotMismatch(ValueError):
    pass


class Ledger:
    """Count attempted work, executed oracle calls and inclusive operation time."""

    def __init__(self, maximum_calls):
        self.maximum_calls = int(maximum_calls)
        self.total_oracle_calls = 0
        self.counts = {}
        self.seconds = {}
        self.phase_seconds = {}

    def add(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + int(amount)

    @contextmanager
    def operation(self, name, rows=0):
        self.add(name + "_attempts")
        if self.total_oracle_calls >= self.maximum_calls:
            self.add("budget_rejections")
            raise BudgetExceeded("declared oracle-call budget exhausted")
        self.total_oracle_calls += 1
        self.add(name + "_calls")
        if rows:
            self.add(name + "_input_rows", rows)
        started = time.perf_counter()
        try:
            yield
        finally:
            self.seconds[name] = self.seconds.get(name, 0.0) + (
                time.perf_counter() - started
            )

    @contextmanager
    def phase(self, name):
        started = time.perf_counter()
        try:
            yield
        finally:
            self.phase_seconds[name] = self.phase_seconds.get(name, 0.0) + (
                time.perf_counter() - started
            )

    def snapshot(self):
        return {
            "maximum_oracle_calls": self.maximum_calls,
            "total_oracle_calls": self.total_oracle_calls,
            "counts": dict(self.counts),
            "operation_seconds_inclusive": dict(self.seconds),
            "phase_seconds_inclusive": dict(self.phase_seconds),
            "timing_note": "Nested/inclusive timings are not to be summed.",
        }


def vector(value, length, label):
    out = np.asarray(value, dtype=np.float64)
    if out.shape != (length,) or not np.all(np.isfinite(out)):
        raise ValueError(label + " must be a finite vector of declared length")
    return out


def unpack(theta):
    theta = vector(theta, 27, "parameter")
    return theta[:15].reshape(3, 5), theta[15:24].reshape(3, 3), theta[24:]


def pack(U, V, bias):
    return np.concatenate((U.reshape(-1), V.reshape(-1), bias))


def require_same_snapshot(left, right):
    if left.snapshot != right.snapshot:
        raise SnapshotMismatch("target and protection linearizations differ")


class Linearization:
    """A fixed-point JVP/VJP; it never creates an output-by-parameter matrix."""

    def __init__(self, theta, rows, model, purpose):
        self.ledger = model.ledger
        self.purpose = purpose
        self.rows = tuple(rows)
        self.z = model.z[list(rows)].copy()
        self.theta = vector(theta, 27, "parameter").copy()
        self.snapshot = hashlib.sha256(
            model.identity.encode("ascii") + self.theta.tobytes()
        ).hexdigest()
        with self.ledger.operation("linearization_build", rows=len(rows)):
            U, V, bias = unpack(self.theta)
            self.V = V.copy()
            self.hidden = np.tanh(self.z @ U.T)
            self.slope = 1.0 - self.hidden * self.hidden
            self.value = (self.hidden @ V.T + bias).reshape(-1)
        for item in (self.theta, self.z, self.V, self.hidden, self.slope, self.value):
            item.setflags(write=False)
        self.output_size = 3 * len(rows)

    def jvp(self, direction):
        direction = vector(direction, 27, "JVP direction")
        with self.ledger.operation("jvp", rows=len(self.rows)):
            dU, dV, db = unpack(direction)
            dh = (self.z @ dU.T) * self.slope
            result = dh @ self.V.T + self.hidden @ dV.T + db
            return result.reshape(-1)

    def vjp(self, seed):
        seed = vector(seed, self.output_size, "VJP seed")
        with self.ledger.operation("vjp", rows=len(self.rows)):
            weights = seed.reshape(len(self.rows), 3)
            dV = weights.T @ self.hidden
            dU = ((weights @ self.V) * self.slope).T @ self.z
            db = weights.sum(axis=0)
            return pack(dU, dV, db)


class TanhFamily:
    def __init__(self, z, base_logits, groups, ledger):
        self.z = np.asarray(z, dtype=np.float64).copy()
        self.base_logits = np.asarray(base_logits, dtype=np.float64).copy()
        self.groups = np.asarray(groups, dtype=np.int64).copy()
        if self.z.shape != (7, 5) or self.base_logits.shape != (7, 12):
            raise ValueError("qualification requires seven fixed artificial input rows")
        if not np.array_equal(self.groups, np.arange(12) % 3):
            raise ValueError("unexpected inherited vocabulary grouping")
        if not np.isfinite(self.z).all() or not np.isfinite(self.base_logits).all():
            raise ValueError("non-finite frozen inputs")
        self.all_rows = tuple(range(7))
        self.target_rows = tuple(range(1, 7))
        self.ledger = ledger
        self.identity = hashlib.sha256(
            self.z.tobytes() + self.base_logits.tobytes() + self.groups.tobytes()
        ).hexdigest()
        for item in (self.z, self.base_logits, self.groups):
            item.setflags(write=False)

    def evaluate(self, theta, rows, purpose):
        with self.ledger.operation("forward", rows=len(rows)):
            self.ledger.add("forward_" + purpose)
            U, V, bias = unpack(theta)
            return (np.tanh(self.z[list(rows)] @ U.T) @ V.T + bias).reshape(-1)

    def linearize(self, theta, rows, purpose):
        return Linearization(theta, rows, self, purpose)

    def bounds(self, theta0, radius):
        """Whole-ball analytic formulas, evaluated in ordinary binary64."""
        with self.ledger.operation("analytic_bound_evaluation"):
            _, V0, _ = unpack(theta0)
            # Frobenius norm is an upper bound for the needed operator norm.
            v_upper = float(np.linalg.norm(V0, "fro") + radius)
            z_norms = np.linalg.norm(self.z, axis=1)
            a_squared = 3.0 + v_upper**2 * z_norms**2 + 1.0
            second = z_norms + 4.0 / (3.0 * np.sqrt(3.0)) * v_upper * z_norms**2
            return {
                "protection_jacobian_lipschitz": float(second[0]),
                "target_jacobian_lipschitz": float(np.linalg.norm(second[1:])),
                "target_jacobian_norm_upper": float(np.sqrt(a_squared[1:].sum())),
                "protection_smallest_row_singular_lower": 1.0,
                "radius": float(radius),
                "rounding_scope": "analytic real formulas; evaluated F64, not intervals",
            }


def load_frozen_input(path, protocol, ledger):
    with ledger.phase("input_loading"):
        raw = path.read_bytes()
        expected = protocol["source_binding"]["fixture_sha256"]
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            raise ValueError("inherited fixture bytes differ from frozen protocol")
        fixture = json.loads(raw)[protocol["source_binding"]["fixture_case_index"]]
        artificial_path = Path(__file__).resolve().parent / "ARTIFICIAL_INPUTS.json"
        artificial_raw = artificial_path.read_bytes()
        if hashlib.sha256(artificial_raw).hexdigest() != protocol["source_binding"]["artificial_inputs_sha256"]:
            raise ValueError("artificial input bytes differ from frozen protocol")
        artificial = json.loads(artificial_raw)
        numerators = np.asarray(artificial["z_numerators"], dtype=np.int64)
        if numerators.shape != (7, 5) or artificial["z_denominator"] != 2:
            raise ValueError("undeclared artificial input geometry")
        if artificial["protected_row"] != 0 or artificial["target_rows"] != list(range(1, 7)):
            raise ValueError("undeclared target/protection row order")
        if artificial["base_logits_rule"] != "all zeros" or artificial["base_logits_shape"] != [7, 12]:
            raise ValueError("undeclared artificial base logits")
        z = numerators.astype(np.float64) / 2.0
        base = np.zeros((7, 12), dtype=np.float64)
        theta0 = vector(fixture["theta0"], 27, "inherited initialization").copy()
        groups = np.asarray(artificial["groups"], dtype=np.int64)
        return z, base, groups, theta0, actual


def construct_case(case_spec, protocol, frozen_input, ledger):
    """A single fixed witness rule; never searches for a successful target."""
    z, base, groups, inherited, input_hash = frozen_input
    model = TanhFamily(z, base, groups, ledger)
    if case_spec["initialization"] == "frozen_fixture_theta0":
        theta0 = inherited.copy()
    elif case_spec["initialization"] == "all_zero":
        theta0 = np.zeros(27, dtype=np.float64)
    else:
        raise ValueError("undeclared case initialization")
    with ledger.phase(case_spec["name"] + ".witness_construction"):
        protected = model.evaluate(theta0, (0,), "witness_parent_protection")
        U0, V0, _ = unpack(theta0)
        amplitude = protocol["witness_rule"]["amplitude"]
        U = U0 + amplitude * np.arange(-7, 8, dtype=np.float64).reshape(3, 5) / 14.0
        V = V0 + amplitude * np.arange(-4, 5, dtype=np.float64).reshape(3, 3) / 8.0
        temporary = pack(U, V, np.zeros(3, dtype=np.float64))
        bias = protected - model.evaluate(temporary, (0,), "witness_bias_compensation")
        witness = pack(U, V, bias)
        target = model.evaluate(witness, model.target_rows, "witness_target")
        witness_protection = model.evaluate(witness, (0,), "witness_protection_check")
    return {
        "name": case_spec["name"],
        "model": model,
        "theta0": theta0,
        "target": target,
        "protected": protected,
        "witness": witness,
        "witness_protection_residual": float(np.linalg.norm(witness_protection - protected)),
        "witness_edit_norm": float(np.linalg.norm(witness - theta0)),
        "source_fixture_sha256": input_hash,
        "artificial_inputs_sha256": protocol["source_binding"]["artificial_inputs_sha256"],
    }


def fixed_readout_baseline(model, theta0, target, protected, protocol):
    """Fixed-U target least squares with hard protection and minimum edit."""
    started = time.perf_counter()
    U0, V0, b0 = unpack(theta0)
    with model.ledger.operation("baseline_hidden_features", rows=len(model.z)):
        design = np.column_stack((np.tanh(model.z @ U0.T), np.ones(len(model.z))))
    current = model.evaluate(theta0, model.all_rows, "baseline_parent").reshape(len(model.z), 3)
    if np.linalg.norm(current[0] - protected) > protocol["solver"]["protection_l2_tolerance"]:
        raise ValueError("baseline parent is not the declared protected state")
    with model.ledger.operation("baseline_protection_nullspace_svd"):
        _, protection_singular, right = np.linalg.svd(design[:1], full_matrices=True)
        nullspace = right[1:].T
        target_design = design[1:] @ nullspace
    with model.ledger.operation("baseline_svd_least_squares"):
        coefficients, _, rank, singular = np.linalg.lstsq(
            target_design, target.reshape(len(model.target_rows), 3) - current[1:],
            rcond=protocol["baseline"]["rcond"]
        )
        delta = nullspace @ coefficients
    candidate = pack(U0.copy(), V0 + delta[:3].T, b0 + delta[3])
    actual = model.evaluate(candidate, model.all_rows, "baseline_actual_replay").reshape(len(model.z), 3)
    target_residual = float(np.linalg.norm(actual[1:].reshape(-1) - target))
    protection_residual = float(np.linalg.norm(actual[0] - protected))
    edit_norm = float(np.linalg.norm(candidate - theta0))
    settings = protocol["solver"]
    return {
        "name": protocol["baseline"]["name"],
        "theta": candidate.tolist(),
        "rank": int(rank),
        "rank_meaning": "target design after exact fixed-U protection",
        "singular_values": singular.tolist(),
        "protection_design_singular_values": protection_singular.tolist(),
        "protection_nullspace_dimension_per_output": 3,
        "target_residual_l2": target_residual,
        "protection_residual_l2": protection_residual,
        "physical_edit_norm": edit_norm,
        "inside_same_parameter_ball": edit_norm <= settings["parameter_ball_radius"],
        "endpoint_and_protection_met": (
            target_residual <= settings["target_l2_tolerance"]
            and protection_residual <= settings["protection_l2_tolerance"]
        ),
        "wall_seconds_including_verification": time.perf_counter() - started,
        "global_scope": "least target error under hard protection, then minimum-norm readout edit at fixed U; not a global all-parameter optimum",
    }
