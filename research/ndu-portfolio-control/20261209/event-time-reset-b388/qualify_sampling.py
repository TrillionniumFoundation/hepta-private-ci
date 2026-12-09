"""Optional, fixed-seed sampling qualification for the event-time primitive.

Run separately from the deterministic check, preferably on the requested runtime.
These bounded-observable checks verify an implementation; the semigroup proof is
analytic and does not rely on passing a finite sample test.
"""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

from event_time_reset import ResetLaw


def qualify(sample_count):
    if sample_count < 1:
        raise ValueError("sample count must be positive")
    alpha = 1e-4
    comparisons = 24
    source = Path(__file__).parent / "event_time_reset.py"
    laws = [ResetLaw(.9946691033408503, 0., 1.219724278906761, .7115645187340334),
            ResetLaw(1., .1, 0., .7), ResetLaw(1., .1, -.5, .7)]
    seeds = np.random.SeedSequence(202612090627).spawn(6)
    observations = []
    started = time.perf_counter()
    for index, law in enumerate(laws):
        initial, duration = ((0., .5) if index == 0 else (-.2, .8))

        def payoff(v, count):
            return 1 / (2 + .2 * math.tanh(v) + .15 * (count > 0))

        target_tanh = math.fsum(law.integrate_count(initial, duration, n,
                                                  lambda v, k: math.tanh(v))[0]
                                for n in range(8))
        target_moment = math.fsum(law.integrate_count(initial, duration, n, payoff)[0]
                                  for n in range(8))
        tail = law.count_tail(initial, duration, 8)
        target = [law.count_tail(initial, duration, 1),
                  law.count_tail(initial, duration, 2), target_tanh, target_moment]
        widths = [1., 1., 2., 1/1.8 - 1/2.35]
        names = ["at_least_one_event", "at_least_two_events", "tanh_voltage", "reciprocal_terminal"]

        for phase in range(2):
            rng = np.random.default_rng(seeds[2 * index + phase])
            if phase == 0:
                voltage, count = law.sample(initial, duration, rng, sample_count)
            else:
                voltage, count = law.sample(initial, duration/2, rng, sample_count)
                # Each prefix has a different voltage. The public primitive is
                # scalar; use it without introducing a second sampler formula.
                for row in range(sample_count):
                    end, increment = law.sample(float(voltage[row]), duration/2, rng, 1)
                    voltage[row] = end[0]
                    count[row] += increment[0]
            means = [float(np.mean(count > 0)), float(np.mean(count > 1)),
                     float(np.mean(np.tanh(voltage))),
                     float(np.mean(1 / (2 + .2*np.tanh(voltage) + .15*(count > 0))))]
            for name, observed, expected, width in zip(names, means, target, widths):
                radius = width * math.sqrt(math.log(2 * comparisons / alpha) / (2 * sample_count))
                # The 1e-9 numerical allowance is larger than the predeclared
                # deterministic integration tolerance; tail is bounded analytically.
                radius += 1e-9 + tail/1.8
                passed = abs(observed - expected) <= radius
                observations.append({"case": index, "phase": "direct" if phase == 0 else "split",
                                     "observable": name, "mean": observed, "reference": expected,
                                     "simultaneous_radius": radius, "passed": passed})
                if not passed:
                    raise AssertionError(observations[-1])

    rng = np.random.default_rng(11)
    before = repr(rng.bit_generator.state)
    voltage, count = laws[0].sample(0., 0., rng, 17)
    if before != repr(rng.bit_generator.state) or not np.all(voltage == 0) or np.any(count):
        raise AssertionError("zero-duration state or RNG changed")
    return {"profile": "hepta.research.event-time-sampling-qualification.v1",
            "sample_count_per_phase": sample_count, "cases": 3, "comparison_count": comparisons,
            "seed": 202612090627, "alpha": alpha, "observations": observations,
            "zero_duration_state_and_rng_unchanged": True,
            "neural_calls": 0, "optimizer_updates": 0,
            "elapsed_seconds": time.perf_counter() - started,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "qualifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "interpretation": "Bounded iid-law checks with numerical allowance; not a full-network trial."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-count", type=int, default=32768)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.sample_count)
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"output": str(args.output), "passed": len(result["observations"]),
                      "elapsed_seconds": result["elapsed_seconds"]}))
