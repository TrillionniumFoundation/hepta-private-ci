"""Two immutable C4 cells with a likelihood-updated Bayesian context gate.

This is a composite predictor, not an edited 25-F32 weight artifact. The
latent cell is fixed within an episode. Caller context/law labels never enter
the posterior update. Mathematical Bayes claims concern exact probabilities;
the present arithmetic is guarded binary64, without a global rounding proof.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import numbers
from pathlib import Path


GATE_RUNTIME_ID = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
EXPECTED_MODEL_RUNTIME = "ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd"
ARTIFACT_SCHEMA = "hepta.phase4.two-cell-context-gate.v1"
STATE_SCHEMA = "hepta.phase4.two-cell-context-gate.state.v1"
LOG_CONSISTENCY_TOLERANCE = 1e-10


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _real(value, name):
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        raise ValueError(name+" must be a finite real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(name+" must be finite")
    return result


def _logsumexp(values):
    values = tuple(values)
    if len(values) != 2 or not all(math.isfinite(x) for x in values):
        raise ArithmeticError("two finite log masses required")
    low, high = sorted(values)
    return high+math.log1p(math.exp(low-high))


def _normalized_logs(values):
    normalizer = _logsumexp(values)
    result = tuple(x-normalizer for x in values)
    if any(math.exp(x) == 0 for x in result):
        raise ArithmeticError("context probability underflows binary64; use a higher-precision gate")
    return result, normalizer


def _weights(log_weights):
    values = tuple(math.exp(x) for x in log_weights)
    if any(x <= 0 or not math.isfinite(x) for x in values):
        raise ArithmeticError("positive finite context masses required")
    total = math.fsum(values)
    return tuple(x/total for x in values)


@dataclass(frozen=True)
class GateState:
    gate_id: str
    gate_runtime_id: str
    components: tuple
    log_weights: tuple
    component_log_evidence: tuple
    log_evidence: float

    def __post_init__(self):
        object.__setattr__(self, "components", tuple(self.components))
        object.__setattr__(self, "log_weights", tuple(self.log_weights))
        object.__setattr__(self, "component_log_evidence", tuple(self.component_log_evidence))

    @property
    def cursor(self):
        return self.components[0].cursor

    @property
    def physical_time(self):
        return self.components[0].physical_time


@dataclass(frozen=True)
class GatePrediction:
    probability_plus: float
    component_probabilities: tuple
    context_probabilities: tuple
    physical_time: float
    gate_id: str

    @property
    def score(self):
        return 2*self.probability_plus-1


class PhaseContextGate:
    """Immutable ordered pair of original cells and a fixed episode prior.

Positive prior weights are normalized exactly as ratios of their binary64
representations and recorded as rational strings in the composite artifact.
Each component maintains its own original Model State. Neither cell is edited.
"""

    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("gate configuration is immutable")
        object.__setattr__(self, name, value)

    def __init__(self, model_module, cells, prior=(0.5, 0.5), *,
                 expected_model_runtime=EXPECTED_MODEL_RUNTIME):
        source = Path(model_module.__file__).read_bytes()
        actual_runtime = hashlib.sha256(source).hexdigest()
        if (actual_runtime != expected_model_runtime
                or model_module.RUNTIME_ID != expected_model_runtime):
            raise ValueError("component source/runtime does not match the declared pin")
        cells, prior = tuple(cells), tuple(prior)
        if len(cells) != 2 or any(type(cell) is not model_module.Model for cell in cells):
            raise ValueError("exactly two original Model instances required")
        if cells[0].sensors != cells[1].sensors:
            raise ValueError("cells must have the same ordered sensor layout")
        if len(prior) != 2:
            raise ValueError("two positive prior weights required")
        prior_values = tuple(_real(x, "prior weight") for x in prior)
        if any(x <= 0 for x in prior_values):
            raise ValueError("both cells require positive prior mass")
        exact = tuple(Fraction.from_float(x) for x in prior_values)
        total = sum(exact)
        exact = tuple(x/total for x in exact)
        materialized = tuple(float(x) for x in exact)
        if any(x == 0 for x in materialized):
            raise ArithmeticError("normalized prior underflows binary64")
        self.cells = cells
        self.sensors = cells[0].sensors
        self.model_runtime_id = expected_model_runtime
        self.gate_runtime_id = GATE_RUNTIME_ID
        self.prior_exact = exact
        self.prior = materialized
        self.log_prior, _ = _normalized_logs(tuple(math.log(x) for x in materialized))
        self._artifact = _canonical({
            "schema": ARTIFACT_SCHEMA,
            "ordered_cells": [{"artifact_sha256": hashlib.sha256(cell.dumps()).hexdigest(),
                               "model_identity": cell.identity} for cell in cells],
            "prior_exact": [str(x) for x in exact],
            "model_runtime_id": self.model_runtime_id,
            "gate_runtime_id": self.gate_runtime_id,
            "latent_cell": "fixed for an entire reset episode",
            "clock_unit": "seconds", "source_context_used_as_cell_label": False})
        self.gate_id = hashlib.sha256(self._artifact).hexdigest()
        self._sealed = True

    def composite_artifact(self):
        """Return the explicit composite descriptor; no claim of 25 weights."""
        return self._artifact

    def initial(self):
        state = GateState(self.gate_id, self.gate_runtime_id,
                          tuple(cell.initial() for cell in self.cells),
                          self.log_prior, (0.0, 0.0), 0.0)
        self.validate(state)
        return state

    def validate(self, state):
        if (type(state) is not GateState or state.gate_id != self.gate_id
                or state.gate_runtime_id != self.gate_runtime_id):
            raise ValueError("state/composite/runtime identity mismatch")
        if len(state.components) != 2:
            raise ValueError("two component states required")
        for cell, component in zip(self.cells, state.components):
            cell.validate(component)
        if len({(part.cursor, part.physical_time) for part in state.components}) != 1:
            raise ValueError("component event cursors and physical clocks must agree")
        if (len(state.log_weights) != 2 or len(state.component_log_evidence) != 2
                or not all(math.isfinite(_real(x, "log mass"))
                           for x in (*state.log_weights, *state.component_log_evidence,
                                     state.log_evidence))):
            raise ValueError("finite paired log masses required")
        if abs(_logsumexp(state.log_weights)) > 1e-12:
            raise ValueError("context log masses must be normalized")
        _weights(state.log_weights)
        if any(value > 0 for value in (*state.component_log_evidence, state.log_evidence)):
            raise ValueError("cumulative discrete-observation log likelihoods cannot be positive")
        expected_mass = _logsumexp(tuple(math.fsum((prior, likelihood))
                                        for prior, likelihood in zip(
                                            self.log_prior, state.component_log_evidence)))
        expected_weights = tuple(math.fsum((prior, likelihood, -state.log_evidence))
                                 for prior, likelihood in zip(
                                     self.log_prior, state.component_log_evidence))
        discrepancy = max(abs(expected_mass-state.log_evidence),
                          *(abs(left-right) for left, right in zip(
                              expected_weights, state.log_weights)))
        if discrepancy > LOG_CONSISTENCY_TOLERANCE:
            raise ValueError("prior, cumulative evidence and context posterior are inconsistent; replay or use higher precision")
        if state.cursor == 0:
            if (state.log_weights != self.log_prior
                    or state.component_log_evidence != (0.0, 0.0)
                    or state.log_evidence != 0.0
                    or any(abs(float(p)-0.25) > 1e-12 for component in state.components
                           for p in component.probabilities)):
                raise ValueError("a zero-observation state must retain the prior, zero log evidence and uniform phases")
        # These are necessary algebraic conditions. They do not authenticate
        # the historical origin of an arbitrary self-consistent checkpoint.

    def _finish_update(self, state, updates):
        evidence = tuple(_real(item[1], "component evidence") for item in updates)
        if any(not 0 < value <= 1 for value in evidence):
            raise ArithmeticError("component evidence must be a probability in (0,1]")
        likelihood_logs = tuple(math.log(value) for value in evidence)
        log_weights, log_evidence = _normalized_logs(tuple(
            old+fresh for old, fresh in zip(state.log_weights, likelihood_logs)))
        updated = GateState(self.gate_id, self.gate_runtime_id,
                            tuple(item[0] for item in updates), log_weights,
                            tuple(old+fresh for old, fresh in zip(
                                state.component_log_evidence, likelihood_logs)),
                            state.log_evidence+log_evidence)
        self.validate(updated)
        mass = math.exp(log_evidence)
        if not 0 < mass <= 1+1e-12:
            raise ArithmeticError("mixture evidence is not representable as a probability")
        return updated, mass

    def observe(self, state, observation, sensor, elapsed):
        """Consume the same ordinary event once in both immutable cells."""
        self.validate(state)
        updates = tuple(cell.observe(component, observation, sensor, elapsed)
                        for cell, component in zip(self.cells, state.components))
        return self._finish_update(state, updates)

    def observe_many(self, state, observations, elapsed):
        """One simultaneous event; time advances once, not once per sensor."""
        self.validate(state)
        updates = tuple(cell.observe_many(component, observations, elapsed)
                        for cell, component in zip(self.cells, state.components))
        return self._finish_update(state, updates)

    def advance(self, state, elapsed):
        """Advance a noninformative missing interval without changing cell odds."""
        self.validate(state)
        updated = GateState(self.gate_id, self.gate_runtime_id,
                            tuple(cell.advance(component, elapsed)
                                  for cell, component in zip(self.cells, state.components)),
                            state.log_weights, state.component_log_evidence,
                            state.log_evidence)
        self.validate(updated)
        return updated

    def forecast(self, state, elapsed, delay=0):
        """Mix ordinary component predictions without consuming a label."""
        self.validate(state)
        forecasts = tuple(cell.forecast(component, elapsed, delay)
                          for cell, component in zip(self.cells, state.components))
        if forecasts[0].physical_time != forecasts[1].physical_time:
            raise ValueError("component forecast clocks differ")
        weights = _weights(state.log_weights)
        values = tuple(float(item.probability_plus) for item in forecasts)
        if any(not math.isfinite(q) or not 0 <= q <= 1 for q in values):
            raise ArithmeticError("component forecast is not a probability")
        value = math.fsum(w*q for w, q in zip(weights, values))
        if not 0 <= value <= 1:
            raise ArithmeticError("mixture forecast is outside [0,1]")
        return GatePrediction(value, values, weights, forecasts[0].physical_time, self.gate_id)

    def joint_posterior(self, state):
        """Eight belief masses in (cell 0 phases 0..3, cell 1 phases 0..3) order."""
        self.validate(state)
        return tuple(weight*float(p) for weight, component in zip(
            _weights(state.log_weights), state.components) for p in component.probabilities)

    def checkpoint(self, state):
        self.validate(state)
        return _canonical({"schema": STATE_SCHEMA, "gate_id": state.gate_id,
                           "gate_runtime_id": state.gate_runtime_id,
                           "components": [json.loads(cell.checkpoint(component))
                                          for cell, component in zip(self.cells, state.components)],
                           "log_weights": list(state.log_weights),
                           "component_log_evidence": list(state.component_log_evidence),
                           "log_evidence": state.log_evidence})

    def restore(self, raw):
        if type(raw) is not bytes or not 0 < len(raw) <= 16384:
            raise ValueError("bounded canonical gate checkpoint bytes required")

        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate checkpoint key")
                result[key] = value
            return result

        document = json.loads(raw, object_pairs_hook=unique)
        expected = {"schema", "gate_id", "gate_runtime_id", "components",
                    "log_weights", "component_log_evidence", "log_evidence"}
        if (not isinstance(document, dict) or set(document) != expected
                or document["schema"] != STATE_SCHEMA or _canonical(document) != raw
                or not isinstance(document["components"], list)
                or len(document["components"]) != 2):
            raise ValueError("invalid or noncanonical gate checkpoint")
        state = GateState(document["gate_id"], document["gate_runtime_id"],
                          tuple(cell.restore(_canonical(item)) for cell, item in
                                zip(self.cells, document["components"])),
                          tuple(document["log_weights"]),
                          tuple(document["component_log_evidence"]), document["log_evidence"])
        self.validate(state)
        return state

