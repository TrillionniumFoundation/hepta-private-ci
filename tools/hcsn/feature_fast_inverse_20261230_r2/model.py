"""Two fast value-only proposals followed by one rigorous terminal check."""
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import math
from pathlib import Path
import sys
import time

import mpmath as mp
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STRICT_PATH = HERE.parent / "feature_target_inverse_20261230_r2/solver.py"
KERNEL_PATH = HERE.parent / "calibrated_operator_r11_20261031/numerics/kernel.py"
SERVICE_PATH = HERE.parent / "hia_gaussian_fixed_20261230_r2/service.py"
PINS = {
    STRICT_PATH: "f104dfcc7aed4b8c86282a62f37875874e8fca5fbb9f06887e7098cddce4e52d",
    KERNEL_PATH: "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6",
    SERVICE_PATH: "28142085a8ccef688e4ef7a1ca914f4c8b9a1854216b1a4c43d355026770b908",
}
for path, digest in PINS.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Frozen dependency changed: " + str(path))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


S = load("hcsn_fast_inverse_strict", STRICT_PATH)
SERVICE = load("hcsn_fast_inverse_service", SERVICE_PATH)
TOLERANCE = "1e-10"


class Budget:
    def __init__(self, maximum_strict=60, maximum_fast=40, maximum_seconds=180.):
        self.started = time.perf_counter()
        self.maximum_strict, self.maximum_fast = maximum_strict, maximum_fast
        self.maximum_seconds = maximum_seconds
        self.strict_requests = self.fast_requests = 0

    def check(self):
        if time.perf_counter() - self.started > self.maximum_seconds:
            raise RuntimeError("Frozen scientific time budget exhausted")

    def request(self, kind):
        self.check()
        attribute = kind + "_requests"
        limit = self.maximum_strict if kind == "strict" else self.maximum_fast
        count = getattr(self, attribute)
        if count >= limit:
            raise RuntimeError("Frozen " + kind + " request budget exhausted")
        setattr(self, attribute, count + 1)


class StrictOracle(S.Oracle):
    def __init__(self, budget):
        self.global_budget = budget
        self.attempt_log = []
        super().__init__(maximum_calls=budget.maximum_strict,
                         maximum_seconds=budget.maximum_seconds, started=budget.started)

    def observe(self, z, purpose):
        self.global_budget.request("strict")
        started = time.perf_counter()
        record = {"purpose": purpose, "coordinates": list(map(str, z)), "status": "started"}
        self.attempt_log.append(record)
        try:
            result = super().observe(z, purpose)
            record["status"] = "completed"
            return result
        except Exception as error:
            record.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            record["seconds"] = time.perf_counter() - started


def physical_theta(z):
    with localcontext() as context:
        context.prec = 160
        eta = [Decimal(c) + Decimal(s) * Decimal(v)
               for c, s, v in zip(S.C.DESIGN["center"], S.C.DESIGN["coordinate_scales"], z)]
    return eta[:6] + [Decimal(S.C.DESIGN["fixed_maturity"]),
                      Decimal(S.C.DESIGN["fixed_coupon"]), eta[6]]


class FastObserver:
    """Frozen R11 value path; zero tangent dimension and no target truth access."""
    def __init__(self, mode, budget, *, observation_bias=None):
        if mode not in ("r11_binary64", "r11_hia_gaussian"):
            raise ValueError("Unknown fast observation mode")
        self.mode, self.budget = mode, budget
        bias_values = S.ZERO if observation_bias is None else S.vector(observation_bias)
        self.observation_bias = np.asarray(bias_values, dtype=np.float64)
        if not np.all(np.isfinite(self.observation_bias)):
            raise ValueError("Seven finite observation biases required")
        self.kernel = load("hcsn_fast_inverse_kernel_" + mode + "_" + str(id(self)), KERNEL_PATH)
        self.native = SERVICE.ServiceGaussian(SERVICE_PATH.parent) if mode == "r11_hia_gaussian" else None
        self.calls, self.cdf_calls, self.logcdf_calls = [], 0, 0
        self.attempt_log = []
        self.maximum_abs_gaussian_argument = 0.
        self.kernel.Phi, self.kernel.logPhi = self.phi, self.logphi

    def _value(self, argument, logarithm):
        value = float(argument.v)
        self.maximum_abs_gaussian_argument = max(self.maximum_abs_gaussian_argument, abs(value))
        if logarithm:
            self.logcdf_calls += 1
        else:
            self.cdf_calls += 1
        if self.native is None:
            result = self.kernel.log_ndtr(value) if logarithm else self.kernel.ndtr(value)
        else:
            result = self.native.evaluate(value)
            if logarithm:
                if result <= 0:
                    raise ValueError("Native CDF is not positive for log-CDF")
                result = math.log(result)
        return self.kernel.Dual(result, np.empty(0, dtype=np.float64))

    def phi(self, value):
        return self._value(value, False)

    def logphi(self, value):
        return self._value(value, True)

    def observe(self, z, purpose):
        z = S.vector(z)
        if not S.in_box(z):
            raise ValueError("Fast observation point must remain in the proved box")
        self.budget.request("fast")
        started = time.perf_counter()
        before_cdf, before_log = self.cdf_calls, self.logcdf_calls
        attempt = {"purpose": purpose, "coordinates": list(z), "status": "started"}
        self.attempt_log.append(attempt)
        try:
            params = [self.kernel.Dual(float(v), np.empty(0, dtype=np.float64))
                      for v in physical_theta(z)]
            model = self.kernel.FullHX(params)
            cache, values = {}, []
            for item in S.C.DESIGN["observations"]:
                asset = item["asset"]
                if asset not in cache:
                    x = self.kernel.log(model.b.coerce(float(asset)) / model.b)
                    if not x.v > .002:
                        raise ValueError("Fast observation must remain in the raw continuation branch")
                    equity = model.raw_equity(x)
                    if not equity.v > 0:
                        raise ValueError("Fast observation equity is not positive")
                    first, discounted = model.first_hit(x, model.m)
                    cache[asset] = ((equity / (equity + model.b)).v, first.v, discounted.v)
                values.append(cache[asset][S.C.M.CHANNELS.index(item["channel"])])
            result = np.asarray(values, dtype=np.float64) + self.observation_bias
            if not np.all(np.isfinite(result)):
                raise ValueError("Non-finite fast observation")
            self.calls.append({
                "purpose": purpose, "coordinates": list(z), "values": result.tolist(),
                "model_constructions": 1, "distinct_asset_evaluations": len(cache),
                "cdf_calls": self.cdf_calls - before_cdf, "logcdf_calls": self.logcdf_calls - before_log,
                "seconds": time.perf_counter() - started,
            })
            return result
        except Exception as error:
            attempt.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            if attempt["status"] == "started":
                attempt["status"] = "completed"
            attempt.update(seconds=time.perf_counter() - started,
                           cdf_calls=self.cdf_calls-before_cdf,
                           logcdf_calls=self.logcdf_calls-before_log)


class HybridInverse:
    def __init__(self, strict_engine, fast_observer):
        self.strict, self.fast = strict_engine, fast_observer
        self.A = np.asarray(S.C.DESIGN["preconditioner"], dtype=np.float64)
        self.center_fast = None
        self.last_result = None

    def solve(self, target, *, tolerance=TOLERANCE):
        self.last_result = None
        target = S.vector(target)
        tolerance = S.real_decimal(tolerance)
        if Decimal(tolerance) <= 0:
            raise ValueError("Positive finite tolerance required")
        started = time.perf_counter()
        before_strict, before_fast = len(self.strict.oracle.calls), len(self.fast.calls)
        gate = self.strict.admission(target)
        row = {
            "mode": self.fast.mode, "target": list(target), "tolerance": tolerance,
            "admission": gate, "trace": [], "applied": False, "initial": list(S.ZERO),
            "truth_access": False,
        }
        self.last_result = row
        if gate["status"] != "admitted":
            row.update(status=gate["status"], updates=0, new_strict_calls=0,
                       new_fast_calls=0, seconds=time.perf_counter() - started)
            return row
        z = S.ZERO
        numeric_target = np.asarray(target, dtype=np.float64)
        for step in range(2):
            self.fast.budget.check()
            try:
                if step == 0:
                    if self.center_fast is None:
                        self.center_fast = self.fast.observe(S.ZERO, "shared_fast_center")
                    values = self.center_fast
                else:
                    values = self.fast.observe(z, "proposal_step")
                delta = self.A @ (numeric_target - values)
                numeric_proposal = np.asarray(z, dtype=np.float64) + delta
                proposed = S.vector(numeric_proposal)
                admitted = S.in_box(proposed)
            except ValueError as error:
                row.update(status="fast_proposal_failed", error=str(error), updates=step,
                           new_strict_calls=len(self.strict.oracle.calls) - before_strict,
                           new_fast_calls=len(self.fast.calls) - before_fast,
                           seconds=time.perf_counter() - started)
                return row
            row["trace"].append({
                "step": step + 1, "input_coordinates": list(z), "approximate_values": values.tolist(),
                "numeric_update": delta.tolist(), "proposed_coordinates": list(proposed),
                "proposal_in_box": admitted,
            })
            if not admitted:
                row.update(status="proposal_outside_box", updates=step + 1, candidate=list(proposed),
                           new_strict_calls=len(self.strict.oracle.calls) - before_strict,
                           new_fast_calls=len(self.fast.calls) - before_fast,
                           seconds=time.perf_counter() - started)
                return row
            z = proposed
        exact_values = self.strict.oracle.observe(z, "hybrid_terminal")
        _, residual = self.strict.residual(target, exact_values)
        bound = (S.norm_upper(residual) / (1 - self.strict.q)).b
        accepted = bool(bound <= mp.iv.mpf(tolerance).a)
        row.update({
            "status": "accepted" if accepted else "rejected_by_strict_residual",
            "applied": accepted, "updates": 2, "candidate": list(z),
            "committed_coordinates": list(z) if accepted else list(S.ZERO),
            "canonical_theta": [str(v) for v in physical_theta(z)] if accepted else None,
            "strict_value_enclosures": [str(v) for v in exact_values],
            "preconditioned_residual_enclosures": [str(v) for v in residual],
            "root_distance_upper": str(bound), "root_distance_simple_upper": S.simple_upper(bound),
            "new_strict_calls": len(self.strict.oracle.calls) - before_strict,
            "new_fast_calls": len(self.fast.calls) - before_fast,
            "seconds": time.perf_counter() - started,
        })
        return row
