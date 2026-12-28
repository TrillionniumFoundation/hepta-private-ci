"""Bounded immutable artifacts and session state for the projective event stem."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
from types import MappingProxyType

import numpy as np

Q = 1 << 24
MAX_EVENTS = 64
MAX_BATCH = 64
STATE_SCHEMA = "hcsn.projective-event-state.v1"
SCHEMA = "hcsn.projective-event-weights.v1"
FIELDS = ("posterior_ready", "hold_endpoint_ready", "emit_endpoint_ready", "hold_value_div4",
          "emit_value_div4", "value_div4", "observed_cost_div4", "budget_margin_div256", "stop_value_div4")
SHAPES = dict(event_weights=(2, 2, 2, 2), endpoint_weights=(2, 2),
              action_profiles_q24=(2, 3), action_cost=(2, 2), action_cost_units=(2, 2),
              alpha=(2, 4, 723, 2), policy_cost_units=(2, 4, 723),
              policy_action=(2, 4, 723), policy_valid=(2, 4, 723),
              rates=(2, 2), duration=(2,), emission=(2, 2), gross_utility=(2, 2),
              discount=(2,), price_coefficients=(2, 4))
INTEGER_ARRAYS = {"action_profiles_q24", "action_cost_units", "policy_cost_units", "policy_action", "policy_valid"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen(value, dtype=None):
    a = np.asarray(value, dtype=dtype)
    return np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(a.shape)


def array_identity(a):
    return hashlib.sha256(canonical([a.dtype.str, list(a.shape)]) + a.tobytes()).hexdigest()


def integers(value, name, lo, hi, shape=None, max_size=24576):
    if isinstance(value, np.ndarray):
        if value.dtype != np.dtype("int64"):
            raise ValueError(name + " requires signed int64, not bool or float")
        a = value
    else:
        obj = np.asarray(value, dtype=object)
        if obj.size > max_size or any(type(v) is not int for v in obj.flat):
            raise ValueError(name + " requires bounded exact integers")
        if any(not lo <= v <= hi for v in obj.flat):
            raise ValueError(name + " lies outside the declared interval")
        a = np.asarray(value, dtype=np.int64)
    if a.size > max_size or (shape is not None and a.shape != shape) or np.any(a < lo) or np.any(a > hi):
        raise ValueError(name + " has an invalid shape or interval")
    return frozen(a, np.int64)


def check_scope(scope):
    if type(scope) is not str or not 0 < len(scope.encode()) <= 128:
        raise ValueError("scope must contain 1..128 UTF-8 bytes")
    return scope


@dataclass(frozen=True)
class Artifact:
    identity: str
    manifest: object
    arrays: object


def load_artifact(directory, expected_identity=None):
    directory = Path(directory)
    raw = (directory / "manifest.json").read_bytes()
    if len(raw) > 65536:
        raise ValueError("weight manifest exceeds its bound")
    manifest = json.loads(raw)
    if type(manifest) is not dict or manifest.get("schema") != SCHEMA:
        raise ValueError("invalid projective weight schema")
    identity = manifest.pop("identity", None)
    if hashlib.sha256(canonical(manifest)).hexdigest() != identity or (expected_identity is not None and identity != expected_identity):
        raise ValueError("weight identity mismatch")
    manifest["identity"] = identity
    if manifest["scale"] != Q or manifest["max_events"] != MAX_EVENTS or manifest["cost_denominator"] != 1 << 56:
        raise ValueError("unsupported numeric profile")
    if manifest["profile_count"] != 2 or manifest["horizon"] != 3 or manifest["policy_counts"] != [1, 3, 19, 723]:
        raise ValueError("unsupported policy profile")
    if manifest["feature_fields"] != list(FIELDS) or set(manifest["arrays"]) != set(SHAPES):
        raise ValueError("weight inventory or feature fields mismatch")
    for name, digest in manifest["implementation_sources"].items():
        if name not in {"artifact.py", "compile_projective.py", "projective_model.py"} or sha(Path(__file__).with_name(name)) != digest:
            raise ValueError("runtime source differs from its compiled identity")
    raw_weights = (directory / "weights.npz").read_bytes()
    if len(raw_weights) > 2 * 1024 * 1024 or hashlib.sha256(raw_weights).hexdigest() != manifest["weights_sha256"]:
        raise ValueError("weight file size or digest mismatch")
    with np.load(io.BytesIO(raw_weights), allow_pickle=False) as z:
        if set(z.files) != set(SHAPES):
            raise ValueError("unexpected weight names")
        arrays = {}
        for name, shape in SHAPES.items():
            a = z[name]
            dtype = np.dtype("<i8" if name in INTEGER_ARRAYS else "<f8")
            if a.shape != shape or a.dtype != dtype or not np.isfinite(a).all() or array_identity(a) != manifest["arrays"][name]:
                raise ValueError("invalid array: " + name)
            arrays[name] = frozen(a)
    den = manifest["cost_denominator"]
    for cost, units in zip(arrays["action_cost"].flat, arrays["action_cost_units"].flat):
        if Fraction.from_float(float(cost)) * den != int(units) or units < 0:
            raise ValueError("inexact authored action cost")
    maximum = int(arrays["action_cost_units"].max())
    if maximum * (MAX_EVENTS + 3) != manifest["maximum_ledger_plus_policy_units"] or maximum * (MAX_EVENTS + 3) >= 1 << 63:
        raise ValueError("integer ledger overflow proof does not hold")
    if np.any(arrays["policy_cost_units"] < 0) or np.any(arrays["policy_cost_units"] > maximum * 3):
        raise ValueError("policy cost lies outside the proved bound")
    if np.any(arrays["event_weights"] <= 0) or np.max(np.abs(arrays["event_weights"].sum(axis=(1, 3)) - 1)) > 1e-12:
        raise ValueError("event matrices require a positive stochastic source law")
    if not np.allclose(arrays["endpoint_weights"], arrays["event_weights"].sum(axis=1)[:, :, 1], rtol=0, atol=1e-15):
        raise ValueError("endpoint weights differ from the event law")
    # Keep a bytes-owned manifest, not a mutable nested dictionary, in the artifact.
    return Artifact(identity, canonical(manifest), MappingProxyType(arrays))


@dataclass(frozen=True)
class State:
    model_identity: str
    scope: str
    posterior: np.ndarray
    spent_units: np.ndarray
    budget_q24: np.ndarray
    event_count: np.ndarray
    price_profile: np.ndarray
    profile_epoch: np.ndarray


def state_snapshot(state):
    if not isinstance(state, State):
        raise ValueError("a projective State is required")
    result = dict(schema=STATE_SCHEMA, model_identity=state.model_identity, scope=state.scope,
        posterior=state.posterior.tolist(), spent_units=state.spent_units.tolist(),
        budget_q24=state.budget_q24.tolist(), event_count=state.event_count.tolist(),
        price_profile=state.price_profile.tolist(), profile_epoch=state.profile_epoch.tolist())
    if len(canonical(result)) > 32768:
        raise ValueError("state snapshot exceeds its bound")
    return result


def restore_state(artifact, snapshot, scope):
    scope = check_scope(scope)
    fields = {"schema", "model_identity", "scope", "posterior", "spent_units", "budget_q24", "event_count", "price_profile", "profile_epoch"}
    if type(snapshot) is not dict or set(snapshot) != fields or len(canonical(snapshot)) > 32768:
        raise ValueError("invalid bounded state fields")
    if snapshot["schema"] != STATE_SCHEMA or snapshot["model_identity"] != artifact.identity or snapshot["scope"] != scope:
        raise ValueError("state schema, model, or caller scope mismatch")
    obj = np.asarray(snapshot["posterior"], dtype=object)
    if obj.ndim != 2 or obj.shape[1] != 2 or not 1 <= obj.shape[0] <= MAX_BATCH:
        raise ValueError("posterior requires a bounded batch of two-state probabilities")
    if any(type(x) not in (int, float) for x in obj.flat):
        raise ValueError("posterior contains bool or nonnumeric coordinates")
    p = np.asarray(snapshot["posterior"], dtype=np.float64)
    if not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1) or np.max(np.abs(p.sum(-1) - 1)) > 1e-14:
        raise ValueError("invalid normalized posterior")
    n = len(p)
    maximum = int(artifact.arrays["action_cost_units"].max())
    minimum = int(artifact.arrays["action_cost_units"].min())
    integers_by_name = {name: integers(snapshot[name], name, lo, hi, (n,)) for name, lo, hi in (
        ("spent_units", 0, maximum * MAX_EVENTS), ("budget_q24", 0, 8 * Q),
        ("event_count", 0, MAX_EVENTS), ("price_profile", 0, 1), ("profile_epoch", 1, MAX_EVENTS + 1))}
    counts, spent = integers_by_name["event_count"], integers_by_name["spent_units"]
    if (np.any(spent < counts * minimum) or np.any(spent > counts * maximum)
            or np.any(integers_by_name["profile_epoch"] > counts + 1)
            or np.any((counts == 0) & ((integers_by_name["price_profile"] != 0) | (integers_by_name["profile_epoch"] != 1)))):
        raise ValueError("state counters or ledger exceed the declared history bounds")
    return State(artifact.identity, scope, frozen(p), **integers_by_name)


def start_state(artifact, prior_ready_q24, budget_q24, scope):
    r = integers(prior_ready_q24, "prior_ready_q24", 0, Q)
    if r.ndim != 1 or not 1 <= len(r) <= MAX_BATCH:
        raise ValueError("initial priors require a bounded vector")
    budgets = integers(budget_q24, "budget_q24", 0, 8 * Q, r.shape)
    p = r.astype(np.float64) / Q
    initial = State(artifact.identity, check_scope(scope), frozen(np.stack((1 - p, p), axis=-1)),
                    frozen(np.zeros_like(r)), budgets, frozen(np.zeros_like(r)),
                    frozen(np.zeros_like(r)), frozen(np.ones_like(r)))
    return restore_state(artifact, state_snapshot(initial), scope)
