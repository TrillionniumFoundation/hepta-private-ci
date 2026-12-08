"""Fixed numerical qualification of a small-hit log-complement extension."""

import hashlib
import json


SCHEMA = "hepta.log-complement-kernel-qualification.v1"
PARENT_SOURCE_SHA256 = (
    "584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145"
)
ORIGINAL_TRACE_SHA256 = (
    "a889000bfbb1088a014bb6ca258dc442a4e041e280e2f2874df3065cf50e67e4"
)
HIGH_PRECISION_REFERENCE_SHA256 = (
    "8e4f65fd31236508d4772d2e274e0e44dc4edf2fcb42eaecf1a16ca67bf3edb3"
)
PARAMETERS = ("x", "b", "mu", "sigma", "dt", "reset")
NUMERICAL_TOLERANCES = {
    "positive_probabilities_relative": 2e-10,
    "observed_log_mass_relative": 2e-10,
    "observed_log_mass_absolute": 0.0,
    "score_relative": 2e-9,
    "score_absolute": 0.0,
    "transport_relative": 2e-9,
    "transport_absolute": 0.0,
    "exact_zero_reference_requires_exact_zero": True,
    "voltage_relative": 2e-12,
    "voltage_absolute": 2e-12,
}


def identity(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def point(name, values, gaussian, uniform, *, group, expected_error=None):
    result = {
        "point_id": name,
        "group": group,
        "input_binary64_hex": dict(
            zip(PARAMETERS, (float(v).hex() for v in values), strict=True)
        ),
        "gaussian_binary64_hex": float(gaussian).hex(),
        "uniform_binary64_hex": float(uniform).hex(),
    }
    if expected_error is not None:
        result["expected_error"] = expected_error
    return result


def population(trace):
    captured = trace["at_exception"]
    noise = trace["caller_noise"]
    if len(captured["x"]["binary64_hex"]) != 32 or trace["call_index"] != 4:
        raise ValueError("Expected the exact 32-coordinate original failure trace")
    actual = [
        {
            "point_id": f"captured-{i:02d}",
            "group": "captured_actual_vector",
            "input_binary64_hex": {
                name: captured[name]["binary64_hex"][i] for name in PARAMETERS
            },
            "gaussian_binary64_hex": noise["gaussian"]["binary64_hex"][i],
            "uniform_binary64_hex": noise["uniform"]["binary64_hex"][i],
        }
        for i in range(32)
    ]
    ordinary_specs = (
        (1.0, 0.0, 1.0, 0.5),
        (0.1, 0.0, 0.5, 0.5),
        (1.0, 0.3, 0.6, 1.0),
        (1.0, -0.3, 0.6, 1.0),
        (0.5, 1.0, 1.0, 0.25),
        (0.5, -1.0, 1.0, 0.25),
        (0.03, 0.2, 0.8, 0.5),
        (2.0, 1.0, 1.0, 2.0),
    )
    # Frozen binary64 results of the declared y=b+s (hit) and y=b-s
    # (survivor) construction. Freeze the resulting innovations, rather than
    # recomputing libm-dependent sqrt/exp values on another cloud image.
    ordinary_noise = (
        ("0x1.3504f333f9de6p+1", "0x1.0000000000000p-1"),
        ("0x1.a827999fcef31p-2", "0x1.0f218de07d409p-1"),
        ("0x1.48686147fd8c3p+0", "0x1.0000000000000p-1"),
        ("-0x1.6f2f3d7004e7ap-1", "0x1.916687512d9e8p-1"),
        ("0x1.1555555555556p+1", "0x1.0000000000000p-1"),
        ("0x1.5555555555558p-3", "0x1.0921ee4abe81fp-1"),
        ("0x1.9555555555556p+1", "0x1.0000000000000p-1"),
        ("0x1.2aaaaaaaaaaabp+0", "0x1.0921ee4abe81fp-1"),
        ("0x1.8000000000000p+0", "0x1.0000000000000p-1"),
        ("-0x1.0000000000000p-1", "0x1.22a555477f03ap-1"),
        ("0x1.4000000000000p+1", "0x1.0000000000000p-1"),
        ("0x1.0000000000000p-1", "0x1.22a555477f03ap-1"),
        ("0x1.c0a4aae102257p-1", "0x1.0000000000000p-1"),
        ("-0x1.1fadaa8f7eed5p+0", "0x1.e63ccd70cc4dcp-1"),
        ("0x1.fffffffffffffp-1", "0x1.0000000000000p-1"),
        ("-0x1.0000000000000p+0", "0x1.0f218de07d409p-1"),
    )
    ordinary = []
    for index, (distance, drift, sigma, duration) in enumerate(ordinary_specs):
        values = (0.0, distance, drift, sigma, duration, -0.1)
        hit_noise, survive_noise = ordinary_noise[2 * index : 2 * index + 2]
        ordinary.append(
            point(
                f"ordinary-{index:02d}-hit",
                values,
                float.fromhex(hit_noise[0]),
                float.fromhex(hit_noise[1]),
                group="ordinary_byte_equivalence",
            )
        )
        # Set the survivor one scale below the boundary and strictly above its
        # bridge probability. These are fixed mathematical test innovations,
        # not random or selected observations from a scientific endpoint.
        ordinary.append(
            point(
                f"ordinary-{index:02d}-survive",
                values,
                float.fromhex(survive_noise[0]),
                float.fromhex(survive_noise[1]),
                group="ordinary_byte_equivalence",
            )
        )
    rare = []
    for distance in (10.0, 14.0, 22.0, 36.0):
        for drift in (-1.0, 0.0, 1.0):
            label = f"rare-a{int(distance)}-v{int(drift)}"
            values = (0.0, distance, drift, 1.0, 1.0, -0.1)
            rare.append(
                point(
                    label + "-hit",
                    values,
                    distance + 1.0 - drift,
                    0.5,
                    group="rare_complement",
                )
            )
            rare.append(
                point(label + "-survive", values, -0.75, 0.5, group="rare_complement")
            )
    domain_message = (
        "First-passage probabilities outside the declared log-complement domain"
    )
    input_message = "Strict x<b, sigma>0, dt>0 and U in [0,1) required"
    survivor_message = "Survivor outside the declared direct-CDF research domain"
    unsupported = [
        point(
            "reject-underflowed-F",
            (0, 50, 0, 1, 1, 0),
            0,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["FloatingPointError", domain_message],
        ),
        point(
            "reject-high-hit-saturation",
            (0, 1, 50, 1, 1, 0),
            0,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["FloatingPointError", domain_message],
        ),
        point(
            "reject-x-at-barrier",
            (1, 1, 0, 1, 1, 0),
            0,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["ValueError", input_message],
        ),
        point(
            "reject-zero-sigma",
            (0, 1, 0, 0, 1, 0),
            0,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["ValueError", input_message],
        ),
        point(
            "reject-zero-duration",
            (0, 1, 0, 1, 0, 0),
            0,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["ValueError", input_message],
        ),
        point(
            "reject-rare-near-barrier-helper",
            (0, 10, 0, 1, 1, 0),
            9.9999,
            0.9995,
            group="unsupported_expected_rejection",
            expected_error=[
                "ArithmeticError",
                "CDF saturated/cancelled: use a stable production-tail implementation",
            ],
        ),
        point(
            "reject-lower-survivor-tail",
            (0, 10, 0, 1, 1, 0),
            -50,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["FloatingPointError", survivor_message],
        ),
        point(
            "reject-upper-survivor-tail",
            (0, 10, 0, 1, 1, 0),
            8,
            0.5,
            group="unsupported_expected_rejection",
            expected_error=["FloatingPointError", survivor_message],
        ),
    ]
    return {
        "captured": actual,
        "ordinary": ordinary,
        "rare": rare,
        "unsupported": unsupported,
    }


def protocol(trace, reference_sha256):
    if reference_sha256 != HIGH_PRECISION_REFERENCE_SHA256:
        raise ValueError("The precomputed independent mathematical reference changed")
    cases = population(trace)
    return {
        "schema": SCHEMA + ".protocol",
        "parent_source_manifest_sha256": PARENT_SOURCE_SHA256,
        "original_exception_trace_sha256": ORIGINAL_TRACE_SHA256,
        "high_precision_reference_sha256": reference_sha256,
        "population_sha256": identity(cases),
        "population_counts": {key: len(rows) for key, rows in cases.items()},
        "actual_input_coordinates": 32,
        "kernel_forward_calls": 89,
        "kernel_call_count_definition": "sample_interval API attempts, including inputs rejected before the custom autograd forward",
        "new_kernel_forward_calls": 49,
        "old_kernel_forward_calls": 40,
        "successful_forward_returns": 57,
        "expected_rejections": 32,
        "autograd_calls": 114,
        "returned_gradient_tensor_arrays": 684,
        "neural_model_instantiations": 0,
        "optimizer_steps": 0,
        "random_draws": 0,
        "media_files": 0,
        "initial_weight_files": 0,
        "reference_decimal_precisions": [100, 200],
        "reference_scaled_agreement_required": "1e-75",
        "tolerances": NUMERICAL_TOLERANCES,
        "small_hit_domain": "Only 0<F<=2^-54 and rounded S==1 are added; all other original guards remain",
        "accepted_old_domain": "All 16 declared ordinary cases must have bitwise equal tensor outputs and both input-gradient arrays",
        "negative_controls": "All 24 old rare cases reject; all 8 specified unsupported new cases reject with exact declared exception type/message",
        "failure_policy": "All fixed cases attempted and retained; no subset qualification, no reseed or endpoint replacement",
        "bounds_scope": "High-precision numerical reference agreement, not a full-law or directed-rounding proof",
        "not_temporal_training_qualification": True,
        "not_natural_semantics_or_NDU_performance": True,
    }
