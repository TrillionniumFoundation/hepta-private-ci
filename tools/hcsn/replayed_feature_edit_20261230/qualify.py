"""Pinned numerical task: compensate full replay after an actual stem edit."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from ..direct_stem_20261227.program import FAMILIES
from ..leased_stem_20261230.model import Stem
from ..theta_memory_20261229.memory import preserved_readout_proposal
from .editor import Episode, EditRejected, propose, replay, solve_replayed_readout


def episodes(seed, prefix, lengths):
    rng = np.random.default_rng(seed)
    return [Episode(prefix+str(i), rng.uniform(-.6, .6, (n, 32)),
                    rng.uniform(.1, 1.2, n)) for i, n in enumerate(lengths)]


def qualify():
    start = time.perf_counter()
    base = Stem.direct("smoke")
    core = {k: v.copy() for k, v in base.core.items()}
    core["input_projection.weight"][:, :4] *= np.float32(1.1)
    core["blocks.0.drive.bias"] += np.float32(.2)
    changed = Stem(base.config, core, base.readout, base.rates*1.3, base.memory_weights,
                   encoder=base.encoder, backend=base.backend, parent=base.identity,
                   contract=base.contract, exact_receipt=base.exact_receipt)
    protected = episodes(6123001, "protect/", [2]*6)
    edit = episodes(6123002, "edit/", [2]*2)
    holdout = episodes(6123003, "holdout/", [3, 5, 9, 17]*3)
    old_k, old_y = replay(base, protected)
    old_x, targets = replay(base, edit)
    targets[:, 4*FAMILIES.index("ACT")] += .05
    new_k, unedited_y = replay(changed, protected)
    new_x, _ = replay(changed, edit)
    naive, naive_info = preserved_readout_proposal(
        base.readout.T.astype(float), old_x, targets, old_k)
    naive_model = changed.replace_readout(naive.T)
    _, naive_y = replay(naive_model, protected)
    compensated, info = propose(base, changed, protected, edit, targets)
    _, actual_protected = replay(compensated, protected)
    _, actual_edits = replay(compensated, edit)
    old_heads = old_y.reshape(len(old_y), len(FAMILIES), 4)
    new_heads = actual_protected.reshape(len(old_y), len(FAMILIES), 4)
    margins = np.sort(old_heads, axis=-1)[..., -1] - np.sort(old_heads, axis=-1)[..., -2]
    f64, f64_info = solve_replayed_readout(
        changed.readout, np.vstack((new_k, new_x)), np.vstack((old_y, targets)),
        protected_rows=len(new_k), storage_dtype="float64", storage_atol=1e-9)
    _, old_h = replay(base, holdout)
    _, naive_h = replay(naive_model, holdout)
    _, new_h = replay(compensated, holdout)
    state = base.step(protected[0].inputs[0], elapsed=float(protected[0].elapsed[0]))[1]
    try:
        compensated.step(protected[0].inputs[1], state, elapsed=float(protected[0].elapsed[1]))
        stale_rejected = False
    except ValueError:
        stale_rejected = True
    alias_rejected = storage_rejected = False
    try:
        solve_replayed_readout([[0.]], [[1.], [1.]], [[1.], [2.]], protected_rows=2)
    except EditRejected:
        alias_rejected = True
    try:
        solve_replayed_readout([[0.]], [[1.]], [[np.pi]], protected_rows=1, storage_atol=1e-12)
    except EditRejected:
        storage_rejected = True
    result = {
        "schema": "hepta.hcsn.replayed-feature-edit.v1",
        "base_repository_commit": "6d341283fb8c4eda5b147f77b4c8fb09c7e305ef",
        "protocol": {
            "protected_seed": 6123001, "protected_lengths": [2]*6,
            "edit_seed": 6123002, "edit_lengths": [2]*2,
            "holdout_seed": 6123003, "holdout_lengths": [3, 5, 9, 17]*3,
            "core_changes": ["first four input columns times F32(1.1)",
                             "block 0 drive bias plus F32(0.2)", "memory rates times 1.3"],
            "target_source": "base numeric outputs with +0.05 on first ACT coordinate on four edit rows",
            "holdout_used_for_candidate_selection": False,
            "storage_atol": 2e-6, "max_update_norm": 10.,
            "observations": "authored numeric32 histories, not raw multimodal tasks",
        },
        "float32_compensation": info,
        "float64_compensation": f64_info,
        "naive_frozen_key_edit": {
            "old_feature_retention_residual": naive_info["affine_retention_error"],
            "actual_new_core_protected_max_abs_change": float(np.max(abs(naive_y-old_y))),
        },
        "new_core_without_compensation_protected_max_abs_change": float(np.max(abs(unedited_y-old_y))),
        "actual_full_replay_protected_max_abs_change": float(np.max(abs(actual_protected-old_y))),
        "actual_full_replay_edit_max_abs_residual": float(np.max(abs(actual_edits-targets))),
        "protected_probe_rankings": {
            "role_rows": int(len(old_y)*len(FAMILIES)),
            "argmax_changes": int(np.count_nonzero(old_heads.argmax(-1) != new_heads.argmax(-1))),
            "rows_with_margin_above_twice_storage_budget": int(np.count_nonzero(margins > 4e-6)),
            "scope": "numeric role probes, not validated device actions",
        },
        "holdout": {
            "rows": len(old_h), "naive_max_abs_change": float(np.max(abs(naive_h-old_h))),
            "compensated_max_abs_change": float(np.max(abs(new_h-old_h))),
            "compensated_rms_change": float(np.sqrt(np.mean((new_h-old_h)**2))),
            "quality_or_generalization_success_claimed": False,
        },
        "negative_controls": {"old_core_state_rejected": stale_rejected,
                              "aliased_new_features_rejected": alias_rejected,
                              "unrepresentable_float32_tolerance_rejected": storage_rejected},
        "checks": {"actual_protected_within_budget": bool(np.max(abs(actual_protected-old_y)) <= 2e-6),
                   "actual_edits_within_budget": bool(np.max(abs(actual_edits-targets)) <= 2e-6),
                   "candidate_retains_new_core": compensated.core_id == changed.core_id,
                   "new_core_differs_from_base": changed.core_id != base.core_id},
        "execution": {"numpy": np.__version__, "seconds": time.perf_counter()-start,
                      "autodiff_calls": 0, "gradient_calls": 0, "optimizer_steps": 0,
                      "external_models_used": False, "models_activated": 0},
    }
    here = Path(__file__).parent
    sources = [here / "editor.py", here / "qualify.py", here / "test_editor.py",
               Path(__import__(Stem.__module__, fromlist=["__file__"]).__file__)]
    result["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    result["passed"] = all(result["checks"].values()) and all(result["negative_controls"].values())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify()
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print(json.dumps({"passed": result["passed"], "output": str(args.output),
                      "protected_error": result["actual_full_replay_protected_max_abs_change"],
                      "holdout": result["holdout"]}, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
