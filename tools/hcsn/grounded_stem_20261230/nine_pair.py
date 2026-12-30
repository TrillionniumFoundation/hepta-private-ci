"""Supplementary paired count and rejection-cost audit on sealed predictions.

No refitting or new predictions. Run after the corresponding nine_eval.py score.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import nine_eval


def summarize(name, folder, private):
    report = json.loads((nine_eval.HERE/f"nine_{name}_results.json").read_bytes())
    data = json.loads(private.read_bytes())
    if nine_eval.seal(data) != report["seal"] or report["meta"]["freeze_sha256"] != nine_eval.lock():
        raise ValueError("wrong prediction file or different freeze")
    y = nine_eval.targets(name, folder).astype(int)
    out = {k: np.asarray(v, dtype=int) for k, v in data["actions"].items()}
    main = out["scan_theta.patch"]
    ok = main == y
    comparisons = {}
    for k, p in out.items():
        if not report["logical_action_identity"] or (p == y).sum() != report["arms"][k]["correct"]:
            raise ValueError("unexpected action result")
        only_patch = int(np.count_nonzero(ok & (p != y)))
        only_other = int(np.count_nonzero(~ok & (p == y)))
        comparisons[k] = dict(different=int(np.count_nonzero(main != p)), patch_only=only_patch,
                              other_only=only_other, net=only_patch-only_other)
    tradeoffs = {}
    for mode in ("veto", "selective"):
        c = out["scan_theta."+mode]
        diff = main != c
        if not np.all((c[diff] == -1) & (main[diff] == 9)):
            raise ValueError("not a nested policy")
        n = int(diff.sum())
        err = int(np.count_nonzero(~ok & diff))
        tradeoffs[mode] = dict(extra_abstentions=n, mistakes_avoided=err,
                               correct_lost=n-err, break_even_cost=err/n if n else None)
    return dict(frozen_predictions_sha256=report["seal"], paired_against_main_patch=comparisons,
                additional_rejection_vs_patch=tradeoffs)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for name in ("uci", "mnist"):
        a.add_argument(name+"_dir", type=Path)
        a.add_argument(name+"_private", type=Path)
    args = a.parse_args()
    print(json.dumps({name: summarize(name, getattr(args, name+"_dir"), getattr(args, name+"_private"))
                      for name in ("uci", "mnist")}, sort_keys=True, indent=2, allow_nan=False))
