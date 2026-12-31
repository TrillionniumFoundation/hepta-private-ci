"""Plot retained comparison JSON only; no graph, solver, or experiment imports."""
from pathlib import Path
import hashlib
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "local_method_comparison.json"
OUTPUT = HERE / "PFT_HCSN_Matched_Comparison_20261231.png"
PROVENANCE = HERE / "PFT_HCSN_Matched_Comparison_20261231.provenance.json"


def identity(path):
    data = path.read_bytes()
    return {"filename": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    if OUTPUT.exists() or PROVENANCE.exists():
        raise FileExistsError("Create-only figure and provenance outputs")
    record = json.loads(SOURCE.read_text())
    assert record["schema"] == "hepta.hcsn.local-matched-comparison.v1"
    assert record["same_target"] == "clean_d2"
    names = ["asynchronous_local_recheck", "synchronous_fixed_A", "structured_candidate"]
    index = {row["method"]: row for row in record["methods"]}
    rows = [index[name] for name in names]
    labels = ["Asynchronous\nlocal recheck", "Synchronous\nfixed A", "Structured\ncandidate"]
    colors = ["#71839C", "#187D68", "#BC6A2A"]
    metrics = [("child_cpu_seconds", "Complete child CPU", "seconds"),
               ("child_wall_seconds", "Complete child wall", "seconds"),
               ("strict_point_calls", "Strict point evaluations", "complete calls")]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.titlesize": 12, "axes.labelsize": 10,
                         "xtick.labelsize": 9, "ytick.labelsize": 11})
    fig = plt.figure(figsize=(14, 7), facecolor="#F7F9FC")
    fig.text(0.055, 0.945, "HCSN clean_d2: matched local comparison",
             fontsize=21, weight="bold", color="#172337")
    fig.text(0.055, 0.897,
             "One run per method  |  radius 10^-5  |  grid 2^-48  |  q = 0.3  |  root-distance limit 10^-10",
             fontsize=11, color="#48586E")
    setup = record["q_setup"]
    fig.text(0.055, 0.842,
             f"Shared q setup, measured separately: CPU {setup['child_cpu_seconds']:.6f} s"
             f"  |  wall {setup['child_wall_seconds']:.6f} s.  Excluded from the bars below.",
             fontsize=11, color="#34465F")
    grid = fig.add_gridspec(1, 3, left=0.17, right=0.975, bottom=0.32, top=0.77, wspace=0.28)
    for column, (key, title, unit) in enumerate(metrics):
        ax = fig.add_subplot(grid[0, column], facecolor="#F7F9FC")
        values = [row[key] for row in rows]
        largest = max(values)
        ax.barh(range(3), values, color=colors, height=0.46, zorder=3)
        ax.set_yticks(range(3), labels if column == 0 else ["", "", ""])
        ax.invert_yaxis()
        ax.set_xlim(0, largest * 1.34)
        ax.set_title(title, loc="left", pad=14, color="#172337", weight="bold")
        ax.set_xlabel(unit, color="#48586E", labelpad=10)
        ax.grid(axis="x", color="#DDE3EC", linewidth=0.8, zorder=0)
        ax.tick_params(axis="y", length=0, pad=12)
        ax.tick_params(axis="x", length=0, colors="#657187")
        for spine in ax.spines.values():
            spine.set_visible(False)
        for position, value in enumerate(values):
            label = str(value) if key == "strict_point_calls" else f"{value:.6f}"
            ax.text(value + largest * 0.026, position, label, va="center",
                    fontsize=10.2, color="#172337", weight="bold")
    box = FancyBboxPatch((0.048, 0.052), 0.925, 0.192,
                         boxstyle="round,pad=0.008,rounding_size=0.012",
                         facecolor="#EAF0F6", edgecolor="none", transform=fig.transFigure)
    fig.add_artist(box)
    fig.text(0.065, 0.211,
             "Synchronous fixed A had the lowest measured CPU in this one local comparison.",
             fontsize=12, color="#172337", weight="bold")
    fig.text(0.065, 0.174,
             "Asynchronous: center + 26 updates + 2 diagnostics. The other methods reuse the shared setup's center.",
             fontsize=10, color="#34465F")
    fig.text(0.065, 0.139,
             "Structured: 616 scalar CDF calls in addition to its strict call. Its G/R root is at the original center;",
             fontsize=10, color="#34465F")
    fig.text(0.065, 0.107,
             "no nontrivial G Newton update was exercised. One physical worker; no cross-hardware speed ratio.",
             fontsize=10, color="#34465F")
    fig.text(0.065, 0.072, "Source: local_method_comparison.json. No new numerical experiment was run for this figure.",
             fontsize=9, color="#5B6B80")
    fig.savefig(OUTPUT, dpi=180, facecolor=fig.get_facecolor(),
                metadata={"Title": "HCSN clean_d2 matched local comparison",
                          "Description": "Retained one-run-per-method observations; shared q setup timed separately."})
    plt.close(fig)
    report = {"schema": "hepta.hcsn.matched-comparison-figure.v1", "source": identity(SOURCE),
              "plot_script": identity(Path(__file__)), "figure": identity(OUTPUT),
              "matplotlib_version": matplotlib.__version__, "new_graph_calls": 0,
              "new_solver_calls": 0, "new_scientific_experiments": 0,
              "shared_q_setup": setup,
              "plotted_rows": [{"method": row["method"], **{key: row[key] for key, _, _ in metrics}} for row in rows],
              "scope": "Visualization of existing local receipts, one retained execution per method."}
    PROVENANCE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"figure": report["figure"], "script": report["plot_script"],
                      "source": report["source"], "provenance": identity(PROVENANCE)}, indent=2))


if __name__ == "__main__":
    main()
