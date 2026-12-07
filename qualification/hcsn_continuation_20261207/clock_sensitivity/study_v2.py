"""Independent source-frozen study after the retained v1 development failures."""
from functools import lru_cache
import io
import json
import time
import unittest

import numpy as np

from study_profiles import (ARMS, CONFIRMATION_POPS, DIRECTIONAL, HERE, KEYS, PRIOR,
    RIDGES, ROOT, SEEDS, TRAIN_POP, VALIDATION_POP, encode as old_encode,
    extended_model, one_thread, protocol_value as old_protocol_value, sha, write)
from native_clock import NativeLegacy, kernel
from positive_half_euler import native_forward
from probe_mesh import promoted_model

PROFILES = ("legacy32", "legacy64", "legacy64_x2", "legacy_native_x2", "half_euler_native")
PRIMARY, STRONG_CONTROL = "half_euler_native", "legacy_native_x2"


@lru_cache(maxsize=1)
def validate_backend():
    started, stream = time.perf_counter(), io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ["test_native_clock", "test_positive_taylor", "test_paired_rates"])
    result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    if not result.wasSuccessful():
        raise ArithmeticError("backend validation failed: " + stream.getvalue())
    return {"tests_run": result.testsRun, "test_output": stream.getvalue(),
            "seconds_including_build": time.perf_counter()-started,
            "build": kernel().receipt}


def encode(profile, arm, dt, params, x, tables, manifest):
    if profile in ("legacy32", "legacy64", "legacy64_x2"):
        return old_encode(profile, arm, dt, params, x, tables, manifest)
    if profile not in (PRIMARY, STRONG_CONTROL):
        raise ValueError("undeclared v2 profile")
    started = time.perf_counter()
    factor = 2 if profile == STRONG_CONTROL else 1
    model = (NativeLegacy(extended_model(arm, dt/2, tables, manifest))
             if factor == 2 else promoted_model(arm, dt, tables, manifest))
    typed = {k: v.astype(float) for k, v in params.items()}
    signal = np.repeat(x.astype(float), factor, axis=1)
    setup = time.perf_counter()-started
    started = time.perf_counter()
    run = model.forward(typed, signal) if factor == 2 else native_forward(model, typed, signal)
    elapsed = time.perf_counter()-started
    return run["features"], {"profile": profile, "arm": arm, "nominal_dt": dt,
        "actual_dt": model.dt, "internal_steps": signal.shape[1], "state_scalars": model.state_size*8,
        "state_bytes_per_example": model.state_size*8*8, "feature_origin_dtype": str(run["features"].dtype),
        "encoder_seconds": elapsed, "setup_seconds": setup, "mass_error": run["mass_error"],
        "minimum_state": run["minimum_state"], "sparse_rhs_applications": run.get("explicit_rhs_applications", 0),
        "tridiagonal_solves": signal.shape[1] if factor == 2 and arm != "tanh" else 0,
        "tanh_state_proposals": (factor if factor == 2 else 2)*x.shape[1] if arm == "tanh" else 0,
        "positivity_admission": run.get("positivity_admission"),
        "native_source_sha256": kernel().receipt["source_sha256"]}


def protocol_value():
    value = old_protocol_value()
    paths = [HERE/p for p in ("study_v2.py", "train_v2.py", "evaluate_v2.py", "summarize_v2.py",
        "FRESH_V2.md", "native_clock.py", "clock_kernel.c", "positive_half_euler.py",
        "positive_taylor.py", "positive_paired.py", "cayley.py", "test_native_clock.py",
        "test_positive_taylor.py", "test_paired_rates.py", "HALF_EULER_DERIVATION.md", "NATIVE_KERNEL.md")]
    value["source_sha256"].update({str(p.relative_to(ROOT)): sha(p) for p in paths})
    value.update(version=2, profiles=PROFILES, primary=PRIMARY, strengthened_control=STRONG_CONTROL,
        parent_protocol_sha256=sha(HERE/"fresh_protocol/PROTOCOL.json"),
        development_exposure="train/validation populations and seed 860201 observed; confirmation populations unobserved",
        paired_cost_repeats=3, strengthened_cost_log_seed_interval_upper=1.,
        original_numeric_and_task_gates_preserved=True)
    return value


def check_protocol(path):
    expected = json.loads(path.read_text())
    if expected != json.loads(json.dumps(protocol_value())):
        raise ValueError("v2 source, frozen input or protocol changed")
    return expected
