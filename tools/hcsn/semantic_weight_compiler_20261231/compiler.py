"""Direct inverse compilation for frozen Brownian first-passage/reset cells.

Recovered from this session's source-writing records after the temporary
environment was lost. No fitting, optimization, gradients, or GPU are used.
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import importlib.util
import json
from numbers import Integral, Real
from pathlib import Path
import shutil
import tempfile
from types import MappingProxyType
import uuid

import mpmath as mp
import numpy as np


DEFAULT_REPO = Path(__file__).resolve().parents[3]
SOURCE_PINS = {
    "reset": ("tools/hcsn/first_passage_reset_20261230_r2/model.py",
              "1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715"),
    "refractory": ("tools/hcsn/first_passage_refractory_20261230_r2/model.py",
                   "5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8"),
}
SCHEMA = "hcsn.first_passage.inverse.v1"
NAMES = ("x", "mu", "sigma", "delay")
MIN_PAIR_SEPARATION = "1e-8"
STORAGE = "little-endian IEEE-754 binary32"
STATE_RULE = "New installation and rollback require fresh origin state; no state migration."


class RejectedTarget(ValueError):
    """A target cannot be safely represented by this compiler contract."""


class StaleState(ValueError):
    """Every installation, including rollback, requires a new origin state."""


def decimal_text(value, name):
    if isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise RejectedTarget(name + " must be a finite real scalar")
    try:
        if isinstance(value, Decimal):
            d = value
        elif isinstance(value, str):
            d = Decimal(value)
        elif isinstance(value, Integral):
            d = Decimal(int(value))
        elif isinstance(value, Real):
            d = Decimal.from_float(float(value))
        else:
            raise ValueError()
    except (InvalidOperation, ValueError, TypeError, OverflowError) as error:
        raise RejectedTarget(name + " must be a finite real scalar") from error
    if not d.is_finite():
        raise RejectedTarget(name + " must be finite")
    return str(d)


def positive(value, name):
    text = decimal_text(value, name)
    if Decimal(text) <= 0:
        raise RejectedTarget(name + " must be positive")
    return text


def exact_f32(value, name, *, nonnegative=False):
    text = decimal_text(value, name)
    d = Decimal(text)
    if d < 0 or (d == 0 and not nonnegative):
        raise RejectedTarget(name + " has the wrong sign")
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        result = np.float32(text)
    if not np.isfinite(result) or Decimal.from_float(float(result)) != d:
        raise RejectedTarget(name + " is fixed: supply an exactly representable F32 value")
    return float(result)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def load_sources(repo_root):
    modules = {}
    for label, (relative, digest) in SOURCE_PINS.items():
        path = Path(repo_root) / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Frozen first-passage source differs: " + relative)
        spec = importlib.util.spec_from_file_location("hcsn_inverse_" + label, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules[label] = module
    return modules


def interval_laplace(weights, q):
    """Downcrossing Laplace transform; exact F32 inputs, interval arithmetic."""
    iv = mp.iv
    x, mu, sigma, _ = [iv.mpf(float(v)) for v in weights]
    q = iv.mpf(q)
    root = iv.sqrt(mu * mu + 2 * q * sigma * sigma)
    kappa = 2 * q / (root - mu) if weights[1] < 0 else (root + mu) / (sigma * sigma)
    return iv.exp(-kappa * x)


def interval_moments(weights):
    iv = mp.iv
    x, mu, sigma, delay = [iv.mpf(float(v)) for v in weights]
    if weights[1] >= 0:
        raise RejectedTarget("Finite unconditional cycle moments require mu < 0")
    return delay - x / mu, -x * sigma * sigma / (mu * mu * mu)


def interval_budget(actual, target, budget):
    iv = mp.iv
    target_iv = iv.mpf(target)
    error = abs(actual - target_iv)
    limit = iv.mpf(budget["absolute"]) + iv.mpf(budget["relative"]) * abs(target_iv)
    if error.b > limit.a:
        raise RejectedTarget("F32 target error exceeds declared absolute + relative budget")
    with mp.workdps(110):
        return {
            "target": target,
            "actual_lower": str(mp.mpf(actual.a)),
            "actual_upper": str(mp.mpf(actual.b)),
            "error_upper": str(mp.mpf(error.b)),
            "budget_lower": str(mp.mpf(limit.a)),
        }


def assess(weights, spec, modules, *, fixed_x, required_budget):
    """Shared compile/load contract validation and actual F32 target admission."""
    if weights.dtype != np.dtype("<f4") or weights.shape != (4,) or not np.isfinite(weights).all():
        raise RejectedTarget("Expected four finite little-endian F32 parameters")
    fields = {"schema", "mode", "parameter_names", "storage", "contract", "targets",
              "budget", "source_pins", "state_rule"}
    if not isinstance(spec, dict) or set(spec) != fields:
        raise RejectedTarget("Missing or unsupported weight specification fields")
    if (spec["schema"] != SCHEMA or spec["parameter_names"] != list(NAMES)
            or spec["storage"] != STORAGE or spec["state_rule"] != STATE_RULE):
        raise RejectedTarget("Unsupported weight schema or execution contract")
    pins = {k: {"path": v[0], "sha256": v[1]} for k, v in SOURCE_PINS.items()}
    if spec["source_pins"] != pins:
        raise RejectedTarget("Wrong first-passage source pins")
    declared = spec["budget"]
    if not isinstance(declared, dict) or set(declared) != {"absolute", "relative"}:
        raise RejectedTarget("Expected absolute and relative precision budgets")
    limits = [Decimal(decimal_text(v, "precision budget")) for v in declared.values()]
    if any(v < 0 for v in limits) or not any(v > 0 for v in limits):
        raise RejectedTarget("Budgets must be nonnegative and at least one must be positive")
    if declared != required_budget:
        raise RejectedTarget("Artifact cannot change this slot's precision budget")
    contract, targets, mode = spec["contract"], spec["targets"], spec["mode"]
    if mode not in ("fixed_sigma_laplace", "pair_laplace", "reset_moments"):
        raise RejectedTarget("Unknown inverse compilation mode")
    contract_keys = {"x", "delay", "time_unit", "coordinate_unit"}
    if mode == "fixed_sigma_laplace":
        contract_keys.add("fixed_sigma")
    if not isinstance(contract, dict) or set(contract) != contract_keys:
        raise RejectedTarget("Missing or unsupported physical contract fields")
    x, mu, sigma, delay = map(float, weights)
    if contract["time_unit"] != "s" or contract["coordinate_unit"] != "state_unit":
        raise RejectedTarget("Only explicit seconds and fixed state_unit are supported")
    contract_x = exact_f32(contract["x"], "fixed x")
    fixed_delay = exact_f32(contract["delay"], "fixed delay", nonnegative=True)
    if x != contract_x or contract_x != fixed_x or delay != fixed_delay:
        raise RejectedTarget("Distance gauge and deterministic delay must remain fixed")
    if "fixed_sigma" in contract and sigma != exact_f32(contract["fixed_sigma"], "fixed sigma"):
        raise RejectedTarget("Fixed diffusion changed after serialization")
    if mode in ("fixed_sigma_laplace", "pair_laplace"):
        count = 1 if mode == "fixed_sigma_laplace" else 2
        if delay != 0 or not isinstance(targets, list) or len(targets) != count:
            raise RejectedTarget("Laplace mode requires zero delay and its exact target count")
        for target in targets:
            if not isinstance(target, dict) or set(target) != {"q", "p"}:
                raise RejectedTarget("Expected a q,p Laplace target")
            positive(target["q"], "q")
            if Decimal(positive(target["p"], "p")) >= 1:
                raise RejectedTarget("A Laplace target must satisfy 0 < p < 1")
        if mode == "pair_laplace":
            with mp.workdps(100):
                qs = [mp.mpf(t["q"]) for t in targets]
                ks = [-mp.log(mp.mpf(t["p"])) / x for t in targets]
                if qs[0] == qs[1] or abs(ks[0]-ks[1])/max(ks) <= mp.mpf(MIN_PAIR_SEPARATION):
                    raise RejectedTarget("Loaded Laplace targets are degenerate or too poorly conditioned")
    elif mode == "reset_moments":
        if not isinstance(targets, dict) or set(targets) != {"mean", "variance"}:
            raise RejectedTarget("Expected cycle mean and variance targets")
        positive(targets["variance"], "cycle variance")
        if Decimal(positive(targets["mean"], "cycle mean")) <= Decimal.from_float(delay):
            raise RejectedTarget("Cycle mean must strictly exceed deterministic delay")
    try:
        if delay == 0:
            modules["reset"].point((x, mu, sigma, 1.))
        else:
            modules["refractory"].point((x, x, mu, sigma, delay, 1.))
    except ValueError as error:
        raise RejectedTarget("Compiled F32 weights leave the frozen operator domain: " + str(error)) from error
    mp.iv.dps = 100
    rows = []
    if mode in ("fixed_sigma_laplace", "pair_laplace"):
        for target in targets:
            rows.append({"quantity": "laplace", "q": target["q"],
                         **interval_budget(interval_laplace(weights, target["q"]), target["p"], spec["budget"])})
    elif mode == "reset_moments":
        mean, variance = interval_moments(weights)
        rows = [{"quantity": key, **interval_budget(value, targets[key], spec["budget"])}
                for key, value in (("mean", mean), ("variance", variance))]
    return rows


@dataclass(frozen=True, init=False)
class Compiled:
    """Immutable admitted payload; public containers are detached views/copies."""
    _weight_bytes: bytes
    _spec_bytes: bytes
    _check_bytes: bytes

    def __init__(self, weights, spec, checks):
        if weights.dtype != np.dtype("<f4") or weights.shape != (4,):
            raise RejectedTarget("Expected four little-endian F32 parameters")
        object.__setattr__(self, "_weight_bytes", weights.tobytes())
        object.__setattr__(self, "_spec_bytes", canonical(spec))
        object.__setattr__(self, "_check_bytes", canonical(checks))

    @property
    def weights(self):
        return np.frombuffer(self._weight_bytes, dtype="<f4")

    @property
    def spec(self):
        return json.loads(self._spec_bytes)

    @property
    def checks(self):
        return json.loads(self._check_bytes)

    @property
    def artifact_id(self):
        return hashlib.sha256(self._spec_bytes + self._weight_bytes).hexdigest()


@dataclass(frozen=True, init=False)
class Compiler:
    _x: float
    _budget_bytes: bytes
    repo_root: Path
    modules: MappingProxyType

    def __init__(self, *, x=1., time_unit="s", coordinate_unit="state_unit",
                 absolute_budget="1e-7", relative_budget="2e-6", repo_root=DEFAULT_REPO):
        if time_unit != "s" or coordinate_unit != "state_unit":
            raise RejectedTarget("Pin time_unit='s' and coordinate_unit='state_unit'; no implicit rescaling")
        fixed_x = exact_f32(x, "x")
        budget = {"absolute": decimal_text(absolute_budget, "absolute budget"),
                  "relative": decimal_text(relative_budget, "relative budget")}
        if any(Decimal(v) < 0 for v in budget.values()) or not any(Decimal(v) > 0 for v in budget.values()):
            raise RejectedTarget("Budgets must be nonnegative and at least one must be positive")
        object.__setattr__(self, "_x", fixed_x)
        object.__setattr__(self, "_budget_bytes", canonical(budget))
        object.__setattr__(self, "repo_root", Path(repo_root))
        object.__setattr__(self, "modules", MappingProxyType(load_sources(repo_root)))

    @property
    def x(self):
        return self._x

    @property
    def budget(self):
        return json.loads(self._budget_bytes)

    def _target(self, q, p):
        q, p = positive(q, "q"), positive(p, "p")
        if Decimal(p) >= 1:
            raise RejectedTarget("A Laplace target must satisfy 0 < p < 1")
        return {"q": q, "p": p}

    def _finish(self, mode, mu, sigma, delay, targets, extra=None):
        if not mp.isfinite(mu) or not mp.isfinite(sigma) or sigma <= 0:
            raise RejectedTarget("Inverse parameters must be finite with sigma > 0")
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            weights = np.array([self.x, str(mu), str(sigma), delay], dtype="<f4")
        contract = {"x": self.x, "delay": delay, "time_unit": "s", "coordinate_unit": "state_unit"}
        if extra:
            contract.update(extra)
        spec = {"schema": SCHEMA, "mode": mode, "parameter_names": list(NAMES),
                "storage": STORAGE, "contract": contract,
                "targets": targets, "budget": dict(self.budget),
                "source_pins": {k: {"path": v[0], "sha256": v[1]} for k, v in SOURCE_PINS.items()},
                "state_rule": STATE_RULE}
        try:
            checks = assess(weights, spec, self.modules, fixed_x=self.x, required_budget=self.budget)
        except (ValueError, OverflowError, ArithmeticError) as error:
            if isinstance(error, RejectedTarget):
                raise
            raise RejectedTarget("Compiled F32 weights leave the frozen operator domain: " + str(error)) from error
        return Compiled(weights, spec, checks)

    def fixed_sigma_laplace(self, *, q, p, sigma):
        target = self._target(q, p)
        sigma = exact_f32(sigma, "fixed sigma")
        with mp.workdps(100):
            kappa = -mp.log(mp.mpf(target["p"])) / mp.mpf(self.x)
            mu = mp.mpf(sigma) ** 2 * kappa / 2 - mp.mpf(target["q"]) / kappa
            return self._finish("fixed_sigma_laplace", mu, mp.mpf(sigma), 0., [target], {"fixed_sigma": sigma})

    def pair_laplace(self, *, q1, p1, q2, p2):
        targets = [self._target(q1, p1), self._target(q2, p2)]
        with mp.workdps(100):
            q1, q2 = [mp.mpf(t["q"]) for t in targets]
            k1, k2 = [-mp.log(mp.mpf(t["p"])) / self.x for t in targets]
            if q1 == q2:
                raise RejectedTarget("Two distinct q values are required")
            separation = abs(k1-k2) / max(abs(k1), abs(k2))
            if separation <= mp.mpf(MIN_PAIR_SEPARATION):
                raise RejectedTarget("Laplace targets are degenerate or too poorly conditioned")
            sigma2 = 2 * (q1/k1-q2/k2) / (k1-k2)
            if not mp.isfinite(sigma2) or sigma2 <= 0:
                raise RejectedTarget("The two targets require nonpositive diffusion variance")
            mu = sigma2 * k1 / 2 - q1/k1
            return self._finish("pair_laplace", mu, mp.sqrt(sigma2), 0., targets)

    def reset_moments(self, *, mean, variance, delay):
        delay = exact_f32(delay, "fixed delay", nonnegative=True)
        targets = {"mean": positive(mean, "cycle mean"), "variance": positive(variance, "cycle variance")}
        with mp.workdps(100):
            passage_mean = mp.mpf(targets["mean"]) - mp.mpf(delay)
            if passage_mean <= 0:
                raise RejectedTarget("Cycle mean must strictly exceed deterministic delay")
            mu = -mp.mpf(self.x) / passage_mean
            sigma2 = mp.mpf(targets["variance"]) * self.x ** 2 / passage_mean ** 3
            return self._finish("reset_moments", mu, mp.sqrt(sigma2), delay, targets)

    def write_bundle(self, compiled, destination):
        """Publish a new immutable directory; failed candidates do not replace assets."""
        destination = Path(destination)
        if destination.exists():
            raise FileExistsError("Bundles are immutable: choose a new destination")
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".candidate-", dir=destination.parent))
        try:
            np.savez(stage / "weights.npz", weights=compiled.weights)
            manifest = {"artifact_id": compiled.artifact_id, "spec": compiled.spec,
                        "f32_target_checks": compiled.checks,
                        "npz_sha256": hashlib.sha256((stage / "weights.npz").read_bytes()).hexdigest()}
            (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
            self.load_bundle(stage)
            stage.rename(destination)
        except BaseException:
            shutil.rmtree(stage, ignore_errors=True)
            raise
        return destination

    def load_bundle(self, directory):
        directory = Path(directory)
        manifest = json.loads((directory / "manifest.json").read_text())
        if hashlib.sha256((directory / "weights.npz").read_bytes()).hexdigest() != manifest["npz_sha256"]:
            raise RejectedTarget("Weight artifact integrity check failed")
        spec = manifest["spec"]
        with np.load(directory / "weights.npz", allow_pickle=False) as npz:
            if npz.files != ["weights"]:
                raise RejectedTarget("Unexpected weight payload")
            weights = np.array(npz["weights"], copy=True)
        checks = assess(weights, spec, self.modules, fixed_x=self.x, required_budget=self.budget)
        result = Compiled(weights, spec, checks)
        if result.artifact_id != manifest["artifact_id"]:
            raise RejectedTarget("Artifact identity differs from its actual parameters")
        return result


@dataclass(frozen=True)
class FreshState:
    artifact_id: str
    installation: str
    x: float
    elapsed_seconds: float = 0.
    event_count: int = 0


@dataclass(frozen=True, init=False)
class InstalledCell:
    """Fresh-origin expectation adapter; not a sample-path simulator."""
    compiled: Compiled
    modules: MappingProxyType
    installation: str

    def __init__(self, compiled, modules):
        object.__setattr__(self, "compiled", compiled)
        object.__setattr__(self, "modules", MappingProxyType(dict(modules)))
        object.__setattr__(self, "installation", uuid.uuid4().hex)

    def fresh_state(self):
        return FreshState(self.compiled.artifact_id, self.installation, float(self.compiled.weights[0]))

    def evaluate(self, state, horizon, *, tolerance="1e-12"):
        if not isinstance(state, FreshState) or state != self.fresh_state():
            raise StaleState("This installation requires a fresh origin state; old states are forbidden")
        x, mu, sigma, delay = map(float, self.compiled.weights)
        if delay == 0:
            return self.modules["reset"].RenewalOperator().evaluate((x, mu, sigma, horizon), tolerance=tolerance)
        return self.modules["refractory"].RefractoryOperator().evaluate((x, x, mu, sigma, delay, horizon), tolerance=tolerance)


@dataclass(frozen=True, init=False, slots=True)
class CellSlot:
    """Validate before activation; rollback also creates a new state epoch."""
    _compiler: Compiler
    _current: InstalledCell | None
    _previous: InstalledCell | None

    def __init__(self, compiler):
        object.__setattr__(self, "_compiler", compiler)
        object.__setattr__(self, "_current", None)
        object.__setattr__(self, "_previous", None)

    @property
    def compiler(self):
        return self._compiler

    @property
    def current(self):
        return self._current

    @property
    def previous(self):
        return self._previous

    def activate(self, directory):
        candidate = InstalledCell(self.compiler.load_bundle(directory), self.compiler.modules)
        object.__setattr__(self, "_previous", self.current)
        object.__setattr__(self, "_current", candidate)
        return self.current.fresh_state()

    def rollback(self):
        if self.previous is None:
            raise RejectedTarget("No previous accepted weight artifact exists")
        restored = InstalledCell(self.previous.compiled, self.compiler.modules)
        object.__setattr__(self, "_previous", self.current)
        object.__setattr__(self, "_current", restored)
        return restored.fresh_state()
