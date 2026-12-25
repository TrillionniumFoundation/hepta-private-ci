"""Read only cross-branch aggregate evidence and reproduce protected-edit contrasts."""

import json
from pathlib import Path
from across import git

TIP = "e1a213ee99d0e24635c9eb653b06ff7c6cf60e4b"
PREFIX = "experiments/multimodal_output_portfolio/joint_feedback_20261224"


def audit():
    docs = [
        json.loads(git("show", f"{TIP}:{PREFIX}/terminal-edit-{phase}.json"))
        for phase in ["training", "evaluation"]
    ]
    old, new = docs
    assert old["edits"] == new["edits"] and old["decisions"] == new["decisions"]
    out = {}
    for d in docs:
        assert len(d["edits"]) == 64
        assert d["n"] == 8 and d["replay"] == dict(
            text=152, feedback=64, policy=72, leaves=584
        )
        info = {}
        for mode, keys in [
            ("direct", ["hard_direct"]),
            ("tree", ["hard_budget", "hard_fixed"]),
        ]:
            name = d["decisions"][mode]["protected"]
            diff = d["pairs"][name]
            baseline = d["summaries"]["base"]
            score = d["summaries"][name]
            assert score["fee"] == baseline["fee"] and score["stop"] == baseline["stop"]
            change = []
            for key in keys:
                result = diff["contrast"][key]
                value = score[key]["ce"] - baseline[key]["ce"]
                assert abs(value - result["change"]) < 1.0e-9
                change.append(value)
            assert abs(min(change) - diff[mode]["minimum_gain"]) < 1e-8
            info[mode] = dict(
                method=name,
                minimum=min(change),
                admissible=diff[mode]["admissible"],
                worst=diff[mode]["worst"],
                wins_losses=[
                    [diff["contrast"][key][i] for i in ("wins", "losses")]
                    for key in keys
                ],
                quality_change=diff[mode]["quality_change"],
            )
        out[d["phase"]] = info
    return out


if __name__ == "__main__":
    Path("audit_edits.json").write_text(
        json.dumps(audit(), allow_nan=False, indent=2) + "\n"
    )
