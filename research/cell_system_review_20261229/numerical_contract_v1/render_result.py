"""Render retained results without executing the scientific method."""
from pathlib import Path
import hashlib
import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
RAW = (BASE / "execution_v1/RESULT.json").read_bytes()
EXPECTED = "381cdbe93517c3a97e48cbc53f522afebda2fd7d34f2341923f260d0eead43a3"
if hashlib.sha256(RAW).hexdigest() != EXPECTED:
    raise ValueError("The retained scientific result changed")
RESULT = json.loads(RAW)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "svg.fonttype": "none"})
fig, axes = plt.subplots(2, 2, figsize=(12.6, 8.5), constrained_layout=True)


def series(axis, tokens, keys):
    labels = ["Global RMS propagation", "Local RMS propagation",
              "Direct interval error bound"]
    for key, label, color, marker in zip(keys, labels,
                                        ["#b06b25", "#166b98", "#24856a"],
                                        ["s", "o", "^"]):
        axis.plot(range(1, 9), [t[key]["display"] for t in tokens], marker=marker,
                  markersize=4, linewidth=1.6, label=label, color=color)
    axis.set_yscale("log")
    axis.set_xlabel("Token")
    axis.set_xticks(range(1, 9))
    axis.grid(axis="y", which="major", alpha=0.18)


for i, layer in enumerate(RESULT["layers"]):
    ax = axes[0, i]
    series(ax, layer["tokens"], ["global_hidden_bound", "hidden_bound",
                                "independent_hidden_error_upper"])
    ax.set_title(f"Layer {i + 1}: hidden-vector error", loc="left", weight="bold")
    ax.set_ylabel("Euclidean error bound")
for j, name in enumerate(["audit_logits", "audit_regression"]):
    ax = axes[1, j]
    tokens = RESULT["heads"][name]["tokens"]
    series(ax, tokens, ["global_bound", "bound", "independent_error_upper"])
    ax.set_title("Classification head: 8/8 strict margins" if j == 0 else "Regression head",
                 loc="left", weight="bold")
    ax.set_ylabel("Maximum-coordinate error bound")
    if j == 0:
        ax.plot(range(1, 9), [t["ideal_margin_lower"]["display"] / 2 for t in tokens],
                color="#9257a1", linestyle="--", linewidth=1.7,
                label="Half of ideal class-margin lower bound")
fig.legend(*axes[1, 0].get_legend_handles_labels(), loc="lower center",
           bbox_to_anchor=(0.5, -0.055), ncol=2, frameon=False, fontsize=10)
fig.suptitle("Frozen HCSN trace: local bounds preserve all eight class decisions\n"
             "2 layers · width 4 · 200 unchanged parameters · 128 native calls",
             fontsize=15, weight="bold")
outputs = {}
for ext in ["png", "svg"]:
    target = BASE / f"BOUND_COMPARISON.{ext}"
    fig.savefig(target, dpi=180, bbox_inches="tight")
    raw = target.read_bytes()
    outputs[target.name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
plt.close(fig)
receipt = {"schema": "hepta.hcsn.interval-result-visualization.v1",
           "result_sha256": EXPECTED,
           "renderer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "scientific_method_reexecuted": False, "new_native_calls": 0,
           "new_model_calls": 0, "outputs": outputs}
(BASE / "VISUALIZATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(receipt, indent=2))
