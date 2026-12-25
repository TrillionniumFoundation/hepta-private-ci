"""Observable full-law HCSNQ001 state and readout memory; no alternative neuron."""

from dataclasses import dataclass
import numpy as np

CELLS, ACTIVE, AGE = 8, 40, 8
LOW, HIGH = -0.45, -0.05
STATE_SIZE, FEATURE_SIZE = 400, 415


def finite_array(value, shape, name):
    out = np.array(value, dtype=np.float64, copy=True)
    if out.shape != shape or not np.all(np.isfinite(out)):
        raise ValueError(f"invalid {name}: expected finite {shape}")
    out.setflags(write=False)
    return out


def integer(value, name, minimum=0):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise ValueError(f"{name} must be an integer")
    if value < minimum:
        raise ValueError(f"{name} below {minimum}")
    return int(value)


@dataclass(frozen=True)
class VisibleState:
    """Only law state, readout history and the resource ledger are visible.

    readout_sum contains the four upper-layer normalized boundary sums after
    completed ticks. Neither a target label nor a reconstruction target enters.
    The caller must provide actual native/qualified QVI states, not a proxy RNN.
    """

    boundary: np.ndarray
    active: np.ndarray
    age: np.ndarray
    escape: np.ndarray
    readout_sum: np.ndarray
    held_input: np.ndarray
    step_count: int
    remaining_budget: int

    def __post_init__(self):
        shapes = (("boundary", (8,)), ("active", (8, 40)), ("age", (8, 8)),
                  ("escape", (8,)), ("readout_sum", (4,)), ("held_input", (5,)))
        for name, shape in shapes:
            object.__setattr__(self, name, finite_array(getattr(self, name), shape, name))
        for name in ("step_count", "remaining_budget"):
            object.__setattr__(self, name, integer(getattr(self, name), name))
        if np.any(self.boundary < LOW - 2e-14) or np.any(self.boundary > HIGH + 2e-14):
            raise ValueError("boundary outside native contract")
        masses = np.concatenate((self.active, self.age, self.escape[:, None]), axis=1)
        if np.min(masses) < -2e-14 or np.max(np.abs(masses.sum(axis=1) - 1)) > 1e-9:
            raise ValueError("invalid per-cell probability mass")
        if np.any(np.abs(self.readout_sum) > self.step_count + 1e-9):
            raise ValueError("readout memory outside observable tick bound")

    @classmethod
    def from_payload(cls, payload):
        names = {"boundary", "active", "age", "escape", "readout_sum", "held_input",
                 "step_count", "remaining_budget"}
        if set(payload) != names:
            raise ValueError("visible payload must contain only the eight declared fields")
        return cls(**payload)

    def features(self, maximum_steps, budget_cap):
        maximum_steps = integer(maximum_steps, "maximum_steps", 1)
        budget_cap = integer(budget_cap, "budget_cap", 1)
        if self.step_count > maximum_steps or self.remaining_budget > budget_cap:
            raise ValueError("state exceeds declared feature profile")
        boundary = 2 * (self.boundary - LOW) / (HIGH - LOW) - 1
        # The frozen depth-zero decoder convention duplicates the final boundary.
        mean = self.readout_sum / self.step_count if self.step_count else boundary[4:]
        return np.concatenate((boundary, self.active.ravel(), self.age.ravel(),
                               self.escape, mean, boundary[4:], self.held_input,
                               [self.step_count / maximum_steps,
                                self.remaining_budget / budget_cap]))


def visible_batch(trace, depth, remaining_budget, held_input):
    """Read genuine qvi_batch/native-equivalent states without any targets."""
    depth = integer(depth, "depth")
    state = trace.state(depth)
    held_input = finite_array(held_input, (len(state.boundary), 5), "held input")
    total = np.zeros((len(state.boundary), 4))
    for tick in trace.steps[:depth]:
        total += 2 * (tick.state.boundary[:, 4:] - LOW) / (HIGH - LOW) - 1
    return [VisibleState(state.boundary[i], state.active[i], state.age[i], state.escape[i],
                         total[i], held_input[i], depth, remaining_budget)
            for i in range(len(state.boundary))]


@dataclass(frozen=True)
class ActionCost:
    name: str
    spend: int
    reserve_after: int

    def __post_init__(self):
        if not self.name:
            raise ValueError("action needs a name")
        for name in ("spend", "reserve_after"):
            object.__setattr__(self, name, integer(getattr(self, name), name))


@dataclass(frozen=True)
class Decision:
    action_index: int
    action: str
    predicted_value: float
    predicted_moment: float
    charged_units: int
    remaining_after: int
