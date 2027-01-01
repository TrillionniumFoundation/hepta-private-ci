"""One directly assigned finite-horizon, impulse-cost-aware compact readout.

The policy exactly minimizes a one-variable constant-command surrogate before
F32 serialization, then replans from stored coefficients on each observed tick.
Matrix powers come from the declared plant, not labels, gradients or a search.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

from .artifacts import CheckpointReader, TensorSpec, write_checkpoint
from .compact import CompactProgrammableStem


SCHEMA = "hepta.hcsn.declared-budget-controller.v1"
HORIZON = 64
PLANT = dict(dt=.1, mass=1.0, damping=.7, stiffness=.15)
INITIAL_IMPULSE = .9
EFFORT_WEIGHT = .05
COEFFICIENT_NAMES = ("signal_weight", "observed_velocity_weight", "innovation_weight",
                     "inverse_tracking_quadratic", "half_impulse_l1_penalty")
PROFILE_NAMES = ("dt", "initial_impulse", "velocity_ema_new_weight", "maximum_command")


def source_identity():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def direct_assignment():
    """Analytic coefficients of the fixed known plant and declared scalar cost."""
    dt, mass, damping, stiffness = (PLANT[name] for name in ("dt", "mass", "damping", "stiffness"))
    a = np.array([[1 - dt * dt * stiffness / mass, dt * (1 - dt * damping / mass)],
                  [-dt * stiffness / mass, 1 - dt * damping / mass]], dtype=np.float64)
    b = np.array([dt * dt / mass, dt / mass], dtype=np.float64)
    transition = np.eye(2)
    response = np.zeros(2)
    sum_g2 = sum_g = sum_gx = sum_gv = 0.0
    coefficients = []
    for remaining in range(1, HORIZON + 1):
        transition = a @ transition
        response = a @ response + b
        gain = float(response[0])
        sum_g2 += gain * gain
        sum_g += gain
        sum_gx += gain * transition[0, 0]
        sum_gv += gain * transition[0, 1]
        coefficients.append(((sum_g - sum_gx) / HORIZON,
                             -sum_gv / HORIZON,
                             sum_g / HORIZON,
                             HORIZON / sum_g2,
                             EFFORT_WEIGHT * remaining * dt / INITIAL_IMPULSE / 2))
    profile = np.array([dt, INITIAL_IMPULSE, dt * damping / mass, 1.0], dtype=np.float32)
    return dict(horizon_coefficients=np.asarray(coefficients, dtype=np.float32),
                runtime_profile=profile, episode_horizon=np.array([HORIZON], dtype=np.float32))


def tensor_specs():
    return [
        TensorSpec("horizon_coefficients", (HORIZON, 5),
                   assignment="analytic constant-command quadratic and L1 impulse cost from declared plant"),
        TensorSpec("runtime_profile", (4,),
                   assignment="declared dt, initial impulse, damping-pole observer and command cap"),
        TensorSpec("episode_horizon", (1,), category="buffer",
                   assignment="public episode length; controller clock resets at each episode")]


def metadata(base):
    return dict(
        schema=SCHEMA, base_model_digest=base.model_digest, base_checkpoint_digest=base.base_digest,
        base_generation=base.generation, installation_version=1, plant=PLANT, horizon=HORIZON,
        initial_impulse=INITIAL_IMPULSE, effort_weight=EFFORT_WEIGHT,
        coefficient_order=list(COEFFICIENT_NAMES), profile_order=list(PROFILE_NAMES),
        stored_parameter_count=324, stored_buffer_count=1,
        public_inputs=["current bounded measured position", "current target", "sensor quality score",
                       "remaining impulse fraction", "public horizon and resettable episode tick"],
        velocity="causal EMA of finite differences of measured position; no true velocity access",
        sensor_quality_score="validated by compact field; not used as a calibrated posterior",
        forecast="current target held constant; zero unknown future force; no target-family or future-target access",
        control_constraint="absolute command <= min(1, remaining_impulse/(dt*remaining_ticks))",
        derivation="exact scalar soft threshold for constant-command quadratic tracking plus L1 impulse cost",
        compact_usage="actual CTRL innovation channel; replace drive readout, retain the other thirteen channels",
        runtime_scope="one numerical control component; not the primary RSI foundation architecture",
        compiler_source_sha256=source_identity(), gradient_steps=0, numerical_optimizer_calls=0,
        fitted_examples=0, searched_candidates=0, semantic_generalization_measured=False)


def write_assignment(directory, base):
    if not isinstance(base, CompactProgrammableStem):
        raise TypeError("actual loaded compact checkpoint required")
    assignment = direct_assignment()

    def fill(spec, offset, count):
        return assignment[spec.name].reshape(-1)[offset:offset + count].copy()

    return write_checkpoint(directory, tensor_specs(), fill, metadata=metadata(base), max_chunk_bytes=1 << 20)


class BudgetAwareController:
    """A resettable causal episode controller with no Scenario handle."""

    def __init__(self, base, assignment_directory):
        self.base = base
        self.reader = CheckpointReader(assignment_directory, cache_chunks=3)
        try:
            if json.dumps(self.reader.manifest["metadata"], sort_keys=True) != json.dumps(metadata(base), sort_keys=True):
                raise ValueError("budget-controller specification, source or base identity mismatch")
            specs = {spec.name: spec for spec in tensor_specs()}
            if set(specs) != set(self.reader.tensors):
                raise ValueError("missing or unconsumed controller coefficients")
            for name, spec in specs.items():
                tensor = self.reader.tensors[name]
                if (tuple(tensor["shape"]) != spec.shape or tensor["category"] != spec.category
                        or tensor["owner"] != spec.owner or tensor["assignment"] != spec.assignment):
                    raise ValueError("controller tensor layout mismatch")
            counts = self.reader.manifest["counts"]
            if counts["parameter_scalars"] != 324 or counts["buffer_scalars"] != 1:
                raise ValueError("controller parameter count mismatch")
            self.coefficients = self.reader.read_slice("horizon_coefficients", 0, HORIZON * 5).reshape(HORIZON, 5).astype(float)
            self.dt, self.initial_impulse, self.alpha, self.maximum_command = map(
                float, self.reader.read_slice("runtime_profile", 0, 4))
            horizon = float(self.reader.read_slice("episode_horizon", 0, 1)[0])
            if (horizon != HORIZON or not 0 < self.alpha <= 1 or self.dt <= 0
                    or self.initial_impulse <= 0 or self.maximum_command != 1
                    or np.any(self.coefficients[:, 3] <= 0) or np.any(self.coefficients[:, 4] < 0)):
                raise ValueError("invalid policy profile or convex cost coefficients")
            self.tick = 0
            self.previous_signal = None
            self.velocity = 0.0
            self.base_identity = base.model_digest
            self.assignment_digest = hashlib.sha256((Path(assignment_directory) / "manifest.json").read_bytes()).hexdigest()
            identity = (b"hepta.hcsn.budget-controller.install.v1\0" + bytes.fromhex(self.base_identity)
                        + bytes.fromhex(self.assignment_digest))
            self.model_digest = hashlib.sha256(identity).hexdigest()
            self.last_diagnostics = None
        except Exception:
            self.reader.close()
            raise

    def __call__(self, public):
        if self.tick >= HORIZON:
            raise ValueError("episode exhausted; an explicit controller reset is required")
        if self.base.model_digest != self.base_identity:
            raise ValueError("bound compact base changed")
        features = self.base.field("CTRL", public)
        signal, _, _, budget_fraction = map(float, public)
        if self.previous_signal is not None:
            derivative = (signal - self.previous_signal) / self.dt
            self.velocity = (1 - self.alpha) * self.velocity + self.alpha * derivative
        self.previous_signal = signal
        remaining = HORIZON - self.tick
        signal_weight, velocity_weight, error_weight, inverse_q, half_l1 = self.coefficients[remaining - 1]
        benefit = signal_weight * signal + velocity_weight * self.velocity + error_weight * features[3]
        # Two ReLU units implement the closed-form signed soft threshold.
        unconstrained = (max(benefit - half_l1, 0.0) - max(-benefit - half_l1, 0.0)) * inverse_q
        limit = min(self.maximum_command, budget_fraction * self.initial_impulse / (self.dt * remaining))
        command = min(limit, max(-limit, unconstrained))
        features = features.copy()
        features[0] = command
        self.last_diagnostics = dict(tick=self.tick, remaining_ticks=remaining,
                                     observed_velocity=self.velocity, signed_benefit=float(benefit),
                                     half_l1=float(half_l1), unconstrained=float(unconstrained),
                                     pacing_limit=limit, command=command)
        self.tick += 1
        return command, dict(features=features)

    def close(self):
        self.reader.close()


class PacedPDController:
    """A fixed simple baseline: old PD gains, same observer and budget pacing."""

    def __init__(self, protocol):
        self.settings = protocol["baseline"]
        declared_dt = protocol["plant"]["dt"]
        self.dt = float(np.float32(declared_dt))
        self.initial_impulse = float(np.float32(protocol["actuation"]["initial_impulse_budget"]))
        self.horizon = protocol["steps"]
        self.alpha = float(np.float32(declared_dt * protocol["plant"]["damping"] / protocol["plant"]["mass"]))
        self.tick = 0
        self.previous_signal = None
        self.velocity = 0.0

    def __call__(self, public):
        signal, target, _, budget = map(float, public)
        if self.tick >= self.horizon:
            raise ValueError("episode clock exhausted")
        if self.previous_signal is not None:
            self.velocity = ((1 - self.alpha) * self.velocity
                             + self.alpha * (signal - self.previous_signal) / self.dt)
        self.previous_signal = signal
        command = (self.settings["kp"] * (target - signal)
                   + self.settings["feedforward_stiffness"] * target
                   - self.settings["kd"] * self.velocity)
        limit = min(1.0, budget * self.initial_impulse / (self.dt * (self.horizon - self.tick)))
        self.tick += 1
        return min(limit, max(-limit, command)), {}
