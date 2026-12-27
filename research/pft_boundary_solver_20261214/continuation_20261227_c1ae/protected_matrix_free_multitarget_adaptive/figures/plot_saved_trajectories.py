"""Render SHA-bound saved results; no model or numerical re-evaluation."""
from pathlib import Path
import hashlib
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SOURCES = {
    "fixed": ("protected_matrix_free_multitarget/execution_v1/outputs/RESULTS.json", "a4e513e291affc6a8b7bad74dbb9e195900ad0754a717ea40574c36cfb7760b7"),
    "adaptive": ("protected_matrix_free_multitarget_adaptive/execution_v1/outputs/RESULTS.json", "c55bddc9fc6541dd8d8e69b5a9dd846e15ffafaeaa3e3c9ddd27a9a9f0af1c52"),
}


def main():
    loaded = {}
    for name, (rel, digest) in SOURCES.items():
        data = (ROOT / rel).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Saved source identity mismatch: {name}")
        loaded[name] = json.loads(data)
    fixed, adaptive = (loaded[x]["cases"][0] for x in ("fixed", "adaptive"))
    assert fixed["solver"]["status"] == "BUDGET_EXHAUSTED"
    assert adaptive["solver"]["status"] == "TARGET_MET"
    colors = {"fixed": "#B56A19", "adaptive": "#007E87"}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.labelcolor": "#25374A", "text.color": "#25374A",
        "xtick.color": "#536474", "ytick.color": "#536474",
        "svg.hashsalt": "pft-six-target-20261227-v1"})
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 6.9), gridspec_kw={"width_ratios": [1.45, 1]})
    fig.patch.set_facecolor("#F7F9FC")
    fig.subplots_adjust(top=.76, bottom=.25, left=.075, right=.97, wspace=.28)
    fig.text(.075, .93, "A strict endpoint reached with an unchanged protection contract", fontsize=20, weight="bold")
    fig.text(.075, .875, "Same exposed six-target tanh task  |  27 editable parameters  |  radius 0.25  |  20-step cap", fontsize=11.5, color="#536474")
    for key, label in (("fixed", "Fixed damping"), ("adaptive", "Residual-scaled damping")):
        hist = loaded[key]["cases"][0]["solver"]["history"]
        axes[0].semilogy([h["accepted_steps"] for h in hist], [h["target_residual_l2"] for h in hist], "o-", color=colors[key], linewidth=2.3, markersize=4.7, label=label, zorder=3)
        positive = [h for h in hist if h["protection_residual_l2"] > 0]
        axes[1].semilogy([h["accepted_steps"] for h in positive], [h["protection_residual_l2"] for h in positive], "o-", color=colors[key], linewidth=1.9, markersize=4.2)
    baseline = adaptive["audit"]["independent_fixed_U_irreducible_residual_l2"]
    axes[0].axhline(baseline, color="#768396", linestyle="--", linewidth=1.3)
    axes[0].text(7.2, baseline * .36, "Optimal fixed-U readout: 5.34e-3", fontsize=9.3, color="#657284")
    axes[0].axhline(2e-10, color="#263D58", linestyle=":", linewidth=1.5)
    axes[0].text(9.8, 4.5e-10, "Frozen target gate: 2e-10", fontsize=9.2)
    axes[0].annotate("4 steps: TARGET_MET\nindependent residual 2.79e-11", xy=(4, adaptive["solver"]["history"][-1]["target_residual_l2"]), xytext=(6.2, 6e-12), fontsize=9.4, color=colors["adaptive"], arrowprops={"arrowstyle": "-", "color": colors["adaptive"]})
    axes[0].annotate("20 steps: budget exhausted\nindependent residual 2.35e-8", xy=(20, fixed["solver"]["history"][-1]["target_residual_l2"]), xytext=(9.5, 8e-6), fontsize=9.4, color=colors["fixed"], arrowprops={"arrowstyle": "-", "color": colors["fixed"]})
    axes[0].set_ylim(2e-12, .15)
    axes[0].set_ylabel("Target residual L2 (native trajectory)")
    axes[0].legend(loc="upper right", frameon=False, fontsize=9.2)
    axes[1].axhline(2e-12, color="#263D58", linestyle=":", linewidth=1.5)
    axes[1].text(.8, 3.6e-12, "Frozen protection gate: 2e-12", fontsize=9.2)
    axes[1].set_ylim(1e-19, 1e-11)
    axes[1].set_ylabel("Protection residual L2 (accepted states)")
    axes[1].text(.04, .06, "Exact zeros omitted on log axis.\nAccepted states retain the original gate.", transform=axes[1].transAxes, fontsize=9.1, color="#536474")
    for ax, title in zip(axes, ("A. Actual endpoint progress", "B. Actual nonlinear protection")):
        ax.set_title(title, loc="left", fontsize=12, weight="bold", pad=15)
        ax.set_xlabel("Accepted steps")
        ax.set_xlim(-.5, 20.5)
        ax.set_xticks([0, 4, 8, 12, 16, 20])
        ax.grid(axis="y", color="#E4E9EF", linewidth=.7)
        ax.set_facecolor("white")
    fig.text(.075, .14, "Fixed / adaptive: 438 / 135 CG iterations; 14,877 / 4,429 classified oracle calls.\nChild launch-to-exit: 0.566 / 0.266 s; source/input staging: 0.062 / 13.728 s (reported separately).", fontsize=10.2, linespacing=1.7)
    fig.text(.075, .045, "One development task, two frozen algorithm versions. Original failure retained. No fresh LLM generalization or stable speedup claim.\nSource commits: fixed 44f8fa6e; adaptive 4614e257. Curves use saved native states; endpoint annotations use independent replay.", fontsize=9.2, color="#536474", linespacing=1.55)
    outputs = {}
    for ext in ("png", "svg"):
        p = OUT / f"Protected_Endpoint_Damping_20261227.{ext}"
        kwargs = {"dpi": 180} if ext == "png" else {"metadata": {"Date": None}}
        fig.savefig(p, facecolor=fig.get_facecolor(), **kwargs)
        b = p.read_bytes()
        outputs[p.name] = {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    plt.close(fig)
    manifest = {"schema": "hepta.pft.saved-six-target-figure.v1", "scope": "Render archived values only; zero model, derivative, solver or new data calls.", "sources": {k: {"path": v[0], "sha256": v[1]} for k, v in SOURCES.items()}, "outputs": outputs}
    (OUT / "FIGURE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
