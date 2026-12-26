"""Frozen-reference parity and independent finite-difference qualification."""
import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np

import qvi_batch as q


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def teacher(path):
    raw = Path(path).read_bytes()
    if len(raw) != 1526 or raw[:8] != b"HCSNQ001":
        raise ValueError("invalid retained teacher model")
    return np.frombuffer(raw, dtype="<f8", count=166, offset=198).copy()


def golden_check(parameters, path):
    raw = Path(path).read_bytes()
    expected_sha = "b44422c16a1d9f237f54ed87b4de730c1f9e8c3eff9311303378954ead077a4b"
    if hashlib.sha256(raw).hexdigest() != expected_sha or raw[:8] != b"HCSNQT01":
        raise ValueError("retained golden identity mismatch")
    batch, length = struct.unpack_from(">II", raw, 8)
    if (batch, length) != (1, 128):
        raise ValueError("unexpected golden profile")
    data = np.frombuffer(raw, dtype="<f8", offset=16)
    inputs = data[:5*length].reshape(length, 1, 5)
    expected = data[5*length:5*length+448*length].reshape(length, 448)
    trace = q.rollout(parameters[:76], inputs, length)
    actual = []
    for s in trace.steps:
        actual.append(np.concatenate([s.state.boundary.ravel(), s.observations.ravel(), s.drive.ravel(),
                                     s.target.ravel(), s.velocity.ravel(), s.state.active.ravel(),
                                     s.state.age.ravel(), s.state.escape.ravel(), s.events.ravel()]))
    final = data[5*length+448*length:]
    features = trace.features(length)[0]
    logits = features @ parameters[76:156].reshape(8, 10) + parameters[156:166]
    totals = sum(s.events[0] for s in trace.steps)
    errors = [float(np.max(np.abs(np.asarray(actual)-expected))),
              float(np.max(np.abs(np.concatenate((features, logits, totals))-final)))]
    if max(errors) > 2e-11:
        raise AssertionError({"golden_errors": errors})
    return {"steps": length, "trace_scalars": int(expected.size), "output_scalars": len(final),
            "maximum_trace_error": errors[0], "maximum_output_error": errors[1],
            "source_sha256": expected_sha}


def derivative_checks(parameters):
    rng = np.random.default_rng(202612253)
    p = parameters[:76].copy()
    inputs = rng.normal(0, .4, (2, 5))
    adapter = rng.normal(0, .12, (8, 6))
    length = 64
    trace = q.rollout(p, inputs, length, adapter=adapter)
    by_depth = {d: rng.normal(size=(2, 8)) for d in (0, 8, 32, 64)}
    terminal = q.State(*(rng.normal(size=a.shape) for a in trace.state(length).arrays()))
    boundary_bar = q.feature_cotangents(trace, by_depth)
    dp, dx, ds = q.pullback(trace, boundary_bar, terminal)
    dp0, dx0, da = q.initial_pullback(p, inputs, adapter, trace.initial, ds)
    derivatives = {"body": dp+dp0, "input": dx.sum(0)+dx0, "adapter": da}

    def objective(pp, xx, aa, state=None):
        run = q.rollout(pp, xx, length, adapter=aa, state=state)
        result = sum(np.sum(run.features(d)*bar) for d, bar in by_depth.items())
        result += sum(np.sum(a*b) for a, b in zip(run.state(length).arrays(), terminal.arrays()))
        return float(result)

    comparisons = []
    for name, values in (("body", p), ("input", inputs), ("adapter", adapter)):
        for j in range(values.size):
            direction = np.zeros_like(values)
            direction.flat[j] = 1
            expected = float(derivatives[name].flat[j])
            for h in (2e-5, 1e-5):
                plus, minus = [p, inputs, adapter], [p, inputs, adapter]
                index = ("body", "input", "adapter").index(name)
                plus[index], minus[index] = values+h*direction, values-h*direction
                observed = (objective(*plus)-objective(*minus))/(2*h)
                scaled = abs(expected-observed)/(1+abs(expected)+abs(observed))
                comparisons.append({"group": name, "coordinate": j, "h": h,
                                    "analytic": expected, "central": observed, "scaled_error": scaled})
    # A legal strictly positive law admits zero-sum directions in all mass bins.
    law = rng.dirichlet(np.ones(49), size=(2, 8))
    state = q.State(trace.initial.boundary.copy(), law[:, :, :40].copy(),
                    law[:, :, 40:48].copy(), law[:, :, 48].copy())
    run = q.rollout(p, inputs, length, state=state)
    _, _, initial_bar = q.pullback(run, q.feature_cotangents(run, by_depth), terminal)
    for j in range(8):
        mass_direction = rng.normal(size=law.shape)
        mass_direction -= np.sum(law*mass_direction, axis=2, keepdims=True)
        mass_direction *= law
        direction = q.State(rng.normal(0, .05, size=(2, 8)), mass_direction[:, :, :40],
                            mass_direction[:, :, 40:48], mass_direction[:, :, 48])
        expected = sum(np.sum(a*b) for a, b in zip(direction.arrays(), initial_bar.arrays()))
        for h in (2e-5, 1e-5):
            plus = q.State(*(a+h*b for a, b in zip(state.arrays(), direction.arrays())))
            minus = q.State(*(a-h*b for a, b in zip(state.arrays(), direction.arrays())))
            observed = (objective(p, inputs, None, plus)-objective(p, inputs, None, minus))/(2*h)
            scaled = abs(expected-observed)/(1+abs(expected)+abs(observed))
            comparisons.append({"group": "full_initial_law", "coordinate": j, "h": h,
                                "analytic": float(expected), "central": observed, "scaled_error": scaled})
    maximum = max(c["scaled_error"] for c in comparisons)
    if maximum > 2e-6:
        raise AssertionError({"gradient_error": maximum})
    baseline = q.initial_state(p, inputs)
    zero_adapter = q.initial_state(p, inputs, np.zeros((8, 6)))
    if any(not np.array_equal(a, b) for a, b in zip(baseline.arrays(), zero_adapter.arrays())):
        raise AssertionError("zero adapter changed initial state")
    mass = [s.state.validate() for s in trace.steps]
    return {"comparisons": comparisons, "count": len(comparisons), "maximum_scaled_error": maximum,
            "maximum_mass_error": max(mass), "zero_adapter_exact_identity": True,
            "expected_events": float(sum(s.events.sum() for s in trace.steps)),
            "released_initial_age_covered": True}


def saturation_check():
    """Ideal analytic derivative evaluated in F64, not an IEEE FD theorem."""
    rows = []
    with localcontext() as context:
        context.prec = 350
        for value in (-700., -80., -40., -1., 0., 1., 40., 80., 700.):
            e = (-abs(Decimal(value))).exp()
            expected = float(e/(1+e)**2)
            actual = float(q.sigmoid_derivative(value))
            relative = abs(actual-expected)/expected
            if relative > 5e-15:
                raise AssertionError({"saturated_value": value, "relative_error": relative})
            rows.append({"raw": value, "analytic_f64": actual,
                         "decimal350_reference_f64": expected, "relative_error": relative})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    start = time.perf_counter()
    parameters = teacher(args.fixtures / "teacher.hcsnq")
    result = {"profile": "full-law-qvi-batch-qualification-v2",
              "source_sha256": {p.name: digest(p) for p in (Path(q.__file__), Path(__file__))},
              "golden": golden_check(parameters, args.fixtures / "zero128.golden"),
              "adjoint": derivative_checks(parameters), "saturation": saturation_check()}
    result["wall_seconds"] = time.perf_counter()-start
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"profile": result["profile"], "golden": result["golden"],
                      "adjoint_comparisons": result["adjoint"]["count"],
                      "maximum_scaled_error": result["adjoint"]["maximum_scaled_error"],
                      "wall_seconds": result["wall_seconds"]}, allow_nan=False))


if __name__ == "__main__":
    main()
