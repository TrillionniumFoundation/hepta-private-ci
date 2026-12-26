"""Independent parent-map and checkpoint comparisons for fixed fixtures."""

import json

import numpy as np

from .qualification_common import PROTOCOL, fixture
from .state import StreamModel, StreamProfile, begin, checkpoint, digest, make_state, restore
from .transition import advance
from aggregate_renewal.forward import AggregateProfile, evaluate


def run(record):
    for case in PROTOCOL["cases"]:
        model, b = fixture(case)
        p, n = model.profile, case["steps"]
        source = begin(model, b[0])
        whole = advance(model, source, b[1:], record=True)
        parent_profile = AggregateProfile(np.arange(n + 1) * p.dt, p.refractory,
                                          p.nodes, p.cutoff, p.mass_tolerance)
        old = evaluate(parent_profile, b, model.initial_margin, model.reset_margin,
                       model.drift, model.sigma)
        error = {"intensity": float(np.max(abs(whole.intensity - old.intensity[1:]))),
                 "density": float(np.max(abs(whole.tape.density - old.density))),
                 "count": abs(whole.state.count - old.mean_count)}
        record("parent_" + case["name"], {"passed": max(error.values()) <= PROTOCOL["forward_absolute_tolerance"],
               "errors": error, "boundary": b, "parent_J": old.intensity,
               "stream_J": whole.intensity, "parent_density": old.density,
               "stream_density": whole.tape.density, "count": whole.state.count,
               "state_array_bytes": whole.state.state_array_bytes,
               "expected_state_array_bytes": 8 * (p.nodes + p.quadrature.delay_steps + 1)})
        d = p.quadrature.delay_steps
        cuts = sorted({x for x in (0, d, d + 1, d + 2, n // 2, n) if 0 <= x <= n})
        for cut in cuts:
            prefix = advance(model, source, b[1:cut + 1]) if cut else None
            saved = prefix.state if prefix else source
            payload = checkpoint(model, saved)
            recovered = restore(model, payload)
            exact = (np.array_equal(saved.density, recovered.density)
                     and np.array_equal(saved.queue, recovered.queue)
                     and saved.boundary == recovered.boundary and saved.count == recovered.count
                     and saved.step == recovered.step)
            suffix = advance(model, recovered, b[cut + 1:]) if cut < n else None
            final = suffix.state if suffix else recovered
            joined = np.concatenate((prefix.intensity if prefix else [], suffix.intensity if suffix else []))
            errors = {"J": float(np.max(abs(joined - whole.intensity))),
                      "density": float(np.max(abs(final.density - whole.state.density))),
                      "queue": float(np.max(abs(final.queue - whole.state.queue))),
                      "count": abs(final.count - whole.state.count)}
            record(f"checkpoint_{case['name']}_{cut}", {
                "passed": exact and max(errors.values()) <= PROTOCOL["forward_absolute_tolerance"],
                "roundtrip_bitwise": exact, "errors": errors,
                "checkpoint": json.loads(payload), "checkpoint_utf8_bytes": len(payload.encode()),
                "joined_J": joined, "final_count": final.count})

    model, b = fixture(PROTOCOL["cases"][1])
    cut = model.profile.quadrature.delay_steps + 1
    good = advance(model, begin(model, b[0]), b[1:cut + 1]).state
    erased = make_state(model, good.step, good.boundary, good.density, np.zeros_like(good.queue), good.count)
    good_end = advance(model, good, b[cut + 1:])
    bad_end = advance(model, erased, b[cut + 1:])
    difference = abs(good_end.state.count - bad_end.state.count)
    record("erased_queue_control", {"passed": difference > PROTOCOL["negative_control_minimum_difference"],
           "good_count": good_end.state.count, "bad_count": bad_end.state.count, "difference": difference})

    payload = checkpoint(model, good)
    corrupt = json.loads(payload)
    corrupt["body"]["state"]["density"][0] += 1e-6
    zero = begin(model, b[0])
    wrong_padding = json.loads(checkpoint(model, zero))
    wrong_padding["body"]["state"]["queue"][0] = 1.0
    wrong_padding["sha256"] = digest(wrong_padding["body"])
    checks = {
        "corrupt_content": lambda: restore(model, json.dumps(corrupt)),
        "wrong_model": lambda: restore(StreamModel(model.profile, model.initial_margin,
            model.reset_margin, model.drift, model.sigma + .01), payload),
        "fixed_padding": lambda: restore(model, json.dumps(wrong_padding)),
        "duplicate_field": lambda: restore(model, payload[:-1] + ',"sha256":"duplicate"}'),
        "empty_chunk": lambda: advance(model, good, []),
        "fractional_delay": lambda: StreamProfile(.125, .123),
        "cold_density": lambda: make_state(model, 0, b[0], np.ones(model.profile.nodes), zero.queue, 0),
        "nonfinite_boundary": lambda: advance(model, good, [float("nan")]),
        "unrecorded_tape": lambda: __import__("streaming_renewal.adjoint", fromlist=["vjp"]).vjp(None),
    }
    for name, call in checks.items():
        try:
            call()
            data = {"passed": False, "error": None}
        except (ValueError, TypeError, MemoryError) as error:
            data = {"passed": True, "error_type": type(error).__name__, "message": str(error)}
        record("reject_" + name, data)
