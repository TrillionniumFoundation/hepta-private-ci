"""Plot retained, predeclared numerical pressure results without rerunning fits."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mpmath as mp
import numpy as np

ROOT = Path(__file__).resolve().parent
mp.mp.dps = 80
record = json.loads((ROOT / "hx_price_gradient_v4_results.json").read_text())
rows = [r for r in record["rows"] if r["roster"] == "original_v3_84" and r["stress"]]
assert len(rows) == 18
margins = sorted(set(r["baseline_margin"] for r in rows))
series = {key: [] for key in ("v3_price", "v4_price", "v3_gradient", "v4_gradient")}
for margin in margins:
    group = [r for r in rows if r["baseline_margin"] == margin]
    assert len(group) == 6
    series["v3_price"].append(max(float(abs(mp.mpf(r["v3"]["price"]) - mp.mpf(r["reference_price_80digits"]))
                                            / abs(mp.mpf(r["reference_price_80digits"]))) for r in group))
    series["v4_price"].append(max(r["errors"]["price"]["relative"] for r in group))
    for version in ("v3", "v4"):
        series[version + "_gradient"].append(max(d[version + "_error"]["relative"]
            for r in group for d in r["derivatives"] if d[version + "_error"]["relative"] is not None))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                     "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.4), sharey=True)
for ax, metric, title in zip(axes, ("price", "gradient"), ("Equity price", "Nine financial parameter derivatives")):
    for version, color, label in (("v3", "#B45309", "v3: binary64 boundary geometry"),
                                   ("v4", "#087E8B", "v4: consistent high-precision geometry")):
        ax.loglog(margins, series[version + "_" + metric], marker="o", color=color,
                  linewidth=2.2, markersize=6, label=label)
    ax.set_title(title, loc="left", fontweight="bold", pad=10)
    ax.set_xlabel("Baseline log safety margin")
    ax.set_xticks(margins)
    ax.set_ylim(1e-16, 4)
    ax.grid(axis="y", alpha=.22, linewidth=.6)
    ax.tick_params(axis="both", which="minor", bottom=False)
axes[0].set_ylabel("Maximum relative error")
axes[0].legend(loc="center right", fontsize=8.8, frameon=False)
fig.suptitle("Fixed physical input: precision close to the default boundary",
             x=.065, ha="left", fontsize=16, fontweight="bold", y=.98)
fig.text(.065, .03,
    "All 18 original pressure cases retained. Maxima over six fixed parameter pairs; 80-digit exact-binary oracle.\n"
    "Includes an inadmissible smooth-fit diagnostic pair. This measures numerical error, not model validity or training speed.",
    fontsize=9, color="#4B5563")
fig.subplots_adjust(left=.085, right=.98, bottom=.23, top=.82, wspace=.12)
fig.savefig(ROOT / "HCSN_Boundary_Precision_20261209.png", dpi=190)
fig.savefig(ROOT / "HCSN_Boundary_Precision_20261209.svg")
(ROOT / "HCSN_Boundary_Precision_20261209.data.json").write_text(json.dumps(
    {"baseline_margins": margins, "series": series, "cases": 18,
     "source": "hx_price_gradient_v4_results.json"}, indent=2) + "\n")
print(json.dumps({"margins": margins, "series": series}))
