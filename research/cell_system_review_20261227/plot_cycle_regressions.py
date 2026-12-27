"""Plot retained old-data regression trajectories, including rejected proposals."""
import hashlib
import json
from pathlib import Path
import tarfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
S = 2**32


def read_rows(archive, member):
    with tarfile.open(archive) as stream:
        data = stream.extractfile(member).read().decode()
    return [json.loads(line) for line in data.splitlines()]


def main():
    t5_path = ROOT / "t5/local/t5_raw_results.tar.gz"
    t6_path = ROOT / "t6/local/t6_raw_results.tar.gz"
    old = read_rows(t5_path, "results/TRAINING_CURVES.jsonl")
    new = read_rows(t6_path, "results/CANDIDATE_CURVES.jsonl")
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
    data = {}
    for ax, seed in zip(axes, [275001, 275005, 275024]):
        fixed = [r for r in old if r["seed"] == seed and r["method"] == "shared_broadcast"]
        adaptive = [r for r in new if r["seed"] == seed and r["domain"] == "old_T5_regression"]
        fixed_states = [fixed[0]["parameters_q32"][0]] + [r["next_parameters_q32"][0] for r in fixed]
        adaptive_states = [adaptive[0]["parameters_q32"][0]] + [r["next_parameters_q32"][0] for r in adaptive]
        rejected = [r["candidate_index"] for r in adaptive if not r["accepted"]]
        data[str(seed)] = {"fixed_states_q32": fixed_states,
                          "adaptive_states_q32": adaptive_states, "rejected_indices": rejected}
        ax.plot(range(len(fixed_states)), [v / S for v in fixed_states],
                color="#9467A3", linewidth=1.7, label="Saved T5 fixed step")
        ax.plot(range(len(adaptive_states)), [v / S for v in adaptive_states],
                color="#26846B", linewidth=2, label="T6 accepted state")
        ax.scatter(rejected, [adaptive_states[i] / S for i in rejected],
                   marker="x", color="#B4781D", s=21, linewidth=1, label="Rejected proposal")
        ax.set_title("Old family " + str(seed), fontsize=12)
        ax.set_xlabel("Candidate proposals used")
        ax.set_xlim(0, 49)
        ax.grid(alpha=0.16)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Shared policy parameter")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.07), frameon=False)
    fig.suptitle("Training-only backtracking on the three observed T5 cycles", fontsize=15)
    fig.text(0.5, 0.015,
             "Old-data regression, zero initialization; every rejection consumes budget. "
             "The separate new-family comparison produced 24 ties.", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.17, 1, 0.94])
    out = ROOT / "figures"
    fig.savefig(out / "t6_cycle_regressions.png", dpi=180)
    svg = out / "t6_cycle_regressions.svg"
    fig.savefig(svg)
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    record = {"data": data, "scope": "Saved old training data only; no new quality superiority.",
              "archives": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [t5_path, t6_path]}}
    (out / "T6_SOURCE_VALUES.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
