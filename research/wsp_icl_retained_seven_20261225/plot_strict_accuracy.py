"""Plot the already audited public ICL replay; performs no model calls."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    root = Path(__file__).resolve().parent
    review_path = root / "independent/REVIEW.json"
    protocol_path = root / "execution_v2/PROTOCOL.json"
    review = json.loads(review_path.read_text())
    protocol = json.loads(protocol_path.read_text())
    assert review["qualified"] and review["conditions_recomputed"] == 66
    by_label = {row["label"]: row for row in review["rows"]}
    runs = protocol["runs"]
    wordings = protocol["wordings"]
    assert len(runs) == 7 and wordings == ["train", "qa", "arrow", "word_answer"]
    matrix = np.zeros((7, 4), dtype=float)
    records = []
    for i, run in enumerate(runs):
        for j, wording in enumerate(wordings):
            row = by_label[f"{run}/{wording}"]
            baseline = by_label[f"base/{(row['task'], row['seed'])}/{wording}"]
            assert row["n"] == baseline["n"]
            matrix[i, j] = 100 * row["strict_correct"] / row["n"]
            records.append({"run": run, "prompt": wording,
                            "n": row["n"], "strict_correct": row["strict_correct"],
                            "strict_accuracy_percent": matrix[i, j],
                            "baseline_strict_correct": baseline["strict_correct"],
                            "delta_percent_points": 100 * (row["strict_correct"] - baseline["strict_correct"]) / row["n"]})
    fig, ax = plt.subplots(figsize=(12.7, 6.9), layout="constrained")
    im = ax.imshow(matrix, cmap="viridis", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(4), ["Original ('train')", "Q&A", "Arrow", "Word + answer"])
    ax.set_yticks(range(7), runs)
    ax.tick_params(axis="both", length=0, labelsize=10)
    ax.set_xlabel("Frozen prompt template", fontsize=11, labelpad=11)
    ax.set_title("Retained weight edits: strict first-line accuracy", fontsize=16, loc="left", pad=17)
    for i, run in enumerate(runs):
        for j, wording in enumerate(wordings):
            row = by_label[f"{run}/{wording}"]
            ax.text(j, i, f"{matrix[i, j]:.2f}%\n({row['strict_correct']}/{row['n']})",
                    ha="center", va="center", fontsize=10,
                    color="black" if matrix[i, j] >= 58 else "white")
    ax.set_xticks(np.arange(-.5, 4, 1), minor=True)
    ax.set_yticks(np.arange(-.5, 7, 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.5)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(im, ax=ax, shrink=.82, pad=.025)
    bar.set_label("Strict accuracy (%)")
    fig.get_layout_engine().set(rect=(0, .075, 1, .925))
    fig.text(.02, .025,
             "7 released edits · 0 new editor calls · 0 gradient updates\n"
             "Strict scoring compares the normalized first line; later lines are ignored. 'train' names a template.",
             fontsize=9, color="#444444", va="bottom")
    fig.savefig(root / "strict_accuracy_heatmap.png", dpi=240, facecolor="white")
    fig.savefig(root / "strict_accuracy_heatmap.pdf", facecolor="white",
                metadata={"Title": "ICL retained edits: strict first-line accuracy", "CreationDate": None})
    plt.close(fig)
    with (root / "strict_accuracy_matrix.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    receipt = {"schema": "hepta-icl-strict-heatmap-v1",
               "input_sha256": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [review_path, protocol_path]},
               "matplotlib": matplotlib.__version__, "numpy": np.__version__,
               "rows": runs, "columns": wordings,
               "values_percent": matrix.tolist(), "model_calls": 0, "parameter_edits": 0,
               "optimizer_updates": 0, "scope": "Descriptive figure from fixed, already audited results",
               "outputs": {name: {"bytes": (root / name).stat().st_size,
                                     "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()}
                           for name in ["strict_accuracy_heatmap.png", "strict_accuracy_heatmap.pdf", "strict_accuracy_matrix.csv"]}}
    (root / "PLOT_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"rows": 7, "columns": 4, "outputs": receipt["outputs"]}))


if __name__ == "__main__":
    main()
