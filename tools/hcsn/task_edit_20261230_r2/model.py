"""Fixed two-cell observation representation and immutable F32 task readout."""
from dataclasses import replace
import hashlib
import io
from itertools import combinations_with_replacement
import json

import numpy as np

from ..clock_organ_20261230 import model as CLOCK
from ..leased_stem_20261230.model import affine_coefficients, immutable


TRIPLES = tuple(combinations_with_replacement(range(4), 3))
FEATURE_CONTRACT = "boundary-ready-fast-slow-odd-degree-one-and-three-v1"
WEIGHT_SCHEMA = "hepta.hcsn.task-edit-f32-readout.v1"
FEATURE_NAMES = tuple(["u" + str(i) for i in range(4)]
                      + ["u" + "".join(map(str, ids)) for ids in TRIPLES])


def features(state_differences):
    if np.iscomplexobj(state_differences):
        raise ValueError("Real state differences required")
    u = np.asarray(state_differences, dtype=np.float64)
    if u.shape[-1:] != (4,) or not np.isfinite(u).all() or np.max(abs(u), initial=0.) > 1 + 2e-12:
        raise ValueError("Expected bounded finite four-state differences")
    return np.concatenate([u, np.stack([np.prod(u[..., list(ids)], axis=-1)
                                       for ids in TRIPLES], axis=-1)], axis=-1)


def primitive(states):
    result = []
    for name in ("fast", "slow"):
        state = states[name]
        result.extend((state.boundary[0, 0] - state.boundary[0, 1],
                       state.ready[0, 0] - state.ready[0, 1]))
    return np.array(result, dtype=np.float64)


def state_record(state):
    return dict(core_id=state.core_id, cursor=state.cursor, physical_time=state.physical_time,
                boundary=state.boundary.tolist(), ready=state.ready.tolist(), memory=state.memory.tolist(),
                receipt=state.receipt, receipt_cursor=state.receipt_cursor)


class ObservationBank:
    """Observation-only state; task family, label, seed and horizon are absent."""

    def __init__(self, cells):
        if tuple(cells) != ("fast", "slow"):
            raise ValueError("The published fast, slow order is required")
        self.cells = cells
        self.states = {name: cell.initial() for name, cell in cells.items()}
        self.margins = np.zeros(2)
        self.gate, self.bayes = CLOCK.ExpertGate(), CLOCK.UnknownBayesBank()
        self.ewma = np.zeros(4)
        decays = []
        for cell in cells.values():
            q = affine_coefficients(np.zeros(4), cell.core["blocks.0.time.bias"].astype(np.float64),
                                    cell.config.dt_min, cell.config.dt_max)
            decays.extend((q["db"][0], q["da"][0]))
        self.decays = np.asarray(decays)
        self.last, self.total, self.calls = 0., 0., 0
        self.closed = False
        self.before_query = None

    def observe(self, inputs):
        if self.closed or np.iscomplexobj(inputs):
            raise ValueError("Open bank and real observations required")
        x = np.asarray(inputs, dtype=np.float64)
        if x.shape != (32,) or not np.isfinite(x).all() or np.max(abs(x)) > 1 or x[0] not in (-1., 1.):
            raise ValueError("Binary observed first coordinate in numeric32 required")
        gate_forecast, bayes_forecast = self.gate.forecast(self.margins), self.bayes.forecast()
        next_states, margins = {}, []
        for name, cell in self.cells.items():
            output, state, _ = cell.step(x, self.states[name], elapsed=1.)
            self.calls += 1
            next_states[name] = state
            margins.append(CLOCK.margin(output))
        self.gate.observe(gate_forecast, int(x[0]))
        self.bayes.observe(bayes_forecast, int(x[0]))
        self.states, self.margins = next_states, np.asarray(margins)
        self.ewma = self.decays * self.ewma + (1 - self.decays) * x[0] * np.array([1., -1., 1., -1.])
        self.last, self.total = float(x[0]), self.total + float(x[0])

    def terminal(self, *, ablate=False):
        if self.closed:
            raise ValueError("Exactly one terminal query required")
        self.before_query = dict(self.states)
        states, margins = {}, []
        for name, cell in self.cells.items():
            output, state, _ = cell.step(np.zeros(32), self.states[name], elapsed=1.)
            self.calls += 1
            states[name] = state
            margins.append(CLOCK.margin(output))
        ewma = self.decays * self.ewma
        h = features(primitive(states))
        e = features(ewma)
        gate_weights = CLOCK.weights(self.gate.log_weights)
        baselines = dict(hcsn_fast=margins[0], hcsn_slow=margins[1],
                         hcsn_equal=float(sum(margins) / 3),
                         clock_gate=float(gate_weights[:2] @ margins),
                         unknown_bayes=self.bayes.latent_score(),
                         ewma_fast=float(ewma[0]), ewma_slow=float(ewma[2]),
                         last=self.last, majority=self.total, uniform=0.)
        ablations = {}
        if ablate:
            erased = {}
            for name, cell in self.cells.items():
                previous = self.before_query[name]
                cleared = replace(previous, boundary=immutable(np.zeros_like(previous.boundary)),
                                  ready=immutable(np.zeros_like(previous.ready)),
                                  memory=immutable(np.zeros_like(previous.memory)))
                _, erased[name], _ = cell.step(np.zeros(32), cleared, elapsed=1.)
                self.calls += 1
            for mode, names in (("erase_fast", ("fast",)), ("erase_slow", ("slow",)),
                                ("erase_both", ("fast", "slow"))):
                mixed = {name: erased[name] if name in names else states[name] for name in states}
                ablations[mode] = features(primitive(mixed))
        self.states, self.ewma, self.margins, self.closed = states, ewma, np.asarray(margins), True
        return dict(hcsn=h, ewma=e, baselines=baselines, ablations=ablations,
                    core_calls=self.calls, gate_weights=gate_weights.copy(),
                    states={name: state_record(state) for name, state in states.items()})

    def prior(self, representation):
        """Scale the authored fast sign by its constant-input equilibrium."""
        w = np.zeros((2, len(FEATURE_NAMES)), dtype=np.float64)
        if representation == "hcsn":
            cell = self.cells["fast"]
            x = np.zeros(32)
            x[0] = 1.
            hidden = cell.core["input_projection.weight"] @ x + cell.core["input_projection.bias"]
            normalized = hidden / np.sqrt(np.mean(hidden * hidden) + cell.config.rms_eps)
            drive = cell.core["blocks.0.drive.weight"] @ normalized + cell.core["blocks.0.drive.bias"]
            q = affine_coefficients(drive, cell.core["blocks.0.time.bias"].astype(np.float64),
                                    cell.config.dt_min, cell.config.dt_max)
            ready = q["ra"] / (1 - q["da"])
            boundary = (q["g"] * ready + q["rb"]) / (1 - q["db"])
            denominator = float(boundary[0] - boundary[1])
            if denominator <= 0:
                raise ValueError("The authored fast equilibrium must have positive orientation")
        elif representation == "ewma":
            denominator = 1.
        else:
            raise ValueError("Unknown fixed representation")
        w[:, 0] = (-.5 / denominator, .5 / denominator)
        return w


def frozen_field(value):
    raw = np.asarray(value)
    if np.iscomplexobj(raw) or raw.shape != (2, 24) or not np.isfinite(raw).all():
        raise ValueError("Finite real two-by-24 readout required")
    field = immutable(raw, "<f4")
    if not np.isfinite(field).all():
        raise ValueError("Stored readout must remain finite after F32 conversion")
    if not np.array_equal(field[0], -field[1]):
        raise ValueError("Stored binary field must be exactly centered")
    return field


def score(field, design):
    if np.iscomplexobj(field) or np.iscomplexobj(design):
        raise ValueError("Real readout and design required before conversion")
    values = np.asarray(design, dtype=np.float64) @ np.asarray(field, dtype=np.float64).T
    return values[..., 1] - values[..., 0]


def dumps_fields(fields, binding):
    arrays = {name: frozen_field(value) for name, value in fields.items()}
    metadata = dict(schema=WEIGHT_SCHEMA, feature_contract=FEATURE_CONTRACT, binding=binding)
    stream = io.BytesIO()
    np.savez(stream, metadata=np.frombuffer(json.dumps(metadata, sort_keys=True, allow_nan=False).encode(), dtype="u1"),
             **arrays)
    return stream.getvalue()


def loads_fields(raw, binding):
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        metadata = json.loads(data["metadata"].tobytes())
        if metadata != dict(schema=WEIGHT_SCHEMA, feature_contract=FEATURE_CONTRACT, binding=binding):
            raise ValueError("Stored field binding changed")
        return {name: frozen_field(data[name]) for name in data.files if name != "metadata"}


def field_hash(field):
    if np.iscomplexobj(field):
        raise ValueError("Real readout required before conversion")
    return hashlib.sha256(np.asarray(field, dtype="<f4").tobytes()).hexdigest()
