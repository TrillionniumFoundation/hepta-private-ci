"""Finite algebra and failure-boundary fixtures; never sample formal streams."""

import itertools
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

from . import correction, data, evaluate, reporting
from .native_bridge import fit_call, ordinary_model
from .study_io import bump, file_row, read, require, write


def statistics(rows, cost):
    denominator = nl = no = 0
    for row in rows:
        zx, zy = row["Z"]
        rx = zx - row["H"][0] - 16 * row["T"] * row["U"][0]
        ry = zy - row["H"][1] - 16 * row["T"] * row["U"][1]
        denominator += row["T"] ** 2 * (zx * zx + zy * zy)
        nl -= 65536 * row["T"] * (zx * rx + zy * ry)
        no += 65536 * row["T"] * (-zy * rx + zx * ry)
        bump(cost, "fixture_reference_OLS_rows")
    return {"D": str(denominator), "N_lambda": str(nl), "N_omega": str(no)}


def verify(root, protocol, cost, bootstrap):
    root, checks = Path(root), []
    prior = [64, 0]
    ratios = [(1, 2, 1), (-1, 2, 0), (3, 2, 2), (-3, 2, -1), (-5, 2, -2), (5, 2, 3)]
    for numerator, denominator, expected in ratios:
        require(
            correction.rounded_ratio(numerator, denominator) == expected,
            "negative and positive half-up",
        )
    bump(cost, "fixture_direct_ratio_calls", len(ratios))
    bounded = correction.grid([-100, 10000], 1, prior, cost)
    require(
        bounded["coefficients_q8"] == [64, 768]
        and bounded["clipped_coordinates"] == [True, True],
        "grid box",
    )
    checks.append("signed_half_ties_and_projection")

    clean = {"index": 0, "H": [20, 10], "Z": [16, 8], "T": 256, "U": [0, 0]}
    data.check_row(clean)
    expected = statistics([clean], cost)
    means = [Fraction(), Fraction(), Fraction()]
    for signs in itertools.product((-1, 1), repeat=4):
        observed = dict(
            clean,
            H=[x + 3 * s for x, s in zip(clean["H"], signs[:2], strict=True)],
            Z=[x + 3 * s for x, s in zip(clean["Z"], signs[2:], strict=True)],
        )
        raw = statistics([observed], cost)
        corrected = correction.corrected(raw, [observed], 3, prior, cost)
        terms = corrected["correction"]
        for index, key in enumerate(
            ("D_corrected", "N_lambda_corrected", "N_omega_corrected")
        ):
            means[index] += Fraction(int(terms[key]), 16)
    require(
        means == [Fraction(int(expected[key])) for key in ("D", "N_lambda", "N_omega")],
        "exact 16-sign expectation",
    )
    zero = correction.corrected(expected, [clean], 0, prior, cost)
    native_like = dict(expected, coefficients=zero["coefficients_q8"])
    require(
        ordinary_model(native_like, prior, cost)["coefficients_q8"]
        == zero["coefficients_q8"],
        "A=0 exact identity",
    )
    checks += ["exact_known_noise_moment_expectation", "zero_noise_identity"]

    tiny = dict(clean, T=1)
    result = correction.corrected(
        {"D": "1", "N_lambda": "0", "N_omega": "0"}, [tiny], 1, prior, cost
    )
    require(
        result["disposition"] == "HOLD" and result["correction"]["D_corrected"] == "-1",
        "Dcor<=0 HOLD",
    )
    require(
        correction.corrected(None, [tiny], 1, prior, cost)["disposition"] == "HOLD"
        and ordinary_model(None, prior, cost)["disposition"] == "HOLD",
        "native HOLD does not decode output",
    )
    checks += ["nonpositive_corrected_denominator", "native_hold_without_decode"]

    z, u, ticks, theta = [65536, 32768], [-128, 64], 256, [192, 128]
    jz = [-z[1], z[0]]
    h = []
    for index in range(2):
        numerator = ticks * (theta[0] * z[index] - theta[1] * jz[index])
        require(numerator % 65536 == 0, "exact fixture state")
        h.append(z[index] - 16 * ticks * u[index] + numerator // 65536)
    row = {"index": 0, "H": h, "Z": z, "T": ticks, "U": u}
    data.check_row(row)
    instrument = correction.instrument([row], prior, cost)
    require(
        instrument["coefficients_q8"] == theta
        and int(instrument["moments"]["A"]) < 0
        and int(instrument["moments"]["B"]) < 0,
        "signed IV inversion",
    )
    require(
        correction.instrument([dict(row, U=[0, 0])], prior, cost)["disposition"]
        == "HOLD",
        "zero instrument determinant",
    )
    wide = [
        {"index": i, "H": [1 << 27, 0], "Z": [1 << 27, 0], "T": 512, "U": [4096, 4096]}
        for i in range(512)
    ]
    wide_result = correction.instrument(wide, prior, cost)
    require(
        int(wide_result["moments"]["determinant"]) == 1 << 133
        and wide_result["moments"]["bit_lengths"]["determinant"] == 134,
        "IV exact arithmetic exceeds 128 bits",
    )
    checks += [
        "signed_instrument_inverse",
        "zero_instrument_hold",
        "instrument_more_than_128_bits",
    ]

    class FailedNative:
        calls = 0
        native_ns = 0

        def call(self, *args, **kwargs):
            self.calls += 1
            self.native_ns += 7
            raise ArithmeticError("injected post-attempt transport failure")

    fake_cost = {}
    try:
        fit_call(FailedNative(), [clean], prior, fake_cost, "fixed-fixture")
    except ArithmeticError:
        pass
    else:
        raise AssertionError("failure injection did not fail")
    require(
        fake_cost
        == {
            "native_fit_rows_presented": 1,
            "native_fit_call_attempts": 1,
            "native_fit_ns": 7,
            "native_fit_unknown_or_failed_call_upper_bound": 1,
        },
        "partial native attempt ledger survives exception",
    )
    checks.append("failure_cost_preserved_with_unknown_bound")

    gate = root / "gate"
    gate.mkdir()
    write(gate / "SOURCE_MANIFEST.json", {"fixture": True})
    try:
        bootstrap(
            SimpleNamespace(
                manifest=gate / "SOURCE_MANIFEST.json",
                source_pin="0" * 64,
                stage="fixture",
            )
        )
    except ValueError as error:
        require(str(error) == "external source manifest pin", "source pin order")
    else:
        raise AssertionError("incorrect source pin accepted")
    write(gate / "FIT_SEAL.json", {"fixture": True})
    original = data.evaluation
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError("evaluation generator reached before external fit pin")

    data.evaluation = forbidden
    try:
        try:
            evaluate.evaluate(gate, protocol, "f" * 64, "0" * 64, {})
        except ValueError as error:
            require("external/file pin differs" in str(error), "fit pin order")
        else:
            raise AssertionError("incorrect fit pin accepted")
    finally:
        data.evaluation = original
    require(not calls, "no evaluation generator access before external pin")
    checks += ["source_pin_before_module_execution", "fit_pin_before_labels"]

    before_metric = dict(cost)
    metric = reporting.score(
        [[1, -1] for _ in range(128)], [[0, 0] for _ in range(128)], cost
    )
    expected_metric_cost = {
        "metric_calls_attempted": 1,
        "metric_calls_completed": 1,
        "metric_rows_attempted": 128,
        "metric_rows_completed": 128,
        "metric_prediction_coordinates_read": 256,
        "metric_target_coordinates_read": 256,
        "metric_coordinate_pairs_scored": 256,
        "metric_squared_error_terms": 256,
        "metric_absolute_error_terms": 256,
    }
    require(
        metric["sse_q48"] == "256" and metric["max_abs_error_q24"] == 1,
        "fixed metric arithmetic",
    )
    require(
        {
            key: value - before_metric.get(key, 0)
            for key, value in cost.items()
            if value != before_metric.get(key, 0)
        }
        == expected_metric_cost,
        "actual scoring row and coordinate counts",
    )
    checks.append("metric_row_coordinate_cost")

    old_load, old_released, old_write = (
        evaluate.load_sealed,
        evaluate.evaluate_released,
        evaluate.write,
    )
    state = {"loads": 0, "persistence_failure": False}
    postcheck_scenarios = []

    def injected_load(*args, **kwargs):
        state["loads"] += 1
        if state["loads"] == 1:
            return {}, {"fixture": True}
        raise ValueError("injected final fit validation failure")

    def injected_released(*args, **kwargs):
        raise ArithmeticError("injected released evaluation failure")

    def injected_write(path, value):
        if state["persistence_failure"] and path.name == "FAILURE_POSTCHECK.json":
            raise OSError("injected failure-journal persistence failure")
        return old_write(path, value)

    evaluate.load_sealed = injected_load
    evaluate.evaluate_released = injected_released
    evaluate.write = injected_write
    try:
        for persistence_failure in (False, True):
            state.update(loads=0, persistence_failure=persistence_failure)
            fault = root / ("fault-triple" if persistence_failure else "fault-pair")
            fault.mkdir()
            simulated_cost = {}
            try:
                evaluate.evaluate(fault, protocol, "f" * 64, "e" * 64, simulated_cost)
            except BaseExceptionGroup as group:
                expected_types = (ArithmeticError, ValueError)
                if persistence_failure:
                    expected_types += (OSError,)
                require(
                    tuple(type(x) for x in group.exceptions) == expected_types,
                    "original, postcheck and persistence errors retained",
                )
            else:
                raise AssertionError("injected evaluation failure disappeared")
            require(
                state["loads"] == 2 and simulated_cost == {"fit_postcheck_attempts": 1},
                "failure path performs and counts its final fit check",
            )
            if not persistence_failure:
                record = read(fault / "evaluation" / "FAILURE_POSTCHECK.json")
                require(
                    "ArithmeticError" in record["original_error"]
                    and "ValueError" in record["fit_postcheck_error"],
                    "separate retained original and final-validation tracebacks",
                )
            postcheck_scenarios.append(
                {
                    "persistence_failure": persistence_failure,
                    "simulated_postcheck_cost": simulated_cost,
                }
            )
            bump(cost, "fixture_failure_scenarios")
    finally:
        evaluate.load_sealed, evaluate.evaluate_released, evaluate.write = (
            old_load,
            old_released,
            old_write,
        )
    checks += [
        "evaluation_and_postcheck_errors_preserved",
        "failure_persistence_keeps_all_three_errors",
    ]
    result = {
        "status": "PASS",
        "checks": checks,
        "fixed_fixtures_only": True,
        "new_formal_training_rows": 0,
        "new_formal_evaluation_rows": 0,
        "actual_native_calls": 0,
        "simulated_failure_ledger": fake_cost,
        "simulated_postcheck_scenarios": postcheck_scenarios,
        "cost": dict(cost),
    }
    write(root / "FIXTURE_RESULT.json", result)
    return file_row(root, root / "FIXTURE_RESULT.json")
