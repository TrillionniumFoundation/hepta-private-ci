"""Authored F32 weights for a four-phase alternating Erlang-2 belief core.

Phases 0,1 denote +1 and phases 2,3 denote -1. The generator is the
unidirectional ring i -> (i+1)%4 with one shared, frozen phase rate. This
specialization assumes known stationary rates and conditionally independent
sensor emissions; it is not a learned general-purpose foundation model.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import numbers
from pathlib import Path
import re
from typing import Mapping

import numpy as np

SCHEMA = "hepta.phase-type-stem.weights.v1"
STATE_SCHEMA = "hepta.phase-type-stem.state.v1"
RUNTIME_ID = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_MAX_BYTES = 65536
_MIN_EMISSION = 2.0**-24
# Match the native adapter's binary64 probability admission bound.
_PROBABILITY_TOLERANCE = 64 * np.finfo(np.float64).eps


def _frozen(values, dtype="<f8") -> np.ndarray:
    if np.iscomplexobj(values):
        raise ValueError("complex values are not supported")
    a = np.ascontiguousarray(values, dtype=dtype)
    return np.frombuffer(a.tobytes(), dtype=dtype).reshape(a.shape)


def _real(value, name: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, numbers.Real):
        raise ValueError(f"{name} must be a finite real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _seconds(value, name="elapsed") -> float:
    result = _real(value, name)
    if result < 0:
        raise ValueError(f"{name} must be nonnegative")
    return result


def _advance_time(current, elapsed) -> float:
    current = _seconds(current, "physical_time")
    advanced = _seconds(current + elapsed, "physical_time")
    if elapsed > 0 and advanced <= current:
        raise ValueError("positive elapsed is below the absolute F64 clock resolution")
    return advanced


def _positive_mass(values) -> float:
    mass = float(np.sum(values))
    if not math.isfinite(mass) or mass <= 0:
        raise ArithmeticError("normalization mass must be positive and finite")
    return mass


def _checked_evidence(value) -> float:
    evidence = _real(value, "evidence")
    if not 0 < evidence <= 1 + _PROBABILITY_TOLERANCE:
        raise ArithmeticError("evidence outside (0,1]")
    return evidence


def _canonical(document) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _document(raw: bytes) -> dict:
    if type(raw) is not bytes or not 0 < len(raw) <= _MAX_BYTES:
        raise ValueError("expected bounded canonical JSON bytes")
    try:
        document = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(document, dict) or _canonical(document) != raw:
            raise ValueError("noncanonical JSON document")
    except (UnicodeError, RecursionError, TypeError) as exc:
        raise ValueError("invalid JSON document") from exc
    return document


@dataclass(frozen=True)
class State:
    model_id: str
    runtime_id: str
    cursor: int
    physical_time: float
    probabilities: np.ndarray

    def __post_init__(self):
        object.__setattr__(self, "probabilities", _frozen(self.probabilities))


@dataclass(frozen=True)
class Prediction:
    probabilities: np.ndarray
    physical_time: float

    def __post_init__(self):
        object.__setattr__(self, "probabilities", _frozen(self.probabilities))

    @property
    def probability_plus(self) -> float:
        return float(self.probabilities[:2].sum())

    @property
    def score(self) -> float:
        return 2.0 * self.probability_plus - 1.0


class Model:
    """Immutable weights; full probability state and physical time are external."""

    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("model is immutable; use edit()")
        object.__setattr__(self, name, value)

    def __init__(self, rate, sensors, emission, *, parent=None):
        self.rate = _frozen(rate, "<f4")
        self.sensors = tuple(sensors)
        self.emission = _frozen(emission, "<f4")
        if self.rate.shape != (1,) or not np.isfinite(self.rate).all() or self.rate[0] <= 0:
            raise ValueError("rate must be one positive finite F32 value")
        if (not 1 <= len(self.sensors) <= 16
                or any(not isinstance(s, str) or not _NAME.fullmatch(s) for s in self.sensors)
                or self.sensors != tuple(sorted(set(self.sensors)))):
            raise ValueError("sensor names must be unique, sorted identifiers (1..16)")
        if self.emission.shape != (len(self.sensors), 2, 4):
            raise ValueError("emission shape must be (sensors, 2, 4)")
        if not np.all((self.emission >= _MIN_EMISSION) & (self.emission <= 1-_MIN_EMISSION)):
            raise ValueError("stored emissions must be interior F32 complements in [2^-24,1-2^-24]")
        for channel in self.emission:
            p = float(channel[1, 0])
            expected = np.array([[1-p, 1-p, p, p], [p, p, 1-p, 1-p]], dtype="<f4")
            if (not 0 < p < 1 or not np.array_equal(channel, expected)
                    or not np.array_equal(channel.astype(np.float64).sum(axis=0), np.ones(4))):
                raise ValueError("emissions must encode normalized symmetric accuracy in (0,1)")
        if parent is not None and (not isinstance(parent, str) or not _HASH.fullmatch(parent)):
            raise ValueError("parent must be a SHA256 identity or None")
        self.parent = parent
        self.generator_id = hashlib.sha256(b"hepta.phase4-generator.v1\0" + self.rate.tobytes()).hexdigest()
        self.identity = hashlib.sha256(_canonical(self._weights())).hexdigest()
        self._sealed = True

    def _weights(self) -> dict:
        return {"schema": SCHEMA, "rate_f32_le": self.rate.tobytes().hex(),
                "sensors": list(self.sensors), "emission_f32_le": self.emission.tobytes().hex()}

    @property
    def accuracy_by_sensor(self) -> dict:
        return {s: float(self.emission[i, 1, 0]) for i, s in enumerate(self.sensors)}

    @classmethod
    def authored(cls, rate, accuracy_by_sensor: Mapping[str, float], *, parent=None) -> "Model":
        """Compile explicit specifications directly to immutable F32 weights; no fit."""
        r = _real(rate, "rate")
        if not isinstance(accuracy_by_sensor, Mapping) or not 1 <= len(accuracy_by_sensor) <= 16:
            raise ValueError("expected 1..16 sensor accuracies")
        if any(not isinstance(s, str) or not _NAME.fullmatch(s) for s in accuracy_by_sensor):
            raise ValueError("invalid sensor identifier")
        sensors = tuple(sorted(accuracy_by_sensor))
        emission = np.empty((len(sensors), 2, 4), dtype="<f4")
        for i, sensor in enumerate(sensors):
            p = _real(accuracy_by_sensor[sensor], "accuracy")
            if not .5 <= p < 1:
                raise ValueError("accuracy must be in [.5,1)")
            p = float(np.float32(p))
            if p >= 1:
                raise ValueError("accuracy rounds to 1 in F32")
            emission[i] = [[1-p, 1-p, p, p], [p, p, 1-p, 1-p]]
        with np.errstate(over="ignore", under="ignore"):
            rate_weight = np.array([r], dtype="<f4")
        return cls(rate_weight, sensors, emission, parent=parent)

    def edit(self, *, rate=None, accuracy_by_sensor=None) -> "Model":
        """Compile a proposal; only changed F32 weights require history replay.

        No-op or same-F32 edits preserve weight identity and accept old states.
        The parent field records proposal provenance, not an identity change.
        """
        accuracies = self.accuracy_by_sensor
        if accuracy_by_sensor is not None:
            if not isinstance(accuracy_by_sensor, Mapping) or not set(accuracy_by_sensor) <= set(self.sensors):
                raise ValueError("edits cannot change the sensor layout")
            accuracies.update(accuracy_by_sensor)
        return type(self).authored(float(self.rate[0]) if rate is None else rate,
                                   accuracies, parent=self.identity)

    def initial(self) -> State:
        return State(self.identity, RUNTIME_ID, 0, 0.0, np.full(4, .25))

    def validate(self, state: State) -> None:
        if not isinstance(state, State) or state.model_id != self.identity or state.runtime_id != RUNTIME_ID:
            raise ValueError("state/model/runtime identity mismatch")
        if type(state.cursor) is not int or not 0 <= state.cursor < 2**63:
            raise ValueError("invalid observation cursor")
        _seconds(state.physical_time, "physical_time")
        p = state.probabilities
        if (p.shape != (4,) or not np.isfinite(p).all()
                or np.any(p < 0) or np.any(p > 1)
                or abs(float(p.sum()) - 1) > _PROBABILITY_TOLERANCE):
            raise ValueError("state must contain four probabilities in [0,1] with normalized mass")

    def transition(self, elapsed) -> np.ndarray:
        """Return Pr(number of phase jumps mod 4 = k), k=0..3.

        Small arguments use Poisson residues to avoid cancellation. The tail
        above 32 jumps is < 1e-47 when rate*time <= .5. For rate*time >= 40,
        the exact values round to .25 in F64.
        """
        elapsed = _seconds(elapsed)
        rate = float(self.rate[0])
        if elapsed >= 40.0 / rate:
            return _frozen(np.full(4, .25))
        a = rate * elapsed
        if a <= .5:
            w = np.zeros(4)
            term = math.exp(-a)
            w[0] = term
            for n in range(1, 33):
                term *= a / n
                w[n % 4] += term
        else:
            e, e2, c, s = math.exp(-a), math.exp(-2*a), math.cos(a), math.sin(a)
            w = np.array([1+e2+2*e*c, 1-e2+2*e*s, 1+e2-2*e*c, 1-e2-2*e*s]) / 4
        if not np.isfinite(w).all() or np.any(w < 0):
            raise ArithmeticError("invalid transition probabilities")
        return _frozen(w / _positive_mass(w))

    def transition_matrix(self, elapsed) -> np.ndarray:
        """Row-stochastic matrix: T[i,j] = w[(j-i)%4]."""
        w = self.transition(elapsed)
        return _frozen(w[(np.arange(4)[None, :] - np.arange(4)[:, None]) % 4])

    def forecast(self, state: State, elapsed, delay=0) -> Prediction:
        self.validate(state)
        duration = _seconds(_seconds(elapsed) + _seconds(delay, "delay"))
        physical_time = _advance_time(state.physical_time, duration)
        p = state.probabilities @ self.transition_matrix(duration)
        return Prediction(p / _positive_mass(p), physical_time)

    def advance(self, state: State, elapsed) -> State:
        prediction = self.forecast(state, elapsed)
        return State(self.identity, RUNTIME_ID, state.cursor, prediction.physical_time, prediction.probabilities)

    def observe(self, state: State, observation, sensor: str, elapsed, *, kernel=None) -> tuple[State, float]:
        if not isinstance(sensor, str):
            raise ValueError("sensor must be a string")
        return self.observe_many(state, {sensor: observation}, elapsed, kernel=kernel)

    def observe_many(self, state: State, observations: Mapping[str, int], elapsed, *, kernel=None) -> tuple[State, float]:
        """One simultaneous event; emissions are independent conditional on phase.

        Optional kernel(prior, row_transition, likelihood) returns posterior,
        evidence; it performs prediction and Bayes normalization itself.
        """
        self.validate(state)
        if (not isinstance(observations, Mapping) or not observations
                or not set(observations) <= set(self.sensors)):
            raise ValueError("expected a nonempty mapping of known sensors")
        elapsed = _seconds(elapsed)
        physical_time = _advance_time(state.physical_time, elapsed)
        likelihood = np.ones(4)
        for sensor in sorted(observations):
            observed = observations[sensor]
            if isinstance(observed, (bool, np.bool_)) or not isinstance(observed, numbers.Integral) or observed not in (-1, 1):
                raise ValueError("observations must be -1 or +1")
            likelihood *= self.emission[self.sensors.index(sensor), (int(observed)+1)//2].astype(np.float64)
        transition = self.transition_matrix(elapsed)
        if kernel is None:
            posterior = (state.probabilities @ transition) * likelihood
            evidence = _checked_evidence(_positive_mass(posterior))
            posterior /= evidence
        else:
            posterior, evidence = kernel(state.probabilities, transition, _frozen(likelihood))
            evidence = _checked_evidence(evidence)
        updated = State(self.identity, RUNTIME_ID, state.cursor+1, physical_time, posterior)
        self.validate(updated)
        return updated, evidence

    def dumps(self) -> bytes:
        return _canonical(dict(self._weights(), identity=self.identity, parent=self.parent))

    @classmethod
    def loads(cls, raw: bytes) -> "Model":
        doc = _document(raw)
        if set(doc) != {"schema", "rate_f32_le", "sensors", "emission_f32_le", "identity", "parent"} or doc["schema"] != SCHEMA:
            raise ValueError("unknown weight schema or fields")
        if not isinstance(doc["sensors"], list) or not 1 <= len(doc["sensors"]) <= 16:
            raise ValueError("invalid sensor list")
        if not isinstance(doc["rate_f32_le"], str) or not isinstance(doc["emission_f32_le"], str):
            raise ValueError("weights must be hexadecimal strings")
        rate_bytes = bytes.fromhex(doc["rate_f32_le"])
        emission_bytes = bytes.fromhex(doc["emission_f32_le"])
        if len(rate_bytes) != 4 or len(emission_bytes) != len(doc["sensors"]) * 32:
            raise ValueError("invalid weight byte length")
        model = cls(np.frombuffer(rate_bytes, dtype="<f4"), doc["sensors"],
                    np.frombuffer(emission_bytes, dtype="<f4").reshape(-1, 2, 4), parent=doc["parent"])
        if model.identity != doc["identity"] or model.dumps() != raw:
            raise ValueError("weight identity or encoding mismatch")
        return model

    def checkpoint(self, state: State) -> bytes:
        self.validate(state)
        return _canonical({"schema": STATE_SCHEMA, "model_id": state.model_id,
                           "runtime_id": state.runtime_id, "cursor": state.cursor,
                           "physical_time": state.physical_time, "probabilities": state.probabilities.tolist()})

    def restore(self, raw: bytes) -> State:
        doc = _document(raw)
        if set(doc) != {"schema", "model_id", "runtime_id", "cursor", "physical_time", "probabilities"} or doc["schema"] != STATE_SCHEMA:
            raise ValueError("unknown state schema or fields")
        values = doc["probabilities"]
        if not isinstance(values, list) or len(values) != 4:
            raise ValueError("state must have four probabilities")
        probabilities = [_real(value, "probability") for value in values]
        state = State(doc["model_id"], doc["runtime_id"], doc["cursor"], doc["physical_time"], probabilities)
        self.validate(state)
        return state
