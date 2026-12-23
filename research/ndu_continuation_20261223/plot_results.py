"""Plot retained confirmation and post-hoc static diagnostics without refitting."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PROTOCOL_SHA = "d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611"
ARCHIVE_SHA = "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264"
SEEDS = ("1103", "2207", "3301")
TEAL, BLUE, GRAY, ORANGE = "#117A65", "#285A8C", "#768392", "#C57A26"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.labelsize": 10.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#B4BDC5", "axes.labelcolor": "#273444",
        "xtick.color": "#465463", "ytick.color": "#465463",
        "grid.color": "#E4E9ED", "grid.linewidth": 0.7,
        "figure.facecolor": "white", "savefig.facecolor": "white",
        "svg.fonttype": "none", "svg.hashsalt": "hepta-ndu-confirmation-20261223"})


def save_figure(figure, directory, stem):
    paths = []
    for extension in ("png", "svg"):
        path = directory / f"{stem}.{extension}"
        if path.exists():
            raise FileExistsError(path)
        metadata = {"Creator": "hepta plot_results.py", "Date": None} if extension == "svg" else None
        figure.savefig(path, dpi=220, metadata=metadata)
        if extension == "svg":
            path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
        paths.append(path)
    plt.close(figure)
    return paths


def confirmation_figure(result):
    expected = [result["seeds"][seed]["exact_paired_difference"]["utility"] for seed in SEEDS]
    realized = [result["seeds"][seed]["actual_paired_difference"]["utility"] for seed in SEEDS]
    expected.append(result["primary_mean_gap"])
    realized.append(float(np.mean(realized)))
    fig, (left, right) = plt.subplots(1, 2, figsize=(13.2, 6.0))
    fig.subplots_adjust(left=0.13, right=0.975, top=0.77, bottom=0.23, wspace=0.35)
    fig.suptitle("Official Optdigits confirmation: frozen V2 policy versus static T", x=0.05, y=0.97,
                 ha="left", fontsize=16, fontweight="bold", color="#203044")
    fig.text(0.05, 0.91, "3,823 previously unused images  |  3 fixed generators  |  no policy refit or route reselection",
             color="#536171", fontsize=11)
    y = np.arange(4)
    left.axvline(0, color="#6D7987", linewidth=1)
    left.axhline(2.5, color="#DCE2E7", linewidth=0.8)
    left.scatter(np.array(expected) * 1000, y - 0.13, s=62, color=TEAL,
                 label="Finite-law expectation", zorder=3)
    left.scatter(np.array(realized) * 1000, y + 0.13, s=57, marker="D", color=ORANGE,
                 label="One realized draw per input / model", zorder=3)
    lo, hi = result["paired_image_bootstrap_95"]
    left.errorbar(expected[-1] * 1000, 3 - 0.13,
                  xerr=[[1000 * (expected[-1] - lo)], [1000 * (hi - expected[-1])]],
                  fmt="none", color=TEAL, capsize=4, linewidth=1.7, zorder=2)
    for values, offset, color in ((expected, -0.13, TEAL), (realized, 0.13, ORANGE)):
        for i, value in enumerate(values):
            anchor = hi if i == 3 and values is expected else value
            left.annotate(f"{1000 * value:+.2f}", (1000 * anchor, i + offset),
                          xytext=(7, 0), textcoords="offset points", va="center", fontsize=9, color=color)
    left.set(yticks=y, yticklabels=["Seed 1103", "Seed 2207", "Seed 3301", "Mean of fixed models"],
             xlim=(-0.7, 12.0), ylim=(3.55, -0.6), xlabel="Utility gain over T  (units × 10⁻³)")
    left.set_title("A   Expected and realized effects", loc="left", pad=42)
    left.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.01), frameon=False, fontsize=9)
    left.grid(axis="x")
    differences = [result["seeds"][seed]["exact_paired_difference"] for seed in SEEDS]
    differences.append(result["mean_exact_differences"])
    colors, labels = [BLUE, ORANGE, GRAY, TEAL], ["1103", "2207", "3301", "Mean"]
    right.axvline(0, color="#A9B2BC", linewidth=1)
    right.axhline(0, color="#A9B2BC", linewidth=1)
    right.axvspan(-430, 0, color=TEAL, alpha=0.04)
    for i, (d, color, label) in enumerate(zip(differences, colors, labels)):
        right.scatter(d["macs"], d["quality"] * 1000, s=85 if i == 3 else 62,
                      color=color, marker="s" if i == 3 else "o", zorder=3)
        right.annotate(label, (d["macs"], d["quality"] * 1000), xytext=(8, 4),
                       textcoords="offset points", fontsize=10, color=color)
    right.set(xlim=(-430, 150), ylim=(-0.8, 10.5), xlabel="Change in expected registered dense MACs",
              ylabel="Change in expected joint quality  (× 10⁻³)")
    right.set_title("B   Quality and registered computation", loc="left", pad=42)
    right.text(0.02, 0.98, "Upper left: higher quality and fewer registered MACs",
               transform=right.transAxes, va="top", color="#536171", fontsize=9)
    right.grid()
    fig.text(0.05, 0.11, f"Mean expected gain: {expected[-1]:+.9f}; 95% image-row bootstrap: [{lo:.9f}, {hi:.9f}].",
             fontsize=10, color="#273444")
    fig.text(0.05, 0.065, "The interval is only for the pooled expectation; no per-seed or realized-sample CI is shown. "
             "It is not a writer-cluster or new-benchmark interval.", fontsize=9, color="#667382")
    fig.text(0.05, 0.025, "Registered MACs are not wall time or full cost. Seed 2207 uses more MACs; other modalities and model retraining remain outside this result.",
             fontsize=9, color="#667382")
    return fig


def static_figure(diagnostic):
    names = ["STOP", "T", "TI", "I", "IT", "Frozen dynamic"]
    values = [diagnostic["mean_static_routes"][name] for name in names[:-1]] + [diagnostic["mean_frozen_dynamic"]]
    colors = [GRAY, BLUE, GRAY, GRAY, GRAY, TEAL]
    fig, (left, right) = plt.subplots(1, 2, figsize=(13.2, 6.0))
    fig.subplots_adjust(left=0.13, right=0.975, top=0.77, bottom=0.22, wspace=0.34)
    fig.suptitle("Post-hoc stronger static comparison: all five fixed routes", x=0.05, y=0.97,
                 ha="left", fontsize=16, fontweight="bold", color="#203044")
    fig.text(0.05, 0.91, "All 3,823 confirmation rows and three frozen models  |  λ = 0.000005 per registered MAC",
             color="#536171", fontsize=11)
    baseline = diagnostic["mean_static_routes"]["T"]["utility"]
    left.axvline(baseline, color=BLUE, linestyle="--", linewidth=1, alpha=0.6)
    for i, (record, color) in enumerate(zip(values, colors)):
        left.scatter(record["utility"], i, color=color, s=75, marker="s" if i == 5 else "o", zorder=3)
        left.annotate(f"{record['utility']:.6f}", (record["utility"], i),
                      xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color=color)
    left.set(yticks=np.arange(len(names)), yticklabels=names, ylim=(5.65, -0.7), xlim=(0.45, 0.628),
             xlabel="Expected utility on the fixed confirmation population")
    best = diagnostic["posthoc_common_static_argmax"]
    left.set_title(f"A   {best} remains the best of five static routes", loc="left", pad=18)
    left.grid(axis="x")
    macs = np.linspace(5200, 14700, 100)
    right.plot(macs, baseline + diagnostic["fee_per_registered_mac"] * macs,
               color=BLUE, alpha=0.55, linestyle="--", label="Same utility as T at the registered price")
    offsets = [(8, 3), (8, -15), (8, 8), (8, 3), (8, -14), (-15, 11)]
    for name, record, color, offset in zip(names, values, colors, offsets):
        right.scatter(record["macs"], record["quality"], color=color, s=75,
                      marker="s" if name == "Frozen dynamic" else "o", zorder=3)
        right.annotate(name, (record["macs"], record["quality"]), xytext=offset,
                       textcoords="offset points", fontsize=9, color=color)
    right.set(xlim=(5200, 15000), ylim=(0.497, 0.665), xlabel="Expected registered dense MACs",
              ylabel="Expected joint quality")
    right.set_title("B   Quality / registered-MAC trade-off", loc="left", pad=18)
    right.legend(loc="lower right", frameon=False, fontsize=8.5)
    right.grid()
    fig.text(0.05, 0.11, "This is a retrospective target-scored diagnostic, not a new primary endpoint or policy selection. The registered policy and confidence interval are unchanged.",
             fontsize=9.5, color="#273444")
    fig.text(0.05, 0.065, "Higher mean quality and lower mean MACs versus T imply a fixed-pair linear-cost comparison only. They do not establish full-cost or all-policy optimality.",
             fontsize=9, color="#667382")
    fig.text(0.05, 0.025, "All five fixed-route means are preserved; no target-informed per-input oracle is used. Pixel-error and accuracy values are retained in the accompanying JSON.",
             fontsize=9, color="#667382")
    return fig


def run(archive_path, posthoc, output):
    archive_path, posthoc, output = map(Path, (archive_path, posthoc, output))
    if digest(archive_path) != ARCHIVE_SHA:
        raise ValueError("The retained confirmation archive identity differs")
    with zipfile.ZipFile(archive_path) as archive:
        raw_results = archive.read("results.json")
    results_sha = hashlib.sha256(raw_results).hexdigest()
    r, d = json.loads(raw_results), json.loads(posthoc.read_text())
    if (r["protocol_sha256"] != PROTOCOL_SHA or d["archive_sha256"] != ARCHIVE_SHA
            or results_sha != d["registered_primary_unchanged"]["results_sha256"]
            or r["all_row_count"] != 3823 or tuple(sorted(r["seeds"])) != SEEDS):
        raise ValueError("Plot input identities or population differ")
    if abs(np.mean([r["seeds"][s]["exact_paired_difference"]["utility"] for s in SEEDS]) - r["primary_mean_gap"]) > 1e-12:
        raise ValueError("The plotted fixed-seed mean differs from the retained primary")
    output.mkdir(parents=True, exist_ok=True)
    style()
    paths = save_figure(confirmation_figure(r), output, "confirmation_effects")
    paths += save_figure(static_figure(d), output, "posthoc_static_comparison")
    manifest = {"schema": "hepta.ndu.confirmation.figures.v1", "results_sha256": results_sha,
        "archive_sha256": ARCHIVE_SHA,
        "posthoc_sha256": digest(posthoc), "script_sha256": digest(__file__),
        "matplotlib": matplotlib.__version__, "numpy": np.__version__,
        "figures": {p.name: {"bytes": p.stat().st_size, "sha256": digest(p)} for p in paths},
        "changes_to_primary_analysis": False, "synthetic_confidence_intervals_added": False,
        "scope": "Retained fixed-population confirmation and separate post-hoc all-static means. Review status is reported by the independent scientific verification receipt, not inferred from these plots."}
    with (output / "plots.json").open("x", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--posthoc", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.archive, args.posthoc, args.output_dir), sort_keys=True))
