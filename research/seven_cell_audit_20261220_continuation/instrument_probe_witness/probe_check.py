"""Check an already completed native call using independent physical arithmetic."""

from . import balanced_probe, fraction_check


def check(actual, source, workspace, instrument, cost):
    """The caller must invoke this only after the corresponding native return."""
    require = fraction_check.require
    before, after = actual["before"], actual["after"]
    guards = [
        [bytes([0x90 + i]).hex() * 16, bytes([0xD0 + i]).hex() * 16] for i in range(3)
    ]
    require(
        actual["status"] == 240
        and after["returned"] is True
        and after["abi_checks_passed"] is True
        and before["buffers_hex"]
        == [source.hex(), (b"\xa5" * 240).hex(), workspace.hex()]
        and after["buffers_hex"][0] == source.hex()
        and after["buffers_hex"][2] == workspace.hex()
        and before["guards_hex"] == after["guards_hex"] == guards,
        "actual candidate, unchanged inputs, and all six raw canaries",
    )
    rows, prior, visited = fraction_check.input_frame(source, b"\xa5" * 240, workspace)
    cost["oracle_input_validation_rows"] += visited
    require(rows is not None and len(rows) == 64 and prior == (64, 0), "fixed frame")
    values, solution = fraction_check.physical_moments(rows, cost)
    require(solution is not None, "nonzero instrument information")
    expected, coefficients = fraction_check.output_bytes(values, solution, len(rows))
    cost["candidate_solutions_encoded"] += 1
    closed_form, closed_coefficients = balanced_probe.expected_statistics(instrument)
    raw = bytes.fromhex(after["buffers_hex"][1])
    cost["compared_output_bytes"] += len(expected)
    checks = {
        "all_240_output_bytes": raw == expected,
        "eight_statistics_equal_closed_form": values == closed_form,
        "coefficients_equal_closed_form": coefficients == closed_coefficients,
        "exact_grid_without_clipping": solution == list(map(int, solution))
        and all(
            lower <= value <= upper
            for value, lower, upper in zip(
                solution, (64, -768), (512, 768), strict=True
            )
        ),
        "runtime_decoding_equal": actual["candidate"]
        == {
            "version": 1,
            "status": 1,
            "coefficients": coefficients,
            "count": 64,
            **{key: str(value) for key, value in values.items()},
        },
    }
    return {
        "label": instrument,
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "native_call": after["call"],
        "actual_output_hex": raw.hex(),
        "expected_output_hex": expected.hex(),
        "statistics": {key: str(value) for key, value in values.items()},
        "exact_unclipped_coefficients_q8": [
            [value.numerator, value.denominator] for value in solution
        ],
        "coefficients_q8": coefficients,
        "oracle_timing": "computed only after this actual native return",
    }
