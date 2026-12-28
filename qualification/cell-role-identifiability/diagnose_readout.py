"""Retrospective lesion of the existing seven-lineage owner's numeric fixture.

This uses the already declared six evaluation cues and fixed candidate models.
It diagnoses role identifiability, not generalization or independent efficacy.
The learned weights, protocol, and production implementation are never edited.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--closure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source_root / "scripts"))
    from hepta_cells.population_closure import PROTOCOL, load_model

    files = sorted(args.closure.glob("*.npz"))
    before = {path.name: sha(path) for path in files}
    mem = load_model(args.closure, "mem", "candidate")
    pred = load_model(args.closure, "pred", "candidate")
    rows = []
    for cue in PROTOCOL["evaluation_cues"]:
        mem_logits = mem._cell.head.predict(np.asarray([[cue, 0.0]]))[0]
        state = pred.kernel.initial_state("eval")
        for cursor, observation in enumerate(([cue, 0.0], [0.0, 1.0])):
            state = pred.kernel.observe(
                state, observation, episode_id="eval", cursor=cursor
            )
        pred_logits = pred.kernel.predict(state, [0.0], episode_id="eval")
        mem_margin = float(mem_logits[1] - mem_logits[0])
        pred_margin = float(pred_logits[1] - pred_logits[0])
        margins = {
            "full": mem_margin + pred_margin,
            "mem_output_zeroed": pred_margin,
            "pred_output_zeroed": mem_margin,
            "both_outputs_zeroed": 0.0,
        }
        label = int(cue > 0)
        rows.append(
            {
                "cue": cue,
                "label": label,
                "mem_logits": mem_logits.tolist(),
                "pred_logits": pred_logits.tolist(),
                "margins": margins,
                "actions": {name: int(value > 0) for name, value in margins.items()},
                "nll": {
                    name: float(np.logaddexp(0.0, (1 - 2 * label) * value))
                    for name, value in margins.items()
                },
            }
        )
    after = {path.name: sha(path) for path in files}
    if before != after:
        raise RuntimeError("retrospective evaluation changed checkpoint bytes")
    arms = {}
    for name in rows[0]["actions"]:
        arms[name] = {
            "correct": sum(row["actions"][name] == row["label"] for row in rows),
            "total": len(rows),
            "mean_nll": float(np.mean([row["nll"][name] for row in rows])),
            "decisions_changed_from_full": sum(
                row["actions"][name] != row["actions"]["full"] for row in rows
            ),
        }
    report = {
        "schema": "hepta.retrospective-seven-lineage-readout-lesion.v1",
        "source_commit": "b98332e42a15986c576b7adbdaf6bd53a10c4d65",
        "source_files_sha256": {
            str(path.relative_to(args.source_root)): sha(path)
            for path in sorted((args.source_root / "scripts").rglob("*.py"))
        },
        "checkpoint_sha256": before,
        "checkpoint_bytes_unchanged": before == after,
        "mem_identity": mem.identity.digest,
        "pred_identity": pred.identity.digest,
        "evaluation_cues": PROTOCOL["evaluation_cues"],
        "labels": "1 iff first cue is positive, identical teacher for MEM and PRED",
        "arms": arms,
        "rows": rows,
        "limitations": [
            "Post hoc diagnostic on the existing six cues; no new holdout or confirmatory significance claim.",
            "Single frozen configuration and seed; six cues are not six independent training runs.",
            "Only the MEM and PRED output branches are masked; other lineages are not ablated.",
            "Readout intervention does not measure time, memory, energy, or avoided training cost.",
            "All PRED training and evaluation actions in this fixture are zero, so it does not test useful action-conditioned forecasting.",
            "Ablation insensitivity here says nothing about usefulness of these roles on other tasks.",
            "The diagnostic does not perform owner adoption or grant evaluation authority.",
        ],
    }
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(arms, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
