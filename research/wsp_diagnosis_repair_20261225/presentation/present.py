"""Present all fixed outcomes from a qualified audit; no model evaluation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

FAMILIES = ["analytical_all_full", "analytical_row_full", "analytical_all_damped",
            "analytical_row_damped", "adam_all_capped", "adam_row_capped", "qp_full", "qp_damped"]
CASES = ["MNIST_7_1001", "FashionMNIST_9_1001", "FashionMNIST_2_1001"]
LABELS = ["LS all\nfull", "LS row\nfull", "LS all\ndamped", "LS row\ndamped",
          "Adam all", "Adam row", "QP full", "QP damped"]


def main(audit_path, output):
    audit = json.loads(audit_path.read_text())
    assert audit["qualified"] and audit["scientific_completion"]["science_complete"]
    assert audit["scientific_completion"]["completed_Adam_updates"] == 24000
    by_key = {(r["case"], r["family"]): r for r in audit["comparison_rows"]}
    assert set(by_key) == {(c, f) for c in CASES for f in FAMILIES}
    output.mkdir(parents=True, exist_ok=False)
    gains = np.array([[by_key[(c, f)]["test_gain_pp"] for f in FAMILIES] for c in CASES])
    losses = np.array([[by_key[(c, f)]["test_previously_correct_lost"] for f in FAMILIES] for c in CASES])
    max_gain = max(1., float(abs(gains).max()))
    max_loss = max(1, int(losses.max()))
    fig, axes = plt.subplots(2, 1, figsize=(13.8, 8.0), layout="constrained")
    for index, (ax, matrix, title, cmap, vmin, vmax) in enumerate([
            (axes[0], gains, "Held-out balanced-accuracy gain (percentage points)", "coolwarm", -max_gain, max_gain),
            (axes[1], losses, "Previously correct test examples lost (count)", "YlOrRd", 0, max_loss)]):
        im = ax.imshow(matrix, aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax)
        ax.set_xticks(range(8), LABELS, fontsize=10)
        ax.set_yticks(range(3), CASES, fontsize=10)
        ax.tick_params(length=0)
        ax.set_title(title, fontsize=13, loc="left", pad=12)
        ax.set_xticks(np.arange(-.5, 8, 1), minor=True)
        ax.set_yticks(np.arange(-.5, 3, 1), minor=True)
        ax.grid(which="minor", color="white", linewidth=1.3)
        ax.tick_params(which="minor", bottom=False, left=False)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for i, case in enumerate(CASES):
            for j, family in enumerate(FAMILIES):
                r = by_key[(case, family)]
                text = f"{matrix[i,j]:+.3f}" if index == 0 else str(int(matrix[i,j]))
                if not r["accepted_validation"]:
                    text += "\n(source)"
                color = "white" if (abs(matrix[i,j]) > .7 * max_gain if index == 0 else matrix[i,j] > .6 * max_loss) else "black"
                ax.text(j, i, text, ha="center", va="center", color=color, fontsize=10)
        fig.colorbar(im, ax=ax, shrink=.84, pad=.02)
    fig.get_layout_engine().set(rect=(0, .085, 1, .915))
    fig.text(.02, .023,
             "3 fixed public checkpoints; 8 pre-frozen method families; 24,000 Adam updates.\n"
             "Different objectives and validation menus; test outcomes never select a new candidate. 'source' = no accepted edit.",
             fontsize=9, color="#444444", va="bottom")
    fig.savefig(output / "quality_and_preservation.png", dpi=220, facecolor="white")
    fig.savefig(output / "quality_and_preservation.pdf", facecolor="white", metadata={"CreationDate": None})
    plt.close(fig)
    rows = [by_key[(c, f)] for c in CASES for f in FAMILIES]
    with (output / "all24_comparison_rows.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "method_aggregates.json").write_text(json.dumps(audit["method_aggregates"], indent=2) + "\n")
    receipt = {"schema": "heptatrader.wsp.diagnosis.presentation.v1",
               "input_audit_sha256": hashlib.sha256(audit_path.read_bytes()).hexdigest(),
               "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "case_order": CASES, "family_order": FAMILIES,
               "new_model_calls": 0, "optimizer_updates": 0,
               "numpy": np.__version__, "matplotlib": matplotlib.__version__,
               "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                           for p in sorted(output.iterdir()) if p.is_file()}}
    (output / "PRESENTATION_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"rows": len(rows), "audit_sha256": receipt["input_audit_sha256"], "output": str(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    main(args.audit, args.out)
