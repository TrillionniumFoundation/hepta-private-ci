"""Render frozen RESULT.json only; no model, inference, RNG, or re-scoring."""
from pathlib import Path
import argparse
import hashlib
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--result", type=Path, required=True, help="Original SHA-pinned RESULT.json")
parser.add_argument("--output", type=Path, default=ROOT / "figures")
args = parser.parse_args()
SOURCE = args.result
EXPECTED = "c5e1a085ba670d17f1ee243f128d7898973d94c429b985647a9531704189add0"
raw = SOURCE.read_bytes()
assert hashlib.sha256(raw).hexdigest() == EXPECTED
data = json.loads(raw)
OUT = args.output
OUT.mkdir(parents=True, exist_ok=True)
methods = ("rho_0", "rho_1_128", "prior_edit", "continuous_uniform_prior", "last_observation", "oracle")
labels = ("Rho 0", "Rho 1/128", "Prior edit (24 words)", "Continuous prior", "Hard last", "Known-law oracle")
colors = ("#a0aab8", "#5e7c9d", "#d9862c", "#278a88", "#7d6aa8", "#303c4d")
families = (("markov_iid", "Flip probability h = 1/8"), ("markov_high_hazard", "Flip probability h = 1/4"))
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(2, 3, figsize=(15.5, 8.8))
metrics = (("latent_nll", "Latent NLL (lower is better)", .65), ("latent_brier", "Latent Brier (lower is better)", .26), ("latent_accuracy", "All-time accuracy (higher is better)", 1.0))
for row, (family, family_title) in enumerate(families):
    summary = data["families"][family]
    assert summary["independent_seed_pairs"] == 16 and summary["flows"] == 32
    for col, (metric, title, xmax) in enumerate(metrics):
        ax = axes[row, col]
        for pos, (method, color) in enumerate(zip(methods, colors)):
            value = summary["means"][method][metric]
            if value is None:
                assert metric == "latent_nll" and method == "last_observation"
                ax.text(.80*xmax, pos, r"$+\infty$ (zero-probability errors)", ha="center", va="center", fontsize=8.3, color=color)
            else:
                ax.barh(pos, value, color=color, height=.63)
                text = f"{value:.6f}" if metric != "latent_accuracy" else f"{100*value:.3f}%"
                ax.text(min(value+.012*xmax, .90*xmax), pos, text, ha="left", va="center", fontsize=9)
        ax.set_yticks(range(len(methods)), labels)
        ax.invert_yaxis()
        ax.set_xlim(0, xmax)
        ax.grid(axis="x", alpha=.18)
        ax.set_axisbelow(True)
        ax.set_title(f"{family_title}\n{title}", fontsize=11)
fig.suptitle("Six frozen Belief actors: saved results from two fixed synthetic laws", fontsize=16, y=.985)
fig.text(.5, .020, "16 independent mirrored seed pairs per law; 64 observations per flow. Emission accuracy p = 4/5.\nDescriptive frozen summaries; no confidence intervals, market data, fitting, or production adoption. 'markov_iid' is an inherited identifier, not an IID-observation claim.", ha="center", fontsize=9)
fig.tight_layout(rect=(0, .075, 1, .95))
for ext in ("png", "svg", "pdf"):
    fig.savefig(OUT/f"six_actor_quality.{ext}", dpi=180, bbox_inches="tight")
plt.close(fig)

fig, axes = plt.subplots(2, 1, figsize=(10, 7.4), sharex=True, sharey=True)
for ax, (family, title) in zip(axes, families):
    summary = data["families"][family]
    pairs = summary["pairs"]
    assert [p["pair"] for p in pairs] == list(range(16))
    # Copy prespecified paired differences, without recomputing model or stream metrics.
    y = [p["continuous_minus_fixed_comparator"]["rho_1_128"]["latent_nll"] for p in pairs]
    mean = summary["primary_mean_continuous_minus_rho_1_128_latent_nll"]
    ax.axhline(0, color="#4b5563", lw=1)
    ax.axhline(mean, color="#278a88", lw=1.6, ls="--", label=f"Original saved mean = {mean:+.6f}")
    ax.scatter(range(16), y, color="#278a88", s=42, zorder=3)
    ax.set_title(title)
    ax.set_ylabel("Continuous minus rho 1/128\nlatent NLL")
    ax.grid(alpha=.18)
    ax.legend(loc="best", frameon=False)
axes[-1].set_xticks(range(16))
axes[-1].set_xlabel("Independent seed-pair index (each point averages its sign mirrors)")
fig.suptitle("Prespecified primary comparison: all 16 saved paired differences per law", fontsize=13)
fig.text(.5, .012, "Negative values favor the continuous actor. Display only; no new samples, confidence intervals, or significance claims.", ha="center", fontsize=9)
fig.tight_layout(rect=(0, .035, 1, .95))
for ext in ("png", "svg", "pdf"):
    fig.savefig(OUT/f"primary_pair_differences.{ext}", dpi=180, bbox_inches="tight")
plt.close(fig)
outputs = [{"path":p.name,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(OUT.iterdir()) if p.is_file() and p.name != "FIGURE_MANIFEST.json"]
manifest = {"schema":"hepta.continuous-prior.saved-summary-figures.v1", "source_result_sha256":EXPECTED, "scope":"Render original saved summary values and original paired differences; no model, metric stream, DP, oracle, RNG, fitting, or inference rerun", "independent_pairs_per_law":16, "confidence_intervals":False, "significance_claims":False, "matplotlib_version":matplotlib.__version__, "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "files":outputs}
(OUT/"FIGURE_MANIFEST.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
print(json.dumps(manifest,ensure_ascii=False))
