"""Render only retained exact Colab rows; no model, native call or refitting."""

import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value(pair):
    return Fraction(int(pair[0]), int(pair[1]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result_path = args.evidence / "RESULT.json"
    trace_path = args.evidence / "TRACE.json.gz"
    result = json.loads(result_path.read_text())
    before = {str(p): sha(p) for p in (result_path, trace_path)}
    assert result["status"] == "PASS" and sha(trace_path) == result["trace_sha256"]
    trace = json.loads(gzip.decompress(trace_path.read_bytes()))
    assert len(trace) == result["trace_rows"] == 2097
    cases = [(Fraction(1,100), Fraction(0)), (Fraction(0), Fraction(1,100)),
             (Fraction(1,100), Fraction(1,100))]
    selected = {}
    for q, r in cases:
        rows = [row for row in trace if row["method"] == "markov_matrix_and_step_cost"
                and value(row["q"]) == q and value(row["r"]) == r]
        rows.sort(key=lambda x: x["T"])
        assert [row["T"] for row in rows] == list(range(257))
        selected[q, r] = rows
    counterexample = [x for x in trace if x["method"] == "nonmonotone_reset_counterexample"]
    assert len(counterexample) == 1
    args.output.mkdir(parents=True, exist_ok=True)
    target = args.output / "retention_plot_data.csv"
    names = ["mse_first_over_variance", "mse_latest_over_variance",
             "correct_first", "correct_latest", "native_calls", "logical_work"]
    with target.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["T", "q", "r", *names])
        for (q, r), rows in selected.items():
            for row in rows:
                writer.writerow([row["T"], str(q), str(r),
                                 *[format(float(value(row["values"][name])), ".17g") for name in names]])
    with target.open(newline="") as stream:
        saved = list(csv.DictReader(stream))
    expected_rows = [row for rows in selected.values() for row in rows]
    assert len(saved) == len(expected_rows) == 771
    for saved_row, original in zip(saved, expected_rows, strict=True):
        assert int(saved_row["T"]) == original["T"]
        assert Fraction(saved_row["q"]) == value(original["q"])
        assert Fraction(saved_row["r"]) == value(original["r"])
        assert all(float(saved_row[name]) == float(value(original["values"][name])) for name in names)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 3, figsize=(11.8, 6.4), sharex=True,
                             sharey="row", layout="constrained")
    titles = ["False writes only", "False resets only", "Both errors"]
    colors = ["#0072B2", "#D55E00"]
    for column, ((q, r), rows) in enumerate(selected.items()):
        t = [row["T"] for row in rows]
        axes[0,column].set_title(titles[column] + "\n" + f"q={float(q):.2f}, r={float(r):.2f}", pad=10)
        for index, (name, label) in enumerate([("first", "First-cue slot"), ("latest", "Latest-cue slot")]):
            style = "-" if index == 0 else "--"
            axes[0,column].plot(t, [float(value(row["values"][f"mse_{name}_over_variance"])) for row in rows],
                                style, color=colors[index], linewidth=2, label=label)
            axes[1,column].plot(t, [float(value(row["values"][f"correct_{name}"])) for row in rows],
                                style, color=colors[index], linewidth=2, label=label)
        for axis in axes[:,column]:
            axis.grid(alpha=0.18)
            axis.set_xlim(0, 256)
        axes[0,column].set_ylim(-0.03, 2.03)
        axes[1,column].set_ylim(-0.03, 1.03)
        axes[1,column].set_xlabel("HOLD events after initial write")
    axes[0,0].set_ylabel("MSE / payload variance")
    axes[1,0].set_ylabel("Original cue retention probability")
    axes[0,2].legend(loc="lower right", frameon=False)
    fig.suptitle("Memory retention under independent gate errors\n"
                 "Exact conditional model · original Colab trace · no fitted curves", fontsize=14)
    for extension in ("png", "svg", "pdf"):
        p = args.output / ("retention_error_curves." + extension)
        if p.exists():
            raise FileExistsError(p)
        fig.savefig(p, dpi=180)
    plt.close(fig)
    assert before == {str(p): sha(p) for p in (result_path, trace_path)}
    result = {
        "schema": "hepta.retention-error.saved-trace-render.v1", "status": "PASS",
        "source_sha256": sha(Path(__file__)), "input_sha256": before,
        "exact_trace_rows": 2097, "display_rows": 771,
        "csv_float_roundtrip_matches_exact_values": True,
        "new_fits": 0, "new_rng_draws": 0, "native_calls": 0,
        "new_mathematical_check_executions": 0,
        "counterexample_display": {
            name: {k: float(value(v)) for k, v in counterexample[0][name].items()}
            for name in ("less_reset", "more_reset")
        },
        "artifacts": {
            p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
            for p in [target, *[args.output/("retention_error_curves."+ext) for ext in ("png","svg","pdf")]]
        },
        "scope": "display of saved exact iid-model results, not empirical learned-gate performance",
    }
    with (args.output / "RENDER_VALIDATION.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
