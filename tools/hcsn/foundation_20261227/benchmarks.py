"""Independent generated-input evaluation for a direct-written HCSN candidate.

The harness imports no weight compiler, never fits weights, and uses NumPy only
for numeric work. Callers supply a separately implemented analytic reference.
These checks measure typed parameter-field approximation and composed state
behavior. They do not measure natural-language or general semantic capability.

Field interface: ``field(role: int, coords: array) -> 14-vector``.
Step interface: ``step(role, coords, state) -> mapping`` containing ``state``,
``margin``, ``risk`` and ``call``; ``outputs`` is optional. State can be an
x/v/b mapping, an object with those attributes, or a three-element array.
"""

from dataclasses import dataclass
import hashlib
import itertools
import json
import math
import time
from typing import Any, Callable, Mapping, Sequence

import numpy as np


DOMAIN_LOWER = np.array([-1.0, -1.0, 0.0, 0.0])
DOMAIN_UPPER = np.array([1.0, 1.0, 1.0, 1.0])
DEFAULT_SEED = 914207
ROLES = tuple(range(7))
CHANNEL_COUNT = 14
FIELD_CHANNELS = (
    "drive", "boundary_logit", "belief_score", "innovation", "forecast", "running_utility",
    "uncertainty", "budget_gate", "continuation", "verify_margin", "learn_gate",
    "act_score", "communication", "abstain_score")


@dataclass(frozen=True)
class FieldProbe:
    identifier: str
    family: str
    role: int
    coordinates: tuple[float, float, float, float]


@dataclass(frozen=True)
class TrajectoryProbe:
    identifier: str
    family: str
    role: int
    coordinates: tuple[tuple[float, float, float, float], ...]


FieldFunction = Callable[[int, np.ndarray], Any]
StepFunction = Callable[[int, np.ndarray, Any], Mapping[str, Any]]


def _case_hash(cases: Sequence[Any]) -> str:
    encoded = [vars(case) for case in cases]
    return hashlib.sha256(json.dumps(encoded, sort_keys=True,
                                    allow_nan=False).encode()).hexdigest()


def field_probes(*, seed: int = DEFAULT_SEED,
                 random_per_role: int = 128) -> tuple[FieldProbe, ...]:
    """Generate points without reading model grid dimensions or coefficients."""
    if random_per_role < 1:
        raise ValueError("at least one independent random point per role required")
    rng = np.random.default_rng(seed)
    points = []
    for role in ROLES:
        for index, bit in enumerate(itertools.product((0, 1), repeat=4)):
            coordinate = np.where(bit, DOMAIN_UPPER, DOMAIN_LOWER)
            points.append(FieldProbe(f"r{role}/corner/{index}", "domain_corners",
                                     role, tuple(map(float, coordinate))))
        for dimension in range(4):
            for side in (0, 1):
                coordinate = rng.uniform(DOMAIN_LOWER, DOMAIN_UPPER)
                edge = DOMAIN_UPPER[dimension] if side else DOMAIN_LOWER[dimension]
                coordinate[dimension] = np.nextafter(
                    edge, DOMAIN_LOWER[dimension] if side else DOMAIN_UPPER[dimension])
                points.append(FieldProbe(f"r{role}/edge/{dimension}/{side}",
                                         "near_boundary", role,
                                         tuple(map(float, coordinate))))
        for index, coordinate in enumerate(rng.uniform(
                DOMAIN_LOWER, DOMAIN_UPPER, size=(random_per_role, 4))):
            points.append(FieldProbe(f"r{role}/random/{index}", "uniform_unseen",
                                     role, tuple(map(float, coordinate))))
        # Compose conflicting goals, high uncertainty, and constrained resources.
        for index in range(24):
            magnitude = rng.uniform(0.05, 0.98)
            signal = float(magnitude if index % 2 else -magnitude)
            points.append(FieldProbe(
                f"r{role}/composed/{index}",
                "opposing_goal_uncertainty_budget", role,
                (signal, -signal, float(rng.uniform(.8, 1)),
                 float(rng.uniform(0, .2)))))
        # Frozen before final model evaluation. A separate generator preserves
        # all earlier random cases when this boundary suite is extended.
        edge_rng = np.random.default_rng(seed + 1009 + role)
        for index in range(24):
            signal = float(edge_rng.uniform(-.98, .98))
            points.append(FieldProbe(
                f"r{role}/diagonal/{index}", "exact_zero_innovation", role,
                (signal, signal, float(edge_rng.uniform(0, 1)),
                 float(edge_rng.uniform(0, 1)))))
        offsets = (-1e-8, 1e-8, -1e-5, 1e-5, -.002, .002)
        for index in range(24):
            signal = float(edge_rng.uniform(-.95, .95))
            target = signal + offsets[index % len(offsets)]
            points.append(FieldProbe(
                f"r{role}/near_diagonal/{index}", "near_zero_innovation", role,
                (signal, target, float(edge_rng.uniform(0, 1)),
                 float(edge_rng.uniform(0, 1)))))
        # This is the typed-input budget boundary, not an HCSN first-passage
        # event. The physical state/contact semantics are evaluated separately.
        tiny_budgets = [0.0, float(np.nextafter(0.0, 1.0))]
        tiny_budgets.extend(map(float, np.geomspace(1e-14, .1, 16)))
        for index, budget in enumerate(tiny_budgets):
            points.append(FieldProbe(
                f"r{role}/low_budget/{index}", "near_zero_budget", role,
                (float(edge_rng.uniform(-1, 1)), float(edge_rng.uniform(-1, 1)),
                 float(edge_rng.uniform(0, 1)), budget)))
    return tuple(points)


def trajectory_probes(*, seed: int = DEFAULT_SEED + 1,
                      length: int = 48, repeats: int = 2
                      ) -> tuple[TrajectoryProbe, ...]:
    """Generate unseen histories including coupled multi-stage disturbances."""
    if length < 12 or repeats < 1:
        raise ValueError("length >= 12 and repeats >= 1 required")
    rng = np.random.default_rng(seed)
    result = []
    for role in ROLES:
        for repeat in range(repeats):
            base = rng.uniform(DOMAIN_LOWER, DOMAIN_UPPER, size=(length, 4))
            t = np.arange(length, dtype=np.float64)
            phase = rng.uniform(0.0, 2 * math.pi)
            frequency = rng.uniform(.08, .21)
            smooth = base.copy()
            smooth[:, 0] = .93 * np.sin(phase + frequency * t)
            smooth[:, 1] = .87 * np.cos(phase + frequency * t * .71)
            smooth[:, 2] = .5 + .4 * np.sin(phase + frequency * t * .23)
            smooth[:, 3] = .5 + .45 * np.cos(phase + frequency * t * .41)
            reversal = base.copy()
            split = length // 3
            strength = rng.uniform(.55, .98)
            reversal[:split, :2] = (strength, -strength)
            reversal[split:2 * split, :2] = (-strength, strength)
            reversal[2 * split:, 0] = rng.uniform(-.2, .2)
            reversal[2 * split:, 1] = rng.uniform(-.2, .2)
            budget = base.copy()
            budget[:, :2] = (.91, -.89)
            budget[:split, 2:] = (.1, .95)
            budget[split:2 * split, 2:] = (.95, .01)
            budget[2 * split:, 2:] = (.2, .85)
            contradiction = base.copy()
            contradiction[:, 0] = np.where(np.arange(length) % 2, .99, -.99)
            contradiction[:, 1] = -contradiction[:, 0]
            contradiction[:, 2] = .99
            contradiction[:, 3] = np.where(np.arange(length) % 3, .15, .9)
            for family, data in (("smooth_multiscale", smooth),
                                 ("signal_goal_reversal", reversal),
                                 ("budget_starvation_recovery", budget),
                                 ("rapid_contradictory_evidence", contradiction)):
                result.append(TrajectoryProbe(
                    f"r{role}/{family}/{repeat}", family, role,
                    tuple(tuple(map(float, row)) for row in data)))
    return tuple(result)


def _summary(values: Sequence[float]) -> dict[str, Any]:
    numbers = np.asarray(values, dtype=np.float64)
    if not len(numbers):
        return dict(count=0, mean=None, p95=None, maximum=None)
    return dict(count=int(len(numbers)), mean=float(np.mean(numbers)),
                p95=float(np.quantile(numbers, .95)), maximum=float(np.max(numbers)))


def _field_value(function, role, coordinate):
    value = np.asarray(function(role, coordinate.copy()), dtype=np.float64)
    if value.shape != (CHANNEL_COUNT,) or not np.all(np.isfinite(value)):
        raise ValueError("field must return 14 finite channels")
    return value


def evaluate_fields(candidate: FieldFunction, reference: FieldFunction, *,
                    probes: Sequence[FieldProbe] | None = None,
                    absolute_tolerance: float = .002,
                    relative_tolerance: float = .002) -> dict[str, Any]:
    """Measure interpolation against an analytic implementation, without fitting.

    Fix tolerances before evaluation. The reference must not invoke the compiler
    or read its coefficient table. Timing is informational, not a pass gate.
    """
    probes = field_probes() if probes is None else tuple(probes)
    if (not probes or not math.isfinite(absolute_tolerance)
            or not math.isfinite(relative_tolerance)
            or min(absolute_tolerance, relative_tolerance) < 0):
        raise ValueError("nonempty probes and finite nonnegative tolerances required")
    errors, failures = [], []
    per_channel = [[] for _ in range(CHANNEL_COUNT)]
    by_family = {}
    passed = 0
    reference_seconds = candidate_seconds = 0.0
    for case in probes:
        family = by_family.setdefault(case.family, dict(total=0, passed=0, errors=[]))
        family["total"] += 1
        coordinate = np.asarray(case.coordinates, dtype=np.float64)
        try:
            started = time.perf_counter()
            expected = _field_value(reference, case.role, coordinate)
            reference_seconds += time.perf_counter() - started
            started = time.perf_counter()
            actual = _field_value(candidate, case.role, coordinate)
            candidate_seconds += time.perf_counter() - started
            delta = np.abs(actual - expected)
            maximum = float(np.max(delta))
            errors.append(maximum)
            family["errors"].append(maximum)
            for channel in range(CHANNEL_COUNT):
                per_channel[channel].append(float(delta[channel]))
            okay = bool(np.all(delta <= absolute_tolerance
                               + relative_tolerance * np.abs(expected)))
            if okay:
                passed += 1
                family["passed"] += 1
            elif len(failures) < 20:
                failures.append(dict(identifier=case.identifier, kind="field_error",
                                     maximum_error=maximum,
                                     worst_channel=FIELD_CHANNELS[int(np.argmax(delta))]))
        except Exception as error:
            if len(failures) < 20:
                failures.append(dict(identifier=case.identifier,
                                     kind=type(error).__name__, message=str(error)))
    for family in by_family.values():
        family["absolute_error"] = _summary(family.pop("errors"))
    return dict(
        scope="typed_parameter_field_approximation_on_unseen_coordinates",
        semantic_generalization_measured=False,
        total=len(probes), passed=passed, all_passed=passed == len(probes),
        absolute_tolerance=absolute_tolerance, relative_tolerance=relative_tolerance,
        absolute_error=_summary(errors),
        channel_absolute_errors={name: _summary(values)
                                 for name, values in zip(FIELD_CHANNELS, per_channel)},
        families=by_family, first_failures=failures, input_sha256=_case_hash(probes),
        reference_seconds=reference_seconds, candidate_seconds=candidate_seconds,
        timing_note="small CPU call wall time, not GPU or throughput benchmark")


def _state_vector(value):
    if isinstance(value, Mapping):
        if all(key in value for key in ("x", "v", "b")):
            value = [value["x"], value["v"], value["b"]]
        else:
            raise ValueError("state mapping requires x/v/b")
    elif all(hasattr(value, key) for key in ("x", "v", "b")):
        value = [value.x, value.v, value.b]
    array = np.asarray(value, dtype=np.float64)
    if array.shape != (3,) or not np.all(np.isfinite(array)):
        raise ValueError("state must contain three finite coordinates")
    return array


def _step_observation(value):
    if not isinstance(value, Mapping):
        if hasattr(value, "to_dict"):
            value = value.to_dict()
        else:
            raise TypeError("step must return mapping or to_dict() object")
    state = _state_vector(value["state"])
    observation = [value[name] for name in ("margin", "risk", "call")]
    if "outputs" in value:
        outputs = np.asarray(value["outputs"], dtype=np.float64)
        if outputs.shape != (CHANNEL_COUNT,):
            raise ValueError("optional outputs must be a 14-vector")
        observation.extend(outputs.tolist())
    observation = np.asarray(observation, dtype=np.float64)
    if not np.all(np.isfinite(observation)):
        raise ValueError("step outputs must be finite")
    if abs(observation[0] - (state[0] - state[2])) > 2e-9 * (1 + abs(state[0]) + abs(state[2])):
        raise ValueError("margin must equal x minus boundary")
    if np.any(observation[1:3] < -2e-9) or np.any(observation[1:3] > 1 + 2e-9):
        raise ValueError("normalized Call/Risk must lie in [0,1]")
    return state, observation


def evaluate_trajectories(candidate_step: StepFunction, reference_step: StepFunction, *,
                          probes: Sequence[TrajectoryProbe] | None = None,
                          absolute_tolerance: float = .01,
                          relative_tolerance: float = .005,
                          initial_state_factory: Callable[[int], Any] | None = None
                          ) -> dict[str, Any]:
    """Compare histories propagated through each model's own returned states."""
    probes = trajectory_probes() if probes is None else tuple(probes)
    if (not probes or not math.isfinite(absolute_tolerance)
            or not math.isfinite(relative_tolerance)
            or min(absolute_tolerance, relative_tolerance) < 0):
        raise ValueError("nonempty probes and finite nonnegative tolerances required")
    state_errors, output_errors, failures = [], [], []
    by_family = {}
    passed = observed_steps = 0
    max_observed_state = 0.0
    started = time.perf_counter()
    for case in probes:
        family = by_family.setdefault(case.family, dict(total=0, passed=0))
        family["total"] += 1
        actual_state = None if initial_state_factory is None else initial_state_factory(case.role)
        expected_state = None if initial_state_factory is None else initial_state_factory(case.role)
        case_okay = True
        for index, coordinates in enumerate(case.coordinates):
            coordinate = np.asarray(coordinates, dtype=np.float64)
            try:
                expected = reference_step(case.role, coordinate.copy(), expected_state)
                actual = candidate_step(case.role, coordinate.copy(), actual_state)
                expected_vector, expected_observation = _step_observation(expected)
                actual_vector, actual_observation = _step_observation(actual)
                if actual_observation.shape != expected_observation.shape:
                    raise ValueError("candidate/reference output schemas differ")
                ds = np.abs(actual_vector - expected_vector)
                do = np.abs(actual_observation - expected_observation)
                state_errors.append(float(np.max(ds)))
                output_errors.append(float(np.max(do)))
                observed_steps += 1
                max_observed_state = max(max_observed_state, float(np.max(np.abs(actual_vector))))
                if not (np.all(ds <= absolute_tolerance + relative_tolerance * np.abs(expected_vector))
                        and np.all(do <= absolute_tolerance + relative_tolerance * np.abs(expected_observation))):
                    case_okay = False
                    if len(failures) < 20:
                        failures.append(dict(identifier=case.identifier, step=index,
                                             kind="trajectory_error",
                                             state_error=float(np.max(ds)),
                                             output_error=float(np.max(do))))
                expected_state = expected["state"] if isinstance(expected, Mapping) else expected.state
                actual_state = actual["state"] if isinstance(actual, Mapping) else actual.state
            except Exception as error:
                case_okay = False
                if len(failures) < 20:
                    failures.append(dict(identifier=case.identifier, step=index,
                                         kind=type(error).__name__, message=str(error)))
                break
        if case_okay:
            passed += 1
            family["passed"] += 1
    return dict(
        scope="composed_typed_state_trajectories_on_unseen_inputs",
        semantic_generalization_measured=False,
        total_trajectories=len(probes), passed_trajectories=passed,
        all_passed=passed == len(probes), observed_steps=observed_steps,
        scheduled_steps=sum(len(case.coordinates) for case in probes),
        maximum_observed_absolute_state=max_observed_state,
        stability_note="finite tested trajectories; no global stability conclusion",
        absolute_tolerance=absolute_tolerance, relative_tolerance=relative_tolerance,
        state_absolute_error=_summary(state_errors), output_absolute_error=_summary(output_errors),
        families=by_family, first_failures=failures, input_sha256=_case_hash(probes),
        seconds=time.perf_counter() - started)


def evaluate_invalid_field_inputs(candidate: FieldFunction) -> dict[str, Any]:
    """Require rejection of coordinates outside the declared typed domain."""
    cases = [
        ("nan", 0, np.array([np.nan, 0, .5, .5])),
        ("positive_infinity", 0, np.array([0, np.inf, .5, .5])),
        ("negative_infinity", 0, np.array([0, 0, -np.inf, .5])),
        ("short_shape", 0, np.array([0, 0, .5])),
        ("long_shape", 0, np.array([0, 0, .5, .5, 0])),
        ("matrix_shape", 0, np.zeros((1, 4))),
        ("negative_role", -1, np.array([0, 0, .5, .5])),
        ("out_of_range_role", 7, np.array([0, 0, .5, .5])),
    ]
    for index in range(4):
        for direction in (-1, 1):
            coordinate = np.array([0., 0., .5, .5])
            coordinate[index] = (DOMAIN_LOWER[index] - .001 if direction < 0
                                 else DOMAIN_UPPER[index] + .001)
            cases.append((f"outside_domain_{index}_{direction}", 0, coordinate))
    rejected, failures = [], []
    for name, role, coordinate in cases:
        try:
            candidate(role, coordinate.copy())
        except (ValueError, TypeError, ArithmeticError, IndexError):
            rejected.append(name)
        except Exception as error:
            failures.append(dict(case=name, reason="unexpected_exception",
                                 exception=type(error).__name__, message=str(error)))
        else:
            failures.append(dict(case=name, reason="accepted_invalid_input"))
    return dict(total=len(cases), rejected=len(rejected),
                all_passed=len(rejected) == len(cases), failures=failures,
                contract="invalid typed inputs rejected, not silently clamped")
