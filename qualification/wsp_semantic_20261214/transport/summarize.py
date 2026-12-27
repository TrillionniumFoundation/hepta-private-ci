"""Lossless public table interning and retrospective paired-day diagnostics.

No checkpoint is fitted or selected. Intervals describe already inspected F
history; they are not prospective confidence guarantees or adoption gates.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import numpy as np


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def interval(values, samples):
    means = values[samples].mean(1)
    return [float(v) for v in np.quantile(means, [.025, .975])]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    directory = args.directory
    raw = (directory / "economic_result.json").read_bytes()
    original = json.loads(raw)
    record = copy.deepcopy(original)
    tables = {}
    for arm in record["results"]:
        arm["evaluations"] = {
            phase: {"table_sha256": sha(encoded(table))}
            for phase, table in arm["evaluations"].items()
            if tables.setdefault(sha(encoded(table)), table) is not None
        }
    packed = dict(
        schema="hepta.wsp.transport-replay-interned.v1",
        original_sha256=sha(raw),
        original_bytes=len(raw),
        reconstruction="replace each evaluations[phase] reference with tables[table_sha256]; json.dumps(indent=2, allow_nan=False) plus newline",
        report=record,
        tables=tables,
    )
    rebuilt = copy.deepcopy(record)
    for arm in rebuilt["results"]:
        arm["evaluations"] = {
            phase: tables[reference["table_sha256"]]
            for phase, reference in arm["evaluations"].items()
        }
    rebuilt_raw = (json.dumps(rebuilt, indent=2, allow_nan=False) + "\n").encode()
    assert rebuilt_raw == raw
    packed_raw = (json.dumps(packed, indent=2, allow_nan=False) + "\n").encode()
    (directory / "economic_interned.json").write_bytes(packed_raw)

    classification_raw = (directory / "result.json").read_bytes()
    classification = json.loads(classification_raw)
    models = classification["models"]
    dates = [row["date"] for row in models["B_Laplace1_prior"]["F"]["daily"]]
    n = len(dates)
    assert n == 16 and len(set(dates)) == n
    repetitions = 20000
    rng = np.random.Generator(np.random.PCG64(20261214))
    samples = {"iid_observed_days": rng.integers(0, n, (repetitions, n))}
    for length in (2, 3):
        starts = rng.integers(0, n, (repetitions, (n + length - 1) // length))
        samples[f"circular_blocks_{length}_observed_days"] = (
            (starts[:, :, None] + np.arange(length)) % n
        ).reshape(repetitions, -1)[:, :n]
    comparisons = []
    for control in ["B_Laplace1_prior", "B_Jeffreys05_prior"]:
        control_rows = models[control]["F"]["daily"]
        for name in sorted(models):
            if name in ["B_Laplace1_prior", "B_Jeffreys05_prior"]:
                continue
            rows = models[name]["F"]["daily"]
            assert [row["date"] for row in rows] == dates
            assert all(a["n"] == b["n"] for a, b in zip(rows, control_rows))
            for metric in ["nll_mean", "brier_mean"]:
                differences = np.array([a[metric] - b[metric] for a, b in zip(rows, control_rows)])
                assert np.isfinite(differences).all()
                loo = (differences.sum() - differences) / (n - 1)
                comparisons.append(dict(
                    model=name, control=control, metric=metric,
                    sign="negative is improvement", equal_observed_day_weight=True,
                    mean_difference=float(differences.mean()),
                    sample_standard_deviation=float(differences.std(ddof=1)),
                    better_days=int((differences < 0).sum()),
                    worse_days=int((differences > 0).sum()),
                    tied_days=int((differences == 0).sum()),
                    leave_one_day_out_min=float(loo.min()),
                    leave_one_day_out_max=float(loo.max()),
                    empirical_percentile_95={key: interval(differences, index) for key, index in samples.items()},
                    daily_differences=[dict(date=date, difference=float(value)) for date, value in zip(dates, differences)],
                ))
    summary = dict(
        schema="hepta.wsp.transport-retrospective-summary.v1",
        classification_sha256=sha(classification_raw),
        economic_original_sha256=sha(raw),
        economic_interned_sha256=sha(packed_raw),
        reconstruction_exact=True,
        unique_economic_tables=len(tables),
        repeated_economic_tables=len(record["results"]) * 4,
        fixed_arms=len(original["results"]),
        F_all_scenarios_all_wait=all(
            scenario["calls"] + scenario["puts"] == 0
            for arm in original["results"]
            for scenario in arm["evaluations"]["F"]["scenarios"]
        ),
        five_refusals_passed=all(case["exit_code"] != 0 and case["output_absent"] for case in original["five_refusals"]),
        statistical_scope="Retrospective sensitivity description on repeatedly inspected historical F. Not fresh confirmation, simultaneous inference, or a stationarity assertion.",
        calendar_scope="Blocks follow observed date order; missing calendar days have not been imputed.",
        model_selection_performed=False,
        new_parameters_fitted=False,
        seed=20261214, bootstrap_repetitions=repetitions,
        dates=dates, comparisons=comparisons,
    )
    (directory / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key not in ["dates", "comparisons"]}, indent=2))


if __name__ == "__main__":
    main()
