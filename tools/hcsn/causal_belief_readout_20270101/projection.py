"""Causal exact-belief veto and transparent bounded local-memory terminal readout."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

import belief
import local_memory

BASELINE = Path(__file__).resolve().parents[1] / "quadratic_readout_fp32_20270101"
sys.path.insert(0, str(BASELINE))
import consumer as baseline_consumer

if Path(baseline_consumer.__file__).resolve() != BASELINE / "consumer.py":
    raise ImportError("baseline consumer imported outside its frozen capsule")

SCHEMA = "hepta.hcsn.causal-belief-local-memory.v1"
TAU = float.fromhex("0x1.47b248p-6")
RADIUS = .125
BUDGET_MARGIN = RADIUS - TAU
REASON = dict(observation=0, same_sign=1, zero_proposal=2, radius=3,
              projected=4, bayes_veto=5, memory_projected=6, memory_same_sign=7)


@dataclass(frozen=True)
class ClockContract:
    owner: str = "numeric32-task-clock-65-v1"
    query_cursor: int = 65
    query_absolute_time: float = 65.


@dataclass(frozen=True)
class PhaseState:
    core: object
    owner_identity: str
    completed: bool
    weights: tuple
    memory_bounds: tuple


def project_margin(parent_margin, proposal, posterior_sign, memory_response=0):
    m, q = float(parent_margin), float(proposal)
    if not math.isfinite(m) or not math.isfinite(q):
        raise ValueError("finite parent margin and proposal required")
    if type(posterior_sign) is not int or posterior_sign not in (-1, 0, 1):
        raise ValueError("exact posterior sign required")
    if type(memory_response) is not int or memory_response not in (-1, 0, 1):
        raise ValueError("fixed response parameter or no memory match required")
    local = memory_response != 0
    if local:
        sign = memory_response
    else:
        if q == 0:
            return m, "zero_proposal"
        sign = 1 if q > 0 else -1
        if posterior_sign == 0 or sign != posterior_sign:
            return m, "bayes_veto"
    if sign == (1 if m > 0 else -1):
        return m, "memory_same_sign" if local else "same_sign"
    if abs(m) > BUDGET_MARGIN:
        return m, "radius"
    return sign * TAU, "memory_projected" if local else "projected"


class ProjectedStem:
    """Original core owns all frontiers; the auxiliary state observes each accepted input."""
    def __init__(self, kernel, contract=ClockContract()):
        if contract != ClockContract():
            raise ValueError("only the fixed 64 unit-time observations and zero query profile is supported")
        bridge = baseline_consumer.QuadraticStem(
            BASELINE / "frozen_source", BASELINE / "frozen_inputs/PARENT.npz", kernel)
        self.parent, self.kernel, self.contract = bridge.parent, kernel, contract
        if np.count_nonzero(self.parent.core["input_projection.weight"][:, 1:]) != 0:
            raise ValueError("the fixed nuisance-independent parent contract changed")
        self.memory = local_memory.Parameters.load(Path(__file__).with_name("MEMORY_PARAMETERS.npz"))
        sources = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                   for name in ("projection.py", "belief.py", "local_memory.py")}
        identity = dict(schema=SCHEMA, core_id=self.parent.core_id,
                        parent_sha256=baseline_consumer.PARENT_SHA, sources=sources,
                        readout_sha256=kernel.artifact_sha256, kernel_source_sha256=kernel.source_sha256,
                        memory_sha256=local_memory.MEMORY_SHA, owner=contract.owner,
                        query_cursor=65, query_absolute_time=65., tau_hex=TAU.hex(),
                        radius_hex=RADIUS.hex(), memory_radius_hex=local_memory.RADIUS.hex())
        self.identity = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        self.core_id = self.parent.core_id
        self.step_attempts = self.step_returns = self.readout_attempts = 0
        self.belief_updates = self.distance_coordinate_updates = self.distance_pruned = 0
        self.parent_seconds = self.readout_seconds = self.auxiliary_seconds = 0.
        self.query_receipts = []

    def initial(self):
        return PhaseState(self.parent.initial(), self.identity, False, belief.INITIAL, local_memory.INITIAL)

    def step(self, inputs, state=None, *, elapsed=1., phase, clock_owner):
        state = self.initial() if state is None else state
        if (not isinstance(state, PhaseState) or state.owner_identity != self.identity
                or type(state.completed) is not bool or state.completed or clock_owner != self.contract.owner):
            raise ValueError("state/task clock owner or completed frontier mismatch")
        if phase not in ("observation", "terminal_query"):
            raise ValueError("explicit phase required")
        if (isinstance(elapsed, (bool, np.bool_))
                or not isinstance(elapsed, (int, float, np.floating)) or elapsed != 1.):
            raise ValueError("the fixed belief owner requires exactly one physical time unit per event")
        self.parent.validate_state(state.core)
        if state.core.physical_time != state.core.cursor:
            raise ValueError("owner physical time/frontier mismatch")
        cursor = state.core.cursor
        belief.validate(state.weights, min(cursor, 64))
        local_memory.validate(state.memory_bounds, cursor)
        if np.iscomplexobj(inputs):
            raise ValueError("real numeric32 input required")
        x = np.asarray(inputs, dtype=np.float64)
        if x.shape != (32,) or not np.isfinite(x).all() or np.any(abs(x) > 1):
            raise ValueError("finite numeric32 input in [-1,1] required")
        if phase == "terminal_query":
            if cursor != 64 or np.any(x != 0):
                raise ValueError("only the owner-declared all-zero query after 64 observations is supported")
        elif cursor >= 64 or x[0] not in (-1., 1.):
            raise ValueError("one binary signal observation before the query frontier required")
        self.step_attempts += 1
        started = time.perf_counter()
        try:
            old, core, features = self.parent.step(x, state.core, elapsed=elapsed)
        finally:
            self.parent_seconds += time.perf_counter() - started
        self.step_returns += 1
        started = time.perf_counter()
        weights, bounds = state.weights, state.memory_bounds
        if phase == "observation":
            weights = belief.update(weights, int(x[0]), cursor)
            bounds, coordinates, pruned = local_memory.update(bounds, x, cursor, self.memory)
            self.belief_updates += 1
            self.distance_coordinate_updates += coordinates
            self.distance_pruned += pruned
        self.auxiliary_seconds += time.perf_counter() - started
        result, proposal, reason = old, 0., "observation"
        if phase == "terminal_query":
            self.readout_attempts += 1
            started = time.perf_counter()
            try:
                proposal = float(self.kernel.predict(features.reshape(1, 11))[0])
            finally:
                self.readout_seconds += time.perf_counter() - started
            match = local_memory.certified_response(bounds)
            response = 0 if match is None else self.memory.responses[match]
            margin, reason = project_margin(old[9] - old[8], proposal, belief.decision(weights), response)
            if reason in ("projected", "memory_projected"):
                pair = np.asarray([-margin / 2, margin / 2], dtype="<f4")
                result = old.copy()
                for first, last in baseline_consumer.PAIRS:
                    result[first:last + 1] = pair
            difference, total = belief.signed_mass(weights)
            self.query_receipts.append(dict(owner_cursor=core.cursor, physical_time=core.physical_time,
                weights=[str(v) for v in weights], signed_mass=str(difference), total_mass=str(total),
                bounds=[list(p) for p in bounds], memory_parameter_index=match, reason=reason,
                parent_margin=float(old[9] - old[8]), proposal=proposal, margin=margin))
        next_state = PhaseState(core, self.identity, phase == "terminal_query", weights, bounds)
        return result, next_state, features, old, dict(phase=phase, proposal=proposal, reason=reason,
            margin_change=float((result[9] - result[8]) - (old[9] - old[8])))
