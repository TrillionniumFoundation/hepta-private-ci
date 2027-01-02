"""Explicit owner/phase wrapper with a bounded terminal sign repair."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

BASELINE = Path(__file__).resolve().parents[1] / "quadratic_readout_fp32_20270101"
sys.path.insert(0, str(BASELINE))
import consumer as baseline_consumer

if Path(baseline_consumer.__file__).resolve() != BASELINE / "consumer.py":
    raise ImportError("baseline consumer imported outside the frozen sibling")

SCHEMA = "hepta.hcsn.terminal-sign-projection.v1"
TAU = float.fromhex("0x1.47b248p-6")  # Smallest binary32 >= original .020001.
RADIUS = .125
BUDGET_MARGIN = RADIUS - TAU  # Exact binary64 difference of the two fixed dyadics.
REASON = {"observation": 0, "same_sign": 1, "zero_proposal": 2, "radius": 3, "projected": 4}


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


def project_margin(parent_margin, proposal):
    m, q = float(parent_margin), float(proposal)
    if not math.isfinite(m) or not math.isfinite(q):
        raise ValueError("finite parent margin and proposal required")
    if q == 0:
        return m, "zero_proposal"
    sign = 1 if q > 0 else -1
    if sign == (1 if m > 0 else -1):
        return m, "same_sign"
    if abs(m) > BUDGET_MARGIN:
        return m, "radius"
    return sign * TAU, "projected"


class ProjectedStem:
    """The original producer owns cursor, physical time, and complete core state."""
    def __init__(self, kernel, contract=ClockContract()):
        if contract != ClockContract():
            raise ValueError("only the frozen 65-event owner contract is qualified")
        bridge = baseline_consumer.QuadraticStem(
            BASELINE / "frozen_source", BASELINE / "frozen_inputs/PARENT.npz", kernel)
        self.parent, self.kernel, self.contract = bridge.parent, kernel, contract
        identity = dict(schema=SCHEMA, core_id=self.parent.core_id, parent_sha256=baseline_consumer.PARENT_SHA,
                        readout_sha256=kernel.artifact_sha256, kernel_source_sha256=kernel.source_sha256,
                        projection_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                        owner=contract.owner, query_cursor=contract.query_cursor,
                        query_absolute_time=contract.query_absolute_time,
                        tau_hex=TAU.hex(), radius_hex=RADIUS.hex(), budget_margin_hex=BUDGET_MARGIN.hex())
        self.identity = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        self.core_id = self.parent.core_id
        self.step_attempts = self.step_returns = self.readout_attempts = 0
        self.parent_seconds = self.readout_seconds = 0.

    def initial(self):
        return PhaseState(self.parent.initial(), self.identity, False)

    def step(self, inputs, state=None, *, elapsed=1., phase, clock_owner):
        state = self.initial() if state is None else state
        if (not isinstance(state, PhaseState) or state.owner_identity != self.identity
                or type(state.completed) is not bool or state.completed or clock_owner != self.contract.owner):
            raise ValueError("state/task clock owner or completed frontier mismatch")
        if phase not in ("observation", "terminal_query"):
            raise ValueError("explicit observation or terminal_query phase required")
        if (isinstance(elapsed, (bool, np.bool_))
                or not isinstance(elapsed, (int, float, np.floating))
                or not math.isfinite(float(elapsed)) or not 0 <= elapsed <= 1e6):
            raise ValueError("finite physical elapsed time required")
        self.parent.validate_state(state.core)
        cursor = state.core.cursor + 1
        physical_time = state.core.physical_time + float(elapsed)
        if phase == "terminal_query":
            if cursor != self.contract.query_cursor or physical_time != self.contract.query_absolute_time:
                raise ValueError("terminal query outside its absolute owner deadline/frontier")
        elif cursor >= self.contract.query_cursor or physical_time > self.contract.query_absolute_time:
            raise ValueError("observation at or beyond the declared query frontier")
        self.step_attempts += 1
        started = time.perf_counter()
        try:
            old, core, features = self.parent.step(inputs, state.core, elapsed=elapsed)
        finally:
            self.parent_seconds += time.perf_counter() - started
        self.step_returns += 1
        result, proposal, reason = old, 0., "observation"
        if phase == "terminal_query":
            self.readout_attempts += 1
            started = time.perf_counter()
            try:
                proposal = float(self.kernel.predict(features.reshape(1, 11))[0])
            finally:
                self.readout_seconds += time.perf_counter() - started
            margin, reason = project_margin(old[9] - old[8], proposal)
            if reason == "projected":
                pair = np.asarray([-margin / 2, margin / 2], dtype="<f4")
                result = old.copy()
                for first, last in baseline_consumer.PAIRS:
                    result[first:last+1] = pair
        next_state = PhaseState(core, self.identity, phase == "terminal_query")
        return result, next_state, features, old, dict(
            phase=phase, proposal=proposal, reason=reason,
            margin_change=float((result[9] - result[8]) - (old[9] - old[8])))
