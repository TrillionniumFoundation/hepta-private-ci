"""Independent numerical qualification and continuous-ramp trajectory study."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

from mpmath import iv
import numpy as np
import scipy
from scipy.integrate import solve_ivp
from scipy.linalg import expm

from .flow import enclose, generator, plan, propagate


def two_state_interval(schedule, prior, enclosed):
    """Independent exact two-state law, with an 80-digit interval evaluation."""
    iv.dps = 80

    def number(q):
        return iv.mpf(q.numerator)/iv.mpf(q.denominator)

    q = [[(a+b)/2 for a, b in zip(ar, br)]
         for ar, br in zip(schedule.left, schedule.right)]
    a, b = number(q[0][1]), number(q[1][0])
    total = a+b
    if total == 0:
        values = [iv.mpf(float(p)) for p in prior]
    else:
        equilibrium = [b/total, a/total]
        decay = iv.exp(-total*number(schedule.duration))
        values = [e+(iv.mpf(float(p))-e)*decay for e, p in zip(equilibrium, prior)]
    return all(number(lo).b <= value.a and value.b <= number(hi).a
               for lo, value, hi in zip(enclosed["exact_lower"], values, enclosed["exact_upper"]))


def reference(left, right, prior, duration):
    a, b = (np.array(generator(q), dtype=float) for q in (left, right))
    result = solve_ivp(lambda t, p: p @ (a+(b-a)*(t/duration)),
                       (0., duration), prior, method="DOP853", rtol=2e-13, atol=2e-15)
    if not result.success:
        raise ArithmeticError(result.message)
    return result.y[:, -1]


def random_rates(rng, size):
    q = rng.integers(0, 33, (size, size))/16
    q *= rng.random((size, size)) < .4
    np.fill_diagonal(q, 0)
    for i in range(size):
        q[i, (i+1) % size] += .25
    return q


def cell_rates(up, down, recovery, cells=8):
    """Single-content specialization of the reviewed R12 rate layout."""
    q = np.zeros((cells+2, cells+2))
    for i in range(cells):
        if i+1 < cells:
            q[i, i+1] = up
        q[i, i-1 if i else cells] = down
    q[cells, cells+1] = recovery
    q[cells+1, 2] = recovery
    return q


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    start = time.perf_counter()
    source = Path(__file__).parent
    protocol = json.loads((source/"PROTOCOL.json").read_text())
    rng = np.random.default_rng(protocol["qualification"]["seed"])
    checks, failures, cases, intervals = 0, [], [], []

    def check(name, condition, detail=None):
        nonlocal checks
        checks += 1
        if not condition:
            failures.append({"name": name, "detail": detail})

    for size in protocol["qualification"]["dimensions"]:
        left, right = random_rates(rng, size), random_rates(rng, size)
        prior = np.bincount(rng.integers(size, size=16), minlength=size)/16
        for duration in protocol["qualification"]["durations"]:
            truth = reference(left, right, prior, duration)
            for steps in protocol["qualification"]["fixed_steps"]:
                schedule = plan(left, right, duration, 1e-3, fixed_steps=steps)
                actual = propagate(schedule, prior)
                error = float(np.linalg.norm(actual-truth, 1))
                check("time_bound", error <= float(schedule.bound)+2e-10, error)
                check("probability", actual.min() > -2e-13 and abs(actual.sum()-1) < 2e-11)
                cases.append({"dimension": size, "duration": duration,
                              "steps": steps, "l1_error": error, **schedule.summary()})
            if size in protocol["qualification"]["enclosure_dimensions"]:
                schedule = plan(left, right, duration, .002)
                enclosed = enclose(schedule, prior)
                oracle = "independent_DOP853"
                if schedule.commutator_norm == 0 and size == 2:
                    oracle = "independent_exact_two_state_iv80"
                    check("reference_in_enclosure", two_state_interval(schedule, prior, enclosed))
                else:
                    check("reference_in_enclosure", all(a <= x <= b for a, x, b in
                          zip(enclosed["lower"], truth, enclosed["upper"])))
                check("frozen_tolerance", schedule.bound <= schedule.tolerance)
                intervals.append({"dimension": size, "duration": duration,
                                  "reference": truth.tolist(), "enclosure_oracle": oracle,
                                  **schedule.summary(),
                                  **{k: v for k, v in enclosed.items() if not k.startswith("exact_")}})

    q = np.array([[0., 2.], [1., 0.]])
    commuting = plan(q, 3*q, .75, 1e-14)
    expected = np.array([1., 0.]) @ expm(np.array(generator(2*q), float)*.75)
    check("commuting_exact", commuting.steps == 1 and commuting.bound == 0
          and np.max(abs(propagate(commuting, [1., 0.])-expected)) < 1e-14)
    commuting_box = enclose(commuting, [1., 0.])
    check("commuting_directed_enclosure",
          two_state_interval(commuting, [1., 0.], commuting_box))
    bad_calls = [lambda: plan([[0., -1.], [1., 0.]], q, 1., .1),
                 lambda: plan([[-.1, 2.], [1., -1.]], q, 1., .1),
                 lambda: plan(q, q, 0., .1),
                 lambda: plan(q, q, 1., True),
                 lambda: enclose(commuting, [.4, .4]),
                 lambda: plan(q, [[0., .25], [4., 0.]], 2., 1e-10, max_steps=1)]
    for index, call in enumerate(bad_calls):
        try:
            call()
            check("invalid_"+str(index), False)
        except ValueError:
            check("invalid_"+str(index), True)

    trajectories = []
    for case in range(protocol["dynamic_validation"]["trajectories"]):
        regime = case % 3
        accurate = np.zeros(10)
        accurate[2] = 1
        coarse, fine = accurate.copy(), accurate.copy()
        total_bound, planning, execution, coarse_time = 0., 0., 0., 0.
        subdivisions, schedule_rows = 0, []
        for segment in range(protocol["dynamic_validation"]["intervals_per_trajectory"]):
            values = rng.integers(1, 33, 6)/8
            left, right = cell_rates(*values[:3]), cell_rates(*values[3:])
            if regime == 2:
                left, right = right, left
                left *= 2
            duration = float(rng.choice([.125, .375, .75]))*(3 if regime == 1 else 1)
            accurate = reference(left, right, accurate, duration)
            clock = time.perf_counter()
            selected = plan(left, right, duration, .002)
            planning += time.perf_counter()-clock
            clock = time.perf_counter()
            fine = propagate(selected, fine)
            execution += time.perf_counter()-clock
            clock = time.perf_counter()
            coarse_q = (np.array(generator(left), float)+np.array(generator(right), float))/2
            coarse = coarse @ expm(duration*coarse_q)
            coarse_time += time.perf_counter()-clock
            total_bound += float(selected.bound)
            subdivisions += selected.steps
            schedule_rows.append({"left": values[:3].tolist(), "right": values[3:].tolist(),
                                  "duration": duration, "reversed_scaled": regime == 2,
                                  "steps": selected.steps})
        fine_error = float(np.linalg.norm(fine-accurate, 1))
        coarse_error = float(np.linalg.norm(coarse-accurate, 1))
        check("trajectory_bound", fine_error <= total_bound+5e-10, fine_error)
        check("trajectory_mass", abs(fine.sum()-1) < 1e-10 and fine.min() > -1e-13)
        trajectories.append({"case": case, "regime": regime, "schedule": schedule_rows,
            "subdivisions": subdivisions, "l1_error_adaptive": fine_error,
            "l1_error_coarse": coarse_error, "l1_bound": total_bound,
            "active_mass_reference": float(accurate[:8].sum()),
            "active_mass_error_adaptive": float(abs(fine[:8].sum()-accurate[:8].sum())),
            "planning_seconds": planning, "adaptive_propagation_seconds": execution,
            "coarse_propagation_seconds": coarse_time})
    result = {"schema": "hepta.hcsn.affine-time-flow.result.v1", "checks": checks,
        "failures": failures, "all_passed": not failures, "cases": cases,
        "directed_enclosures": intervals, "commuting_enclosure": {
            k: v for k, v in commuting_box.items() if not k.startswith("exact_")},
        "trajectories": trajectories, "elapsed_seconds": time.perf_counter()-start,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in (source/"flow.py", source/"qualify.py", source/"PROTOCOL.json")},
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "platform": platform.platform()},
        "scope": "numerical finite-model qualification; no learned architecture or foundation-model advantage"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"checks": checks, "failures": failures,
                      "elapsed_seconds": result["elapsed_seconds"]}, allow_nan=False))
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
