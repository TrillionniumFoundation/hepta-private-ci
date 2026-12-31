"""Independent causal plant and outcomes for the frozen numeric Cell task.

This module imports no model, weight compiler, field formula or HCSN solver.
Controllers receive four public scalars; latent plant state is used only by the
simulator, sensor, outcome scorer and retained audit records.
"""

from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np


TRACE_COLUMNS = (
    "tick", "signal", "target", "uncertainty", "budget_fraction_before",
    "proposed_command", "applied_command", "external_force", "position_before",
    "velocity_before", "position_after", "velocity_after", "remaining_impulse",
    "tracking_squared", "safety_squared", "observation_state_index",
)


@dataclass(frozen=True)
class Scenario:
    seed: int
    family: str
    initial_position: float
    initial_velocity: float
    noise_sigma: float
    delay_ticks: int
    targets: np.ndarray
    standardized_noise: np.ndarray
    forces: np.ndarray

    def identity(self):
        metadata = dict(seed=self.seed, family=self.family,
                        initial_position=self.initial_position,
                        initial_velocity=self.initial_velocity,
                        noise_sigma=self.noise_sigma, delay_ticks=self.delay_ticks)
        digest = hashlib.sha256(json.dumps(metadata, sort_keys=True, allow_nan=False).encode())
        for value in (self.targets, self.standardized_noise, self.forces):
            digest.update(np.asarray(value, dtype="<f8").tobytes())
        return digest.hexdigest()


def make_scenario(protocol, index):
    """Generate fixed exogenous inputs, never model outputs or future labels."""
    seed = protocol["seeds"][index]
    rng = np.random.Generator(np.random.PCG64(seed))
    plant, sensor, target = (protocol[key] for key in ("plant", "sensor", "target"))
    steps = protocol["steps"]
    initial_position = float(rng.uniform(*plant["initial_position_bounds"]))
    initial_velocity = float(rng.uniform(*plant["initial_velocity_bounds"]))
    amplitude = float(rng.uniform(*target["amplitude_bounds"]))
    sign = 1.0 if rng.integers(0, 2) else -1.0
    amplitude *= sign
    family = target["families"][index % 4]
    quarter = steps // 4
    if family == "constant":
        targets = np.full(steps, amplitude)
    elif family == "reversal":
        targets = np.r_[np.full(steps // 2, amplitude), np.full(steps // 2, -amplitude)]
    elif family == "two_switch":
        targets = np.repeat([0.0, amplitude, -amplitude, 0.0], quarter)
    elif family == "ramp":
        targets = np.r_[np.linspace(0.0, amplitude, steps // 2),
                        np.linspace(-amplitude, 0.0, steps // 2)]
    else:
        raise ValueError("unknown task family")
    noise_sigma = float(sensor["noise_standard_deviations"][(index // 4) % 4])
    delay = int(sensor["delay_ticks"][(index + index // 4) % 4])
    noise = rng.standard_normal(steps)
    forces = rng.uniform(*plant["continuous_force_bounds"], size=steps)
    forces += rng.uniform(*plant["hidden_bias_bounds"])
    burst_start = int(rng.integers(plant["burst_start_low"], plant["burst_start_high_exclusive"]))
    burst_sign = 1.0 if rng.integers(0, 2) else -1.0
    forces[burst_start:burst_start + plant["burst_ticks"]] += burst_sign * plant["burst_force"]
    for array in (targets, noise, forces):
        array.setflags(write=False)
    return Scenario(seed, family, initial_position, initial_velocity,
                    noise_sigma, delay, targets, noise, forces)


def plant_step(position, velocity, command, force, parameters):
    """The declared discrete physical environment, independent of HCSN dynamics."""
    values = (position, velocity, command, force)
    if not all(math.isfinite(value) for value in values) or abs(command) > 1:
        raise ValueError("finite plant state and bounded actual command required")
    dt = parameters["dt"]
    acceleration = (command + force - parameters["damping"] * velocity
                    - parameters["stiffness"] * position) / parameters["mass"]
    next_velocity = velocity + dt * acceleration
    next_position = position + dt * next_velocity
    if not math.isfinite(next_position) or not math.isfinite(next_velocity):
        raise ArithmeticError("nonfinite plant transition")
    return float(next_position), float(next_velocity)


def apply_budget(proposed, remaining, dt):
    """Apply a bounded physical command and charge its actual impulse."""
    if (not all(math.isfinite(value) for value in (proposed, remaining, dt))
            or remaining < 0 or dt <= 0):
        raise ValueError("finite proposal and nonnegative remaining budget required")
    bounded = min(1.0, max(-1.0, proposed))
    charge = min(remaining, dt * abs(bounded))
    applied = math.copysign(charge / dt, bounded) if charge else 0.0
    after = remaining - charge
    if after < 0 or abs(applied) > 1 + 1e-15:
        raise ArithmeticError("actuation budget invariant")
    return applied, after, charge


def observe(scenario, positions, tick, remaining, protocol):
    """Only present/past measurements and the current setpoint reach a controller."""
    source_index = max(0, tick - scenario.delay_ticks)
    if source_index >= len(positions):
        raise ValueError("observation requests a future plant state")
    raw = positions[source_index] + scenario.noise_sigma * scenario.standardized_noise[tick]
    lower, upper = protocol["sensor"]["signal_clip"]
    signal = min(upper, max(lower, float(raw)))
    age = tick - source_index
    uncertainty = min(1.0, scenario.noise_sigma / .12 + .06 * age)
    budget = remaining / protocol["actuation"]["initial_impulse_budget"]
    coordinates = (signal, float(scenario.targets[tick]), uncertainty, budget)
    if (not all(math.isfinite(value) for value in coordinates)
            or not -1 <= coordinates[0] <= 1 or not -1 <= coordinates[1] <= 1
            or not 0 <= uncertainty <= 1 or not 0 <= budget <= 1):
        raise ValueError("public observation outside the four-coordinate contract")
    return coordinates, source_index, raw != signal


def run_scenario(scenario, controller, protocol):
    """Run a causal rollout; the controller has no Scenario or latent-state handle."""
    steps = protocol["steps"]
    if any(np.asarray(a).shape != (steps,) for a in
           (scenario.targets, scenario.standardized_noise, scenario.forces)):
        raise ValueError("complete bounded scenario arrays required")
    position, velocity = scenario.initial_position, scenario.initial_velocity
    positions = [position]
    initial_budget = protocol["actuation"]["initial_impulse_budget"]
    remaining = float(initial_budget)
    dt = protocol["plant"]["dt"]
    trace = np.empty((steps, len(TRACE_COLUMNS)), dtype=np.float64)
    features = np.zeros((steps, 14), dtype=np.float64)
    phases = np.zeros((steps, 6), dtype=np.float64)
    feature_present = np.zeros(steps, dtype=bool)
    phase_present = np.zeros(steps, dtype=bool)
    saturation_count = 0
    charges = []
    for tick in range(steps):
        public, source_index, saturated = observe(scenario, positions, tick, remaining, protocol)
        saturation_count += int(saturated)
        proposed, details = controller(public)
        if not isinstance(details, dict) or set(details) - {"features", "phases"}:
            raise ValueError("unknown controller diagnostics")
        proposed = float(proposed)
        applied, remaining, charge = apply_budget(proposed, remaining, dt)
        next_position, next_velocity = plant_step(position, velocity, applied,
                                                   float(scenario.forces[tick]), protocol["plant"])
        tracking = (next_position - public[1]) ** 2
        safety = max(0.0, abs(next_position) - 1.0) ** 2
        trace[tick] = (tick, *public, proposed, applied, scenario.forces[tick],
                       position, velocity, next_position, next_velocity, remaining,
                       tracking, safety, source_index)
        for key, target, present, width in (("features", features, feature_present, 14),
                                            ("phases", phases, phase_present, 6)):
            if key in details:
                value = np.asarray(details[key], dtype=np.float64)
                if value.shape != (width,) or not np.all(np.isfinite(value)):
                    raise ValueError("invalid retained controller diagnostics")
                target[tick] = value
                present[tick] = True
        charges.append(charge)
        position, velocity = next_position, next_velocity
        positions.append(position)
    if not np.all(np.isfinite(trace)):
        raise ArithmeticError("nonfinite retained rollout")
    used = math.fsum(charges)
    if used > initial_budget + 1e-12 or abs(used + remaining - initial_budget) > 1e-12:
        raise ArithmeticError("full trajectory budget did not reconcile")
    column = {name: index for index, name in enumerate(TRACE_COLUMNS)}
    tracking = float(np.mean(trace[:, column["tracking_squared"]]))
    safety = float(np.mean(trace[:, column["safety_squared"]]))
    effort = used / initial_budget
    objective = protocol["objective"]
    total = tracking + objective["effort_weight"] * effort + objective["safety_weight"] * safety
    metrics = dict(seed=scenario.seed, family=scenario.family, input_sha256=scenario.identity(),
                   tracking_mse=tracking, safety_cost=safety, impulse_used=used,
                   impulse_fraction=effort, total_task_cost=float(total),
                   final_absolute_error=abs(position - float(scenario.targets[-1])),
                   maximum_absolute_position=float(np.max(np.abs(trace[:, column["position_after"]]))),
                   nonzero_actuation_steps=int(np.count_nonzero(trace[:, column["applied_command"]])),
                   exhausted_budget=remaining <= 1e-12, sensor_saturation_steps=saturation_count,
                   completed_steps=steps, budget_reconciled=True)
    return metrics, dict(trace=trace, features=features, phases=phases,
                         feature_present=feature_present, phase_present=phase_present)


def audit_trace(scenario, arrays, protocol):
    """Replay saved actions with a separate expanded recurrence and sensor path.

    This auditor never calls plant_step, apply_budget, observe or a controller.
    It checks outcomes/accounting, not whether a policy is scientifically useful.
    """
    trace = np.asarray(arrays["trace"], dtype=np.float64)
    if trace.shape != (protocol["steps"], len(TRACE_COLUMNS)) or not np.all(np.isfinite(trace)):
        raise ValueError("audit requires the complete finite trace")
    dt = protocol["plant"]["dt"]
    mass = protocol["plant"]["mass"]
    damping = protocol["plant"]["damping"]
    stiffness = protocol["plant"]["stiffness"]
    initial_budget = protocol["actuation"]["initial_impulse_budget"]
    budget = initial_budget
    x, velocity = scenario.initial_position, scenario.initial_velocity
    positions = [x]
    maximum_error = 0.0
    for tick, row in enumerate(trace):
        source = max(0, tick - scenario.delay_ticks)
        raw = positions[source] + scenario.noise_sigma * scenario.standardized_noise[tick]
        signal = float(np.clip(raw, *protocol["sensor"]["signal_clip"]))
        uncertainty = min(1.0, scenario.noise_sigma / .12 + .06 * (tick - source))
        proposed = row[5]
        intended = float(np.clip(proposed, -1.0, 1.0))
        magnitude = min(abs(intended), budget / dt)
        applied = (-magnitude if intended < 0 else magnitude) if magnitude else 0.0
        charge = dt * abs(applied)
        after_budget = max(0.0, budget - charge)
        force = float(scenario.forces[tick])
        next_velocity = ((1 - dt * damping / mass) * velocity
                         - dt * stiffness / mass * x + dt / mass * (applied + force))
        next_x = x + dt * next_velocity
        target = float(scenario.targets[tick])
        expected = np.array((tick, signal, target, uncertainty, budget / initial_budget,
                             proposed, applied, force, x, velocity, next_x, next_velocity,
                             after_budget, (next_x - target) ** 2,
                             max(0.0, abs(next_x) - 1) ** 2, source))
        error = float(np.max(np.abs(row - expected)))
        maximum_error = max(maximum_error, error)
        if error > 1e-12:
            raise ValueError(f"independent trace replay failed at tick {tick}: {error}")
        x, velocity, budget = next_x, next_velocity, after_budget
        positions.append(x)
    return dict(all_passed=True, checked_steps=len(trace), absolute_tolerance=1e-12,
                maximum_absolute_error=maximum_error,
                scope="causal observations, actual commands, plant recurrence, outcomes and budget")
