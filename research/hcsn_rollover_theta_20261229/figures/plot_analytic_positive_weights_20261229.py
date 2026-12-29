"""Render two panels from saved analytic-target arrays, without fitting."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import LogLocator, NullFormatter


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    here = Path(__file__).resolve().parent
    root = here.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=root / "tools/hcsn/analytic_target_20261229/RESULTS.json")
    parser.add_argument("--output", type=Path, default=here / "HCSN_Analytic_Positive_Weights_20261229.png")
    args = parser.parse_args()
    expected = "91013c6d1c49a4d47481067af4590646fc2cb9504d319c6516209ba1ead21822"
    if sha(args.input) != expected:
        raise ValueError("saved qualification SHA mismatch")
    data = json.loads(args.input.read_text())
    t = np.asarray(data["fixed_grid"]["dates"])
    target = np.asarray(data["fixed_grid"]["closed_form"])
    compiled = np.asarray(data["fixed_grid"]["predictions"])
    rates = np.asarray(data["weights"]["rates"])
    old_weights = np.asarray(data["weights"]["baseline"])
    new_weights = np.asarray(data["weights"]["final_positive"])
    baseline = (np.exp(-np.outer(t, rates)) @ old_weights[:, None]).ravel()
    old_error, new_error = np.abs(baseline - target), np.abs(compiled - target)
    assert len(t) == 2002 and len(rates) == 151 and np.all(new_weights > 0)
    assert abs(old_error.max() - data["fixed_grid"]["metrics"]["baseline"]["maximum_absolute_error"]) < 2e-14
    assert abs(new_error.max() - data["fixed_grid"]["metrics"]["anchored_analytic"]["maximum_absolute_error"]) < 2e-14
    positive_time = t > 0
    bound = data["all_time_error_bound"]["evaluated_with_f64_eta_for_scale_only"]
    transfer = data["construction"]["transfer"]
    indices = transfer["indices"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.labelsize": 11, "axes.titlesize": 12,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "savefig.facecolor": "white", "figure.facecolor": "white"})
    fig, (left, right) = plt.subplots(1, 2, figsize=(13.6, 6.25))
    fig.subplots_adjust(left=.075, right=.975, bottom=.24, top=.79, wspace=.27)
    fig.suptitle("Known-target analytic construction", fontsize=19, x=.075, ha="left", y=.955, weight="bold")
    fig.text(.075, .895, "Saved 2,002-point grid  |  151 fixed rates  |  Positive weights without fitting or gradient updates", color="#46515e", fontsize=10.5)
    old_mask = positive_time & (old_error > 0)
    new_mask = positive_time & (new_error > 0)
    left.loglog(t[old_mask], old_error[old_mask], color="#527895", lw=1.7, label="Original baseline vs known target")
    left.loglog(t[new_mask], new_error[new_mask], color="#d86b24", lw=1.9, label="Analytically compiled positive weights")
    left.axhline(bound, color="#806099", ls=(0, (5, 3)), lw=1.4,
                 label="Ideal-real C0 bound, scale evaluation")
    left.set(title="A  |  Absolute error on saved dates", xlabel="Time t", ylabel="Absolute error")
    left.set_xlim(1e-12, 1e12)
    left.set_xticks(10. ** np.arange(-12, 13, 4))
    left.legend(loc="upper left", fontsize=8.5, frameon=False)
    left.text(.04, .06, f"Maximum compiled error: {new_error.max():.3e}\nIdeal-real bound scale: {bound:.3e}",
              transform=left.transAxes, fontsize=9, color="#34404b",
              bbox={"facecolor": "white", "edgecolor": "#e0e5e9", "pad": 5})
    right.loglog(rates, old_weights, color="#527895", lw=2.4, alpha=.8, label="Original positive weights")
    right.loglog(rates, new_weights, color="#d86b24", lw=1.5, ls="--", label="Final analytic positive weights")
    right.scatter(rates[indices], new_weights[indices], s=76, facecolors="white",
                  edgecolors="#283c4e", linewidths=1.5, zorder=5, label="Two fixed mass-transfer nodes")
    right.annotate("+eta\nrate = 0.08531", (rates[indices[0]], new_weights[indices[0]]),
                   xytext=(.18, .58), textcoords="axes fraction", fontsize=9,
                   arrowprops={"arrowstyle": "-", "color": "#697784", "lw": .9})
    right.annotate("-eta\nrate = 11.7216", (rates[indices[1]], new_weights[indices[1]]),
                   xytext=(.70, .58), textcoords="axes fraction", fontsize=9,
                   arrowprops={"arrowstyle": "-", "color": "#697784", "lw": .9})
    right.set(title="B  |  All 151 weights on the frozen rate bank", xlabel="Rate lambda", ylabel="Positive coefficient")
    right.set_ylim(1e-8, .25)
    right.set_xticks(10. ** np.arange(-12, 13, 6))
    right.legend(loc="lower center", fontsize=8.5, frameon=False)
    right.text(.04, .82, f"min weight = {new_weights.min():.3e}\neta = {transfer['eta']:.3e}",
               transform=right.transAxes, fontsize=9, color="#34404b")
    for axis in (left, right):
        axis.grid(True, which="major", color="#dce2e7", lw=.6, alpha=.8)
        axis.tick_params(axis="both", which="major", labelsize=9)
        axis.xaxis.set_minor_formatter(NullFormatter())
        axis.yaxis.set_minor_locator(LogLocator(base=10, subs=[]))
    fig.text(.075, .15, f"t = 0 is off the log axis: baseline error {old_error[0]:.2e}; analytic error {new_error[0]:.2e}.  Transfer markers show node locations; the tiny weight displacement is not resolved.", fontsize=9, color="#46515e")
    fig.text(.075, .102, "Known deterministic target; post-counterexample construction. The reference line is an ideal-real absolute bound, not a floating-point all-input bound.", fontsize=9, color="#46515e")
    fig.text(.075, .057, "Long-tail limitation: reported relative error is approximately 1 at t = 1e16 and 1e20. No new samples or previous selection runs are used in this figure.", fontsize=9, color="#46515e")
    fig.savefig(args.output, dpi=220, metadata={"Software": "Matplotlib; saved-array analytic-target plot"})
    plt.close(fig)
    assert sha(args.input) == expected
    manifest = {"schema": "hepta.hcsn.analytic-target.figure.v1", "input_sha256": expected,
                "input_repository_path": "tools/hcsn/analytic_target_20261229/RESULTS.json",
                "script_sha256": sha(Path(__file__)), "png_sha256": sha(args.output),
                "grid_rows": len(t), "positive_time_rows": int(positive_time.sum()), "rates": len(rates),
                "left_rows": {"baseline": int(old_mask.sum()), "analytic": int(new_mask.sum())},
                "zero_error_values_not_floored": True, "old_experiments_rerun": False,
                "baseline_reconstruction": "exp(-outer(saved_dates,saved_rates)) @ saved_baseline_weights",
                "compiled_predictions": "Unmodified saved predictions", "bound_role": "Ideal-real bound scale evaluation, separate from F64 sample residuals",
                "transfer_indices": indices, "all_weights_positive": True,
                "environment": {"python": platform.python_version(), "numpy": np.__version__, "matplotlib": matplotlib.__version__}}
    args.output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
