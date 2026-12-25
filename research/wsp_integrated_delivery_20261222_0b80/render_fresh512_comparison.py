"""Render sealed statistics only; performs no model, DP, sampling, or new tests."""
from pathlib import Path
from fractions import Fraction
import csv
import hashlib
import json
import os

os.environ.setdefault("MPLCONFIGDIR", "/dev/shm/wsp0b80_matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "b49_fresh_confirmation_feasibility_v1/confirmation_execution_v1/recovered/statistics/STATISTICS.json"
EXPECTED = "d4ddfd591955179b1bb8002f9d88464ae9cdd1aba1e970ebe2855e04d5b231b6"
raw = SOURCE.read_bytes()
if len(raw) != 655708 or hashlib.sha256(raw).hexdigest() != EXPECTED:
    raise RuntimeError("Saved statistics identity changed")
data = json.loads(raw)
rows = {(c["group"], c["law"], c["baseline"]): c
        for c in data["contrasts"] if c["family"] == "primary"}
groups = ["all", "iid", "ood"]
labels = ["All (512)", "IID domain (256)", "OOD domain (256)"]
laws = [("learned", "Learned law", "#086F83", -0.12),
        ("independent", "Independent law", "#CE6B25", 0.12)]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "svg.fonttype": "none"})
fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.5))
specs = [
    (axes[0, 0], "parent", "mean", "A  Mean reward vs parent", "Reward difference (×10⁻³); larger is better", True),
    (axes[0, 1], "parent", "pooled_cvar", "B  Pooled tail loss vs parent", "5% tail-loss CVaR difference (×10⁻³); smaller is better", False),
    (axes[1, 0], "gradient_original", "mean", "C  Mean reward vs fixed gradient", "Reward difference (×10⁻³); larger is better", True),
    (axes[1, 1], "parent", "root_brier", "D  Root Brier score vs parent", "Brier difference (×10⁻³); smaller is better", True),
]
for ax, baseline, key, title, xlabel, interval in specs:
    for law, label, color, dy in laws:
        xs, los, his = [], [], []
        for group in groups:
            c = rows[(group, law, baseline)]
            if key == "pooled_cvar":
                bounds = c["pooled_distribution"]["cvar95_delta_interval"]
                value = float(Fraction(bounds[0]))
                lo = hi = value
            else:
                d = c["scalar"][key]["approximate_descriptive"]
                value = d["mean"]
                lo, hi = d["interval_1_96"]
            xs.append(value * 1000)
            los.append((value - lo) * 1000)
            his.append((hi - value) * 1000)
        ys = [i + dy for i in range(3)]
        ax.errorbar(xs, ys, xerr=[los, his] if interval else None,
                    fmt="o", color=color, ecolor=color, markersize=6,
                    elinewidth=1.6, capsize=3, label=label)
    ax.axvline(0, color="#475569", linewidth=1, linestyle="--", zorder=0)
    ax.set_yticks(range(3), labels)
    ax.set_ylim(2.45, -0.5)
    ax.set_title(title, loc="left", pad=12)
    ax.set_xlabel(xlabel, fontsize=9)
    ax.grid(axis="x", color="#DDE3E8", linewidth=0.6)
handles, legend_labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, legend_labels, frameon=False, loc="upper left", bbox_to_anchor=(0.07, 0.925), ncol=2, fontsize=9)
fig.suptitle("B49 exact weight edit: fresh-world gains and risk regressions", fontsize=17, x=0.07, ha="left", y=0.985)
fig.text(0.07, 0.943, "Five frozen arms • 512 new registered worlds • two fixed laws • 1,185,515 complete Actor forwards",
         fontsize=10, color="#475569")
fig.subplots_adjust(left=0.13, right=0.98, top=0.84, bottom=0.23, wspace=0.36, hspace=0.55)
fig.text(0.07, 0.077,
         "A/C/D: saved mean ± 1.96 sample SE; descriptive, unadjusted, without simultaneous coverage.\n"
         "B: pooled root-distribution CVaR; points are finite-sample arithmetic, not population intervals.\n"
         "Both gradient arms share the displayed policy metrics. Brier is evaluated under the fixed analytic laws.",
         fontsize=9, color="#475569", linespacing=1.5)
fig.text(0.07, 0.027, "Source: sealed STATISTICS.json • SHA256 d4ddfd59…31b6 • original event 1a29f129b97-d253-c263",
         fontsize=8, color="#64748B")
for extension in ("png", "svg"):
    target = ROOT / f"B49_Fresh512_Comparison.{extension}"
    fig.savefig(target, dpi=180, facecolor="white", metadata={"Date": None} if extension == "svg" else {})
plt.close(fig)

table = ROOT / "B49_Fresh512_Primary_Comparisons.csv"
with table.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["group", "law", "baseline", "mean_delta", "mean_descriptive_low", "mean_descriptive_high",
                "pooled_CVaR_delta_lower", "pooled_CVaR_delta_upper", "brier_delta", "positive_worlds", "negative_worlds", "equal_worlds"])
    for (group, law, baseline), c in rows.items():
        m = c["scalar"]["mean"]
        w.writerow([group, law, baseline, m["approximate_descriptive"]["mean"],
                    *m["approximate_descriptive"]["interval_1_96"],
                    *c["pooled_distribution"]["cvar95_delta_interval"],
                    c["scalar"]["root_brier"]["approximate_descriptive"]["mean"],
                    m["positive_count"], m["negative_count"], m["equal_count"]])
outputs = []
for name in ["B49_Fresh512_Comparison.png", "B49_Fresh512_Comparison.svg", table.name, Path(__file__).name]:
    p = ROOT / name
    b = p.read_bytes()
    outputs.append({"file": name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()})
receipt = {"schema": "wsp.fresh512.saved-statistics-render.v1", "source_bytes": len(raw),
           "source_sha256": EXPECTED, "original_event": "1a29f129b97-d253-c263",
           "new_scientific_evaluations": 0, "new_tests_or_statistics": 0,
           "intervals": "original saved descriptive mean plus/minus 1.96 SE",
           "primary_rows": len(rows), "outputs": outputs}
(ROOT / "B49_Fresh512_Figure_Receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt))
