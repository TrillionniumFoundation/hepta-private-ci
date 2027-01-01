import argparse
import hashlib
import json
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


METHODS = {
    "empirical_joint": ("Paired empirical law", "#0072B2", "o"),
    "marginal_product": ("Product of empirical marginals", "#D55E00", "s"),
    "risk_neutral": ("Empirical risk-neutral rule", "#CC79A7", "^"),
}


def render(archive_path, output_directory):
    archive_bytes = archive_path.read_bytes()
    with zipfile.ZipFile(archive_path) as archive:
        summary = json.loads(archive.read("results_summary.json"))
        manifest = json.loads(archive.read("run_manifest.json"))
        config = json.loads(archive.read("config.json"))
    if config["smoke_run"]:
        raise ValueError("A smoke run cannot supply the scientific result figure")
    output_directory.mkdir(parents=True, exist_ok=False)
    sample_sizes = summary["sample_sizes"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    figure, axes = plt.subplots(1, 2, figsize=(12, 5))
    for method, (label, color, marker) in METHODS.items():
        records = [
            summary["results_by_sample_size"][str(sample_size)]["methods"][method]
            for sample_size in sample_sizes
        ]
        for axis, metric in zip(axes, ("root_ce", "root_regret")):
            means = [record[metric]["mean"] for record in records]
            lower = [record[metric]["mean_normal_mc_ci95"][0] for record in records]
            upper = [record[metric]["mean_normal_mc_ci95"][1] for record in records]
            axis.plot(sample_sizes, means, color=color, marker=marker, label=label, linewidth=2)
            axis.fill_between(sample_sizes, lower, upper, color=color, alpha=0.18)
    oracle = summary["oracle_root_ce"]
    stop_value = config["stop_value"]
    axes[0].axhline(oracle, color="#222222", linestyle="--", label="Known-law oracle")
    axes[0].axhline(stop_value, color="#777777", linestyle=":", label="Always STOP")
    axes[1].axhline(oracle - stop_value, color="#777777", linestyle=":", label="Always STOP")
    axes[0].set_ylabel("Mean root CE across training seeds (higher is better)")
    axes[1].set_ylabel("Mean root regret to oracle (lower is better)")
    axes[1].set_yscale("log")
    for axis in axes:
        axis.set_xscale("log", base=2)
        axis.set_xticks(sample_sizes, [str(value) for value in sample_sizes])
        axis.set_xlabel("Training samples per context")
        axis.grid(True, alpha=0.2)
        axis.spines[["top", "right"]].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(
        handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.055),
        ncol=3, fontsize=9, frameon=False,
    )
    figure.suptitle("Preserving paired outcomes improves one-stage risk-sensitive control", fontsize=14)
    figure.text(
        0.5, 0.92,
        f"{summary['context_count']} fixed contexts; {summary['replications']:,} training seeds; exact known-law evaluation",
        ha="center", fontsize=10,
    )
    figure.text(
        0.5, 0.02,
        "Shading: approximate 95% Monte Carlo intervals for seed means. Synthetic control; no real multimodal training.",
        ha="center", fontsize=9,
    )
    figure.tight_layout(rect=(0, 0.16, 1, 0.9))
    figure.savefig(output_directory / "joint_law_control.png", dpi=180)
    figure.savefig(output_directory / "joint_law_control.pdf")
    plt.close(figure)
    receipt = {
        "schema": "hepta.ndu.joint-law-figure.v1",
        "input_archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
        "experiment_source_sha256": manifest["source_sha256"],
        "figure_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "matplotlib_version": matplotlib.__version__,
        "root_metric": "arithmetic mean of per-training-seed root CE, not mean conditional CE",
        "scope": "derivative visualization of the retained synthetic experiment",
    }
    (output_directory / "figure_manifest.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt))


def main():
    parser = argparse.ArgumentParser(description="Render retained joint-law control results")
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    arguments = parser.parse_args()
    render(arguments.archive, arguments.output_dir)


if __name__ == "__main__":
    main()
