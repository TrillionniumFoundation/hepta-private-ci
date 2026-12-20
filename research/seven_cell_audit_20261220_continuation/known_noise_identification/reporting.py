"""Exact paired aggregation; seeds, not A levels or time steps, are units."""

from fractions import Fraction

from .study_io import bump, require


def fraction_record(value):
    return {
        "numerator": str(value.numerator),
        "denominator": str(value.denominator),
        "value": float(value),
    }


def score(predictions, targets, cost):
    bump(cost, "metric_calls_attempted")
    require(len(predictions) == len(targets) == 128, "fixed heldout trajectory count")
    errors = []
    for predicted, actual in zip(predictions, targets, strict=True):
        bump(cost, "metric_rows_attempted")
        require(
            type(predicted) is list
            and type(actual) is list
            and len(predicted) == len(actual) == 2,
            "Q24 pairs",
        )
        for first, second in zip(predicted, actual, strict=True):
            bump(cost, "metric_prediction_coordinates_read")
            bump(cost, "metric_target_coordinates_read")
            require(type(first) is int and type(second) is int, "integer coordinates")
            errors.append(first - second)
            bump(cost, "metric_coordinate_pairs_scored")
        bump(cost, "metric_rows_completed")
    total = sum(x * x for x in errors)
    bump(cost, "metric_squared_error_terms", len(errors))
    maximum = max(map(abs, errors))
    bump(cost, "metric_absolute_error_terms", len(errors))
    bump(cost, "metric_calls_completed")
    return {
        "sse_q48": str(total),
        "coordinates": len(errors),
        "mse": fraction_record(Fraction(total, len(errors) * (1 << 48))),
        "max_abs_error_q24": maximum,
    }


def summarize(protocol, models, scores):
    denominator = int(protocol["evaluation"]["mse_denominator"])
    seeds, amplitudes = protocol["seed_indices"], protocol["amplitudes_q24"]
    require(
        set(scores) == {(s, a) for s in seeds for a in amplitudes},
        "all fixed cases must contribute",
    )
    arms = protocol["arms"]

    def loss(seed, amplitude, arm):
        value = scores[(seed, amplitude)][arm]
        require(value["coordinates"] == 256, "fixed MSE denominator")
        return Fraction(int(value["sse_q48"]), denominator)

    def comparison(first, second, selected):
        per_seed = []
        for seed in seeds:
            value = sum(
                (loss(seed, a, first) - loss(seed, a, second) for a in selected),
                Fraction(),
            ) / len(selected)
            per_seed.append({"seed": seed, "delta": fraction_record(value)})
        numbers = [
            Fraction(int(x["delta"]["numerator"]), int(x["delta"]["denominator"]))
            for x in per_seed
        ]
        return {
            "first": first,
            "minus": second,
            "amplitudes_q24": selected,
            "per_seed": per_seed,
            "mean": fraction_record(sum(numbers, Fraction()) / len(seeds)),
            "better_seeds": sum(x < 0 for x in numbers),
            "equal_seeds": sum(x == 0 for x in numbers),
            "worse_seeds": sum(x > 0 for x in numbers),
            "independent_unit_count": len(seeds),
        }

    means = {}
    for arm in arms:
        per_amplitude = {}
        for amplitude in amplitudes:
            per_amplitude[str(amplitude)] = fraction_record(
                sum((loss(s, amplitude, arm) for s in seeds), Fraction()) / len(seeds)
            )
        means[arm] = {
            "by_amplitude": per_amplitude,
            "by_seed_nonzero": [
                {
                    "seed": seed,
                    "mse": fraction_record(
                        sum(
                            (loss(seed, a, arm) for a in amplitudes if a > 0),
                            Fraction(),
                        )
                        / (len(amplitudes) - 1)
                    ),
                }
                for seed in seeds
            ],
            "all_amplitudes": fraction_record(
                sum((loss(s, a, arm) for s in seeds for a in amplitudes), Fraction())
                / (len(seeds) * len(amplitudes))
            ),
            "nonzero_amplitudes": fraction_record(
                sum(
                    (loss(s, a, arm) for s in seeds for a in amplitudes if a > 0),
                    Fraction(),
                )
                / (len(seeds) * (len(amplitudes) - 1))
            ),
        }
    diagnostics = {}
    for arm in arms:
        values = [models[(s, a)][arm] for s in seeds for a in amplitudes]
        diagnostics[arm] = {
            "HOLD": sum(x["disposition"] == "HOLD" for x in values),
            "unchanged": sum(x["disposition"] == "unchanged" for x in values),
            "clipped_candidates": sum(
                any(x.get("clipped_coordinates", [])) for x in values
            ),
            "parameter_errors": [],
        }
        if arm != "zero_output":
            for seed in seeds:
                for amplitude in amplitudes:
                    theta = models[(seed, amplitude)][arm]["coefficients_q8"]
                    error = sum(
                        (x - y) ** 2
                        for x, y in zip(theta, protocol["teacher_q8"], strict=True)
                    )
                    diagnostics[arm]["parameter_errors"].append(
                        {
                            "seed": seed,
                            "amplitude_q24": amplitude,
                            "coefficients_q8": theta,
                            "physical_squared_error": fraction_record(
                                Fraction(error, 256 * 256)
                            ),
                        }
                    )
    nonzero = [a for a in amplitudes if a > 0]
    comparisons = [
        comparison("instrument_u_host", "ordinary_native_ls", nonzero),
        comparison("instrument_u_host", "known_noise_host_correction", nonzero),
    ]
    comparisons += [
        comparison(arm, baseline, nonzero)
        for arm in arms[:3]
        for baseline in ("old_source", "zero_output")
    ]
    return {
        "primary": comparison(
            "known_noise_host_correction", "ordinary_native_ls", nonzero
        ),
        "predeclared_secondary": comparisons,
        "mse": means,
        "diagnostics": diagnostics,
        "weak_instruments": [
            {
                "seed": seed,
                "amplitude_q24": amplitude,
                "moments": models[(seed, amplitude)]["instrument_u_host"]["moments"],
            }
            for seed in seeds
            for amplitude in amplitudes
        ],
        "case_count": len(scores),
        "statistical_units": len(seeds),
        "confidence_or_RSI_claim": False,
        "limits": [
            "Fixed finite known-family synthetic identification",
            "No amplitude, weak-tool, HOLD or unfavorable case was excluded",
            "Known-noise arm has extra preset variance information",
            "Host prototypes are not native-qualified or compute-matched",
            "No inference to original macro task NLL, global NDU or RSI",
        ],
    }


def markdown(report):
    lines = [
        "# Known-noise identification: fixed 32-case result",
        "",
        "Sampling unit: 8 seeds. Lower physical MSE is better.",
        "",
        "The primary comparison averages the three nonzero amplitudes within each seed.",
        "",
        "| Arm | Mean over nonzero A | Mean over all A |",
        "|---|---:|---:|",
    ]
    for arm, value in report["mse"].items():
        lines.append(
            f"| {arm} | {value['nonzero_amplitudes']['value']:.12g} | "
            f"{value['all_amplitudes']['value']:.12g} |"
        )
    primary = report["primary"]
    lines += [
        "",
        f"Primary corrected minus ordinary: {primary['mean']['value']:.12g}.",
        (
            f"Seed signs: {primary['better_seeds']} better, "
            f"{primary['equal_seeds']} equal, {primary['worse_seeds']} worse."
        ),
        "",
        (
            "All IV moments, clipping, HOLDs, parameter errors and secondary "
            "comparisons are retained in RESULT.json. No statistical superiority, "
            "owner-adoption, new-task learning or RSI claim is implied."
        ),
        "",
    ]
    return "\n".join(lines)
