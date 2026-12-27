"""Plot retained renewal observations; perform no new experiment."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    destination = parser.parse_args().output_dir
    destination.mkdir(parents=True, exist_ok=True)
    paths = [ROOT / f"renewal_validation/run_v{i}.json" for i in (1, 2, 3)]
    runs = [json.loads(p.read_text()) for p in paths]
    rows = [{c["case"]["name"]: c for c in run["cases"]} for run in runs]
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "svg.fonttype": "none",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2))
    hump = rows[2]["hump"]["grids"][-1]["result"]
    ax = axes[0]
    ax.plot(
        hump["times"],
        hump["event_intensity"],
        color="#2463a6",
        lw=2,
        label="All event generations",
    )
    ax.plot(
        hump["times"],
        hump["initial_first_hit_density"],
        color="#d08332",
        lw=1.7,
        ls="--",
        label="First event only",
    )
    ax.set(
        title="A  Continuous expected event intensity",
        xlabel="Calendar time",
        ylabel="Expected events per unit time",
        xlim=(0, 1.6),
    )
    ax.legend(frameon=False, fontsize=9)
    ax.text(
        0.98,
        0.68,
        f"Hump boundary: E[N] = {hump['mean_count']:.4f}",
        ha="right",
        transform=ax.transAxes,
    )
    ax = axes[1]
    labels = [
        "Neutral drift",
        "Toward boundary",
        "Away from boundary",
        "Hump",
        "Alternating",
    ]
    palette = ["#2463a6", "#d08332", "#3b8c6e", "#aa4371", "#7162ac"]
    for name, label, color in zip(rows[0], labels, palette, strict=True):
        resolutions = [256, 512]
        changes = [rows[i][name]["errors"]["time_mean_absolute"] for i in (0, 1)]
        if name == "hump":
            resolutions.append(1024)
            changes.append(rows[2][name]["errors"]["time_mean_absolute"])
        ax.plot(resolutions, changes, marker="o", color=color, label=label, lw=1.5)
    ax.axhline(2e-4, color="#555555", ls="--", lw=1, label="Frozen threshold: 0.0002")
    ax.set(
        xscale="log",
        yscale="log",
        title="B  Retained time-refinement checks",
        xlabel="Finer time-grid interval count",
        ylabel="Change in expected count",
        xticks=[256, 512, 1024],
    )
    ax.set_xticklabels(["256", "512", "1024"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper right")
    for ax in axes:
        ax.grid(axis="y", alpha=0.18)
        ax.set_axisbelow(True)
    fig.suptitle("Renewal with reset and refractory delay", fontsize=17, y=0.98)
    fig.text(
        0.5,
        0.91,
        "Five deterministic boundary paths | 37 retained grid computations | 327,680 unique event samples",
        ha="center",
        fontsize=10,
    )
    fig.text(
        0.05,
        0.052,
        "A: density of all event generations versus first events. B: failed checks retained; only the remaining hump case needs 1024 intervals.",
        fontsize=9,
    )
    fig.text(
        0.05,
        0.018,
        "Grid changes are numerical diagnostics, not proved continuous-integral error bounds. Plot uses saved data only.",
        fontsize=9,
    )
    fig.tight_layout(rect=(0.02, 0.09, 0.99, 0.89), w_pad=2.5)
    stem = "HCSN_Renewal_Qualification_20261218"
    for suffix in (".png", ".svg"):
        fig.savefig(destination / (stem + suffix), dpi=180, facecolor="white")
    plt.close(fig)
    provenance = {
        "source_files": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths
        },
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "new_experiments": 0,
        "files": [stem + ".png", stem + ".svg"],
    }
    (destination / "HCSN_Renewal_Figure_Provenance_20261218.json").write_text(
        json.dumps(provenance, indent=2) + "\n"
    )
    print(json.dumps(provenance))


if __name__ == "__main__":
    main()
