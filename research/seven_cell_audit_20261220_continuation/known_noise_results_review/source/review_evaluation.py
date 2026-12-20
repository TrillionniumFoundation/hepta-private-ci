"""Independent full-trajectory metrics, alias checks and 8-seed aggregation."""

import json
import struct
from fractions import Fraction

from review_fit import ARMS, word
from review_io import check_files, identity, read
from review_math import S, be_step, metric_matches, require, score


def fraction_matches(record, expected):
    require(
        Fraction(int(record["numerator"]), int(record["denominator"])) == expected
        and record["value"] == float(expected),
        "exact rational aggregate",
    )


def check_comparison(record, scores, protocol):
    selected = record["amplitudes_q24"]
    require(
        selected == [a for a in protocol["amplitudes_q24"] if a > 0],
        "fixed primary/secondary amplitude set",
    )
    first, second = record["first"], record["minus"]
    values = []
    for saved, seed in zip(record["per_seed"], protocol["seed_indices"], strict=True):
        require(saved["seed"] == seed, "seed aggregation order")
        delta = Fraction(
            sum(scores[(seed, a)][first] - scores[(seed, a)][second] for a in selected),
            len(selected) * 256 * S * S,
        )
        fraction_matches(saved["delta"], delta)
        values.append(delta)
    fraction_matches(record["mean"], sum(values, Fraction()) / 8)
    require(
        record["better_seeds"] == sum(x < 0 for x in values)
        and record["equal_seeds"] == sum(x == 0 for x in values)
        and record["worse_seeds"] == sum(x > 0 for x in values)
        and record["independent_unit_count"] == 8,
        "eight paired seed signs",
    )
    return values


def review(root, protocol, models, result, cost):
    aliases = read(root / "evaluation/PREDICTION_ALIASES.json")
    require(len(aliases) == 160, "all five-arm aliases")
    alias_map = {(x["seed"], x["amplitude_q24"], x["arm"]): x for x in aliases}
    require(len(alias_map) == 160, "unique complete aliases")
    scores, maxima, frames = {}, {}, {}
    actual_calls = distinct = 0
    for seed in protocol["seed_indices"]:
        folder = root / "evaluation" / ("seed-" + str(seed))
        panel = read(folder / "EVALUATION_DATA.json")
        require(
            panel["seed"] == seed and panel["namespace"] == protocol["namespace"],
            "evaluation namespace",
        )
        require(
            len(panel["observations"]) == len(panel["inputs"]) == 128,
            "fresh panel size",
        )
        teacher, targets = None, []
        for index, (inputs, observation) in enumerate(
            zip(panel["inputs"], panel["observations"], strict=True)
        ):
            require(
                (inputs["episode"], inputs["step"]) == divmod(index, 16),
                "eight 16-step episode order",
            )
            if inputs["step"] == 0:
                teacher = [0, 0]
            require(
                teacher is not None
                and {k: v for k, v in observation.items() if k != "Z"} == inputs,
                "panel input binding",
            )
            require(
                inputs["T"]
                == 64
                + word(
                    protocol,
                    seed,
                    "evaluation-time",
                    inputs["episode"],
                    inputs["step"],
                    0,
                    cost,
                )
                % 449,
                "fresh T namespace",
            )
            for axis in range(2):
                require(
                    inputs["U"][axis]
                    == -4096
                    + word(
                        protocol,
                        seed,
                        "evaluation-drive",
                        inputs["episode"],
                        inputs["step"],
                        axis,
                        cost,
                    )
                    % 8193,
                    "fresh U namespace",
                )
            teacher = be_step(
                teacher,
                inputs["T"],
                inputs["U"],
                protocol["teacher_q8"],
                cost,
                "evaluation_teacher_checks",
            )
            require(observation["Z"] == teacher, "saved clean evaluation target")
            targets.append(teacher)
        cache, observed_parameters = {}, set()
        for prediction in sorted(folder.glob("PREDICTION-*.json")):
            item = read(prediction)
            theta = item["key"]["coefficients_q8"]
            expected_key = {
                "forward_library_sha256": protocol["libraries"]["forward"][
                    "library_sha256"
                ],
                "coefficients_q8": theta,
                "evaluation_inputs_sha256": identity(panel["inputs"]),
                "initial_state_q24": [0, 0],
            }
            require(
                item["key"] == expected_key
                and prediction.name == "PREDICTION-" + identity(expected_key) + ".json",
                "complete cache identity",
            )
            expected, state = [], None
            for inputs in panel["inputs"]:
                if inputs["step"] == 0:
                    state = [0, 0]
                previous = state
                state = be_step(
                    state,
                    inputs["T"],
                    inputs["U"],
                    theta,
                    cost,
                    "native_output_Fraction_checks",
                )
                expected.append(state)
                label = (
                    f"seed={seed}/model={identity(expected_key)}/"
                    f"ep={inputs['episode']}/step={inputs['step']}"
                )
                require(label not in frames, "no duplicate expected native call")
                frames[label] = (previous, inputs, theta, state)
            require(
                item["states"] == expected,
                "native free rollout without teacher forcing",
            )
            total, maximum = score(item["states"], targets, cost)
            metric_matches(item["metric"], total, maximum)
            cache[str(prediction.relative_to(root))] = (theta, total, maximum)
            observed_parameters.add(tuple(theta))
            actual_calls += 128
            distinct += 1
        required_parameters = {
            tuple(model["coefficients_q8"])
            for a in protocol["amplitudes_q24"]
            for model in models[(seed, a)].values()
            if model["coefficients_q8"] is not None
        }
        require(
            observed_parameters == required_parameters
            and len(cache) == len(required_parameters),
            "no padding or missing predictor",
        )
        zeros = read(folder / "ZERO_OUTPUT.json")["states"]
        require(zeros == [[0, 0] for _ in range(128)], "literal zero arm")
        zero_sse, zero_max = score(zeros, targets, cost)
        cache[str((folder / "ZERO_OUTPUT.json").relative_to(root))] = (
            None,
            zero_sse,
            zero_max,
        )
        for amplitude in protocol["amplitudes_q24"]:
            scores[(seed, amplitude)], maxima[(seed, amplitude)] = {}, {}
            for arm in ARMS:
                alias = alias_map[(seed, amplitude, arm)]
                theta = models[(seed, amplitude)][arm]["coefficients_q8"]
                require(alias["coefficients_q8"] == theta, "model alias identity")
                check_files(root, [alias["prediction"]])
                cached_theta, total, maximum = cache[alias["prediction"]["path"]]
                require(
                    cached_theta == theta, "alias uses actual same-parameter output"
                )
                scores[(seed, amplitude)][arm] = total
                maxima[(seed, amplitude)][arm] = maximum
    saved_scores = read(root / "evaluation/CASE_SCORES.json")
    require(len(saved_scores) == 32, "all score rows")
    for case in saved_scores:
        key = (case["seed"], case["amplitude_q24"])
        for arm in ARMS:
            metric_matches(case["scores"][arm], scores[key][arm], maxima[key][arm])
    trace = [
        json.loads(x)
        for x in (root / "evaluation/NATIVE_PREDICTION_TRACE.jsonl")
        .read_text()
        .splitlines()
    ]
    require(len(trace) == actual_calls * 2, "prediction attempt/return journal")
    native_ns, seen = 0, set()
    for index in range(actual_calls):
        before, after = trace[2 * index : 2 * index + 2]
        require(
            (before["event"], after["event"]) == ("before", "after")
            and before["label"] == after["label"],
            "prediction journal order",
        )
        label = before["label"]
        require(label in frames and label not in seen, "every actual call used once")
        seen.add(label)
        state, public, theta, output = frames[label]
        require(
            before["state"] == state
            and before["public_input"] == public
            and before["coefficients_q8"] == theta
            and after["state"] == output,
            "journal binds preserved native trajectory",
        )
        require(
            after["output_hex"] == struct.pack("<ii", *output).hex()
            and before["source_hex"] == struct.pack("<ii", *state).hex()
            and before["workspace_hex"]
            == struct.pack("<QQHhhh", public["T"], 1, *theta, *public["U"]).hex(),
            "raw native frame",
        )
        native_ns += after["native_ns"]
    require(seen == set(frames), "all required native frames")
    ledger = result["evaluation_cost"]
    require(
        ledger["native_prediction_call_attempts"]
        == ledger["native_prediction_returns"]
        == actual_calls
        <= 12288,
        "actual prediction count",
    )
    require(
        ledger["native_prediction_ns"] == native_ns
        and ledger["distinct_native_parameter_rollouts"] == distinct,
        "native cost",
    )
    metric_calls = distinct + 8
    require(
        ledger["metric_calls_completed"]
        == ledger["metric_calls_attempted"]
        == metric_calls
        and ledger["metric_rows_completed"]
        == ledger["metric_rows_attempted"]
        == metric_calls * 128
        and ledger["metric_coordinate_pairs_scored"] == metric_calls * 256
        and ledger["metric_prediction_coordinates_read"] == metric_calls * 256
        and ledger["metric_target_coordinates_read"] == metric_calls * 256
        and ledger["metric_squared_error_terms"] == metric_calls * 256
        and ledger["metric_absolute_error_terms"] == metric_calls * 256,
        "metric visits; aliases not rescored",
    )
    require(
        ledger["fit_postcheck_completed"] == 1
        and ledger["restored_cases"] == 64
        and ledger["restored_parameter_pairs"] == 256,
        "complete pre/post restoration",
    )
    summary = result["summary"]
    require(
        summary["case_count"] == 32
        and summary["statistical_units"] == 8
        and summary["confidence_or_RSI_claim"] is False,
        "finite-family scope",
    )
    for arm in ARMS:
        values = [
            models[(s, a)][arm] for s in range(8) for a in protocol["amplitudes_q24"]
        ]
        diagnostic = summary["diagnostics"][arm]
        require(
            diagnostic["HOLD"] == sum(x["disposition"] == "HOLD" for x in values)
            and diagnostic["unchanged"]
            == sum(x["disposition"] == "unchanged" for x in values)
            and diagnostic["clipped_candidates"]
            == sum(any(x.get("clipped_coordinates", [])) for x in values),
            "all HOLD, unchanged and clipped counts",
        )
        if arm == "zero_output":
            require(diagnostic["parameter_errors"] == [], "zero has no parameter")
        else:
            expected_keys = [
                (s, a) for s in range(8) for a in protocol["amplitudes_q24"]
            ]
            for row, key in zip(
                diagnostic["parameter_errors"], expected_keys, strict=True
            ):
                theta = models[key][arm]["coefficients_q8"]
                require(
                    (row["seed"], row["amplitude_q24"]) == key
                    and row["coefficients_q8"] == theta,
                    "parameter diagnostic identity",
                )
                error = Fraction(
                    sum(
                        (x - y) ** 2
                        for x, y in zip(theta, protocol["teacher_q8"], strict=True)
                    ),
                    256**2,
                )
                fraction_matches(row["physical_squared_error"], error)
    require(
        summary["weak_instruments"]
        == [
            {
                "seed": s,
                "amplitude_q24": a,
                "moments": models[(s, a)]["instrument_u_host"]["moments"],
            }
            for s in range(8)
            for a in protocol["amplitudes_q24"]
        ],
        "all weak instruments preserved without selection",
    )
    primary = summary["primary"]
    require(
        (primary["first"], primary["minus"])
        == ("known_noise_host_correction", "ordinary_native_ls"),
        "unchanged primary",
    )
    per_seed = check_comparison(primary, scores, protocol)
    pairs = [
        ("instrument_u_host", "ordinary_native_ls"),
        ("instrument_u_host", "known_noise_host_correction"),
    ]
    pairs += [(arm, base) for arm in ARMS[:3] for base in ("old_source", "zero_output")]
    require(
        len(summary["predeclared_secondary"]) == len(pairs), "all secondary contrasts"
    )
    for saved, expected in zip(summary["predeclared_secondary"], pairs, strict=True):
        require(
            (saved["first"], saved["minus"]) == expected, "declared secondary order"
        )
        check_comparison(saved, scores, protocol)
    for arm in ARMS:
        mean = summary["mse"][arm]
        for amplitude in protocol["amplitudes_q24"]:
            expected = Fraction(
                sum(scores[(s, amplitude)][arm] for s in range(8)), 8 * 256 * S * S
            )
            fraction_matches(mean["by_amplitude"][str(amplitude)], expected)
        fraction_matches(
            mean["all_amplitudes"],
            Fraction(sum(values[arm] for values in scores.values()), 32 * 256 * S * S),
        )
        fraction_matches(
            mean["nonzero_amplitudes"],
            Fraction(
                sum(values[arm] for (_, a), values in scores.items() if a),
                24 * 256 * S * S,
            ),
        )
        for row, seed in zip(mean["by_seed_nonzero"], range(8), strict=True):
            require(row["seed"] == seed, "mean seed index")
            fraction_matches(
                row["mse"],
                Fraction(
                    sum(
                        scores[(seed, a)][arm] for a in protocol["amplitudes_q24"] if a
                    ),
                    3 * 256 * S * S,
                ),
            )
    average = sum(per_seed, Fraction()) / 8
    return {
        "primary_delta": float(average),
        "primary_exact": str(average),
        "per_seed_deltas": [str(x) for x in per_seed],
        "better": sum(x < 0 for x in per_seed),
        "equal": sum(x == 0 for x in per_seed),
        "worse": sum(x > 0 for x in per_seed),
        "native_calls_verified": actual_calls,
        "distinct_rollouts": distinct,
        "all_cases": 32,
        "statistical_units": 8,
        "forward_guard_evidence": "checked by pinned runtime; raw forward guards not retained",
    }
