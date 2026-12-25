"""Render predeclared panels from retained scores, without model calls."""
import argparse
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BUDGETS = [5791,5792,6080,7328,8992,9568,10720,11296,12064,13792,13920,14496,16992,18000]
SEEDS, FEE = [1103,2207,3301], 5e-6
POLICIES = ["raw_confidence", "pre_confidence", "original"]
COLORS = ["#d97706", "#2563eb", "#64748b"]
LABELS = ["Raw confidence", "Preconditioned confidence", "Original actor"]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text())

def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")

def verify(directory, stage):
    value = read(directory / "manifest.json")
    if value["schema"] != "hepta.active-budget.artifacts.v1" or value["stage"] != stage:
        raise ValueError("Wrong stage")
    for name, digest in value["files"].items():
        if Path(name).name != name or sha(directory / name) != digest:
            raise ValueError("Changed plot input: " + name)
    return value


def collect(scores, analysis):
    law, diagnostic = verify(scores, "law_scores"), verify(analysis, "analysis")
    if (law["source_freeze_sha256"] != diagnostic["source_freeze_sha256"] or
            diagnostic["law_scores_manifest_sha256"] != sha(scores / "manifest.json")):
        raise ValueError("Unmatched law and analysis identities")
    summary = read(analysis / "summary.json")
    if (summary["budgets"] != BUDGETS or summary["seeds"] != SEEDS or
            summary["training_updates"] != 0 or summary["external_or_test_inputs_read"]):
        raise ValueError("Unexpected experiment scope")
    comparisons = read(analysis / "comparisons.json")["per_seed"]
    quality = {}
    for policy in POLICIES:
        quality[policy] = []
        for budget in BUDGETS:
            rows = [r for r in comparisons if r["split"] == "validation" and
                    r["policy"] == policy and r["budget"] == budget and r["fee"] == FEE]
            if sorted(r["seed"] for r in rows) != SEEDS:
                raise ValueError("Incomplete comparison")
            complete = [r for r in rows if r["status"] == "complete"]
            if len(complete) not in (0, 3):
                raise ValueError("Seed-dependent admission")
            points = {str(r["seed"]): r["delta_J"]["mean"] for r in complete}
            quality[policy].append(dict(budget=budget, seeds=points,
                mean=float(np.mean(list(points.values()))) if points else None))
    menus = []
    for actor in (0, 288, 1536):
        costs = [5792 + actor, 8992 + 2 * actor, 13920 + 2 * actor,
                 10720 + 2 * actor, 13920 + 2 * actor]
        menus.append([sum(cost <= budget for cost in costs) for budget in BUDGETS])
    envelopes = [r for r in read(analysis / "price_envelopes.json")["rows"]
                 if r["budget"] == 18000]
    if sorted(r["seed"] for r in envelopes) != SEEDS:
        raise ValueError("Incomplete price panel")
    transitions = read(analysis / "budget_transitions.json")["rows"]
    changes = []
    for left, right in zip(BUDGETS[:-1], BUDGETS[1:]):
        rows = [r for r in transitions if r["split"] == "validation" and
                r["policy"] == "pre_confidence" and r["from_budget"] == left and
                r["to_budget"] == right]
        if not rows:
            continue
        if sorted(r["seed"] for r in rows) != SEEDS:
            raise ValueError("Incomplete transition")
        counts = {key: sum(r["delta_J_primary"][key] for r in rows)
                  for key in ("negative", "zero", "positive", "n")}
        if sum(counts[k] for k in ("negative", "zero", "positive")) != counts["n"]:
            raise ValueError("Transition accounting mismatch")
        changes.append(dict(left=left, right=right, counts=counts))
    return dict(schema="hepta.active-budget.plot-values.v1", budgets=BUDGETS,
        primary_fee=FEE, quality=quality, feasible_route_counts=menus,
        price_envelopes=envelopes, transitions=changes,
        source_freeze_sha256=law["source_freeze_sha256"],
        law_scores_manifest_sha256=sha(scores / "manifest.json"),
        analysis_manifest_sha256=sha(analysis / "manifest.json"),
        targets_or_models_read=False, training_updates=0,
        reused_validation=True, uncertainty_interval=None)


def render(values, output):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(14.4, 10.2))
    x = np.arange(len(BUDGETS))
    ax = axes[0, 0]
    for policy, color, label in zip(POLICIES, COLORS, LABELS):
        rows = values["quality"][policy]
        y = [r["mean"] if r["mean"] is not None else np.nan for r in rows]
        ax.plot(x, y, color=color, marker="o", ms=3.5, label=label)
        for seed, offset in zip(SEEDS, (-0.1, 0, 0.1)):
            points = [r["seeds"].get(str(seed), np.nan) for r in rows]
            ax.scatter(x + offset, points, color=color, s=12, alpha=0.5)
    ax.axhline(0, color="#334155", lw=0.8)
    ax.set_title("A  Validation advantage over a feasible static choice", loc="left")
    ax.set_ylabel("Expected utility difference, ΔJ")
    ax.set_xticks(x, BUDGETS, rotation=60)
    ax.set_xlabel("Budget B (categorical spacing; missing = inadmissible)")
    ax.legend(fontsize=8, frameon=False)
    ax.grid(axis="y", alpha=0.2)
    ax = axes[0, 1]
    counts = np.asarray(values["feasible_route_counts"])
    ax.imshow(counts, cmap="Blues", vmin=0, vmax=5, aspect="auto")
    for row in range(3):
        for col in range(len(BUDGETS)):
            ax.text(col, row, str(counts[row, col]), ha="center", va="center",
                    color="white" if counts[row, col] >= 4 else "#0f172a")
    ax.set_yticks([0, 1, 2], ["Static", "Actor 288 MAC", "Actor 1536 MAC"])
    ax.set_xticks(x, BUDGETS, rotation=60)
    ax.set_title("B  Number of complete feasible routes (out of five)", loc="left")
    ax.set_xlabel("Budget B; exact integer contract")
    ax = axes[1, 0]
    for row, color in zip(sorted(values["price_envelopes"], key=lambda r: r["seed"]), COLORS):
        previous = None
        for segment in row["segments"]:
            left, right = segment["left_fee"] * 1e6, segment["right_fee"] * 1e6
            cost = segment["macs"]
            ax.plot([left, right], [cost, cost], color=color, lw=1.8)
            if previous is not None:
                ax.plot([left, left], [previous, cost], color=color, lw=1)
            previous = cost
        ax.scatter([p["fee"] * 1e6 for p in row["grid"]],
                   [p["macs"] for p in row["grid"]], color=color,
                   s=22, label="Model seed " + str(row["seed"]))
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xlabel("MAC price λ × 10⁶ (linear near zero, logarithmic thereafter)")
    ax.set_ylabel("Selected expected Linear MAC")
    ax.set_title("C  Fixed-library price response at B = 18,000", loc="left")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.2)
    ax = axes[1, 1]
    changes = values["transitions"]
    bottom = np.zeros(len(changes))
    for key, color, label in (("negative", "#d97706", "Lower J"),
                              ("zero", "#cbd5e1", "Unchanged J"),
                              ("positive", "#059669", "Higher J")):
        portion = np.asarray([100 * r["counts"][key] / r["counts"]["n"] for r in changes])
        ax.bar(np.arange(len(changes)), portion, bottom=bottom, color=color, label=label)
        bottom += portion
    ax.set_xticks(np.arange(len(changes)),
                  [str(r["left"]) + "→" + str(r["right"]) for r in changes], rotation=65)
    ax.set_ylim(0, 104)
    ax.set_ylabel("Share of model–input pairs (%)")
    ax.set_title("D  Adjacent-budget sensitivity at fixed weights", loc="left", pad=34)
    ax.set_xlabel("Preconditioned confidence; both budgets admitted")
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.01))
    fig.suptitle("Binding budgets change admission, available routes, and frozen-policy behavior",
                 fontsize=16, weight="bold", y=0.995)
    fig.text(0.02, 0.012,
        "Reused validation: 359 inputs × 3 fixed models. A/D use categorical budget spacing. "
        "A/D price: 5 × 10⁻⁶ per MAC.\n"
        "C selects a finite candidate library on the same validation data; no new generalization or "
        "global-control optimum is claimed. Inadmissible/negative cases are retained.", fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.96), h_pad=2.5, w_pad=2.5)
    stem = output / "Hepta_NDU_Active_Budget_20261221"
    for extension in ("png", "svg", "pdf"):
        path = stem.with_suffix("." + extension)
        if path.exists():
            raise FileExistsError(path)
        fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    values = collect(args.scores, args.analysis)
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ("PLOT_VALUES.json", "PLOT_PROVENANCE.json",
                 "Hepta_NDU_Active_Budget_20261221.png", "Hepta_NDU_Active_Budget_20261221.svg",
                 "Hepta_NDU_Active_Budget_20261221.pdf"):
        if (args.output / name).exists():
            raise FileExistsError(args.output / name)
    write(args.output / "PLOT_VALUES.json", values)
    render(values, args.output)
    write(args.output / "PLOT_PROVENANCE.json", dict(
        plot_source_sha256=sha(__file__), protocol_sha256=sha(Path(__file__).with_name("PLOT_PROTOCOL.md")),
        values_sha256=sha(args.output / "PLOT_VALUES.json"),
        law_scores_manifest_sha256=values["law_scores_manifest_sha256"],
        analysis_manifest_sha256=values["analysis_manifest_sha256"],
        matplotlib=matplotlib.__version__, numpy=np.__version__,
        outputs={p.name: sha(p) for p in sorted(args.output.glob("Hepta_NDU_Active_Budget_20261221.*"))},
        targets_or_models_read=False, training_updates=0))


if __name__ == "__main__":
    main()
