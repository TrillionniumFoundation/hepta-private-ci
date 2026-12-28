#!/usr/bin/env python3
"""Mechanism ablation of the pinned, publicly released WeightCode SCAN program.

This reuses a successful official replay and never fits or selects an edit on test
data. It is an external-checkpoint experiment, not a HeptaTrader evaluation.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--weightcode-root", type=Path, required=True)
    p.add_argument("--replay-run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--plan", type=Path, default=Path(__file__).with_name("ablation_plan.json"))
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--batch-size", type=int, default=512)
    args = p.parse_args()
    if args.threads < 1 or args.batch_size < 1:
        p.error("positive threads and batch-size required")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = str(args.threads)
    import numpy as np
    sys.path.insert(0, str(args.weightcode_root.resolve()))
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256, count_changed, save_params
    from weightcode.examples.scan import test_rows, INSTANCE_ID, SESSION_ID, CHILD_SHA256, TEST_SHA256
    from weightcode.examples.replay import session_limits
    from weightcode.harness.program import DERIVED_PATCH
    from weightcode.patch import apply_patch_file
    from weightcode.evalkit.patch_check import predict
    from weightcode.evalkit.scanskill import part_summary
    from weightcode.evalkit.metrics import rows_right

    started = time.time()
    t0 = time.perf_counter()
    plan = json.loads(args.plan.read_text())
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.weightcode_root, text=True).strip()
    if commit != plan["upstream_commit"]:
        raise RuntimeError("upstream commit differs from prospective plan")
    replay_result = json.loads((args.replay_run / "result.json").read_text())
    if not replay_result["matches_paper"] or not replay_result["replay"]["exact"]:
        raise RuntimeError("official replay did not exactly reproduce the published model and result")
    download = args.weightcode_root / "out" / "scan" / "downloads"
    instance_dir = download / "hf" / "weights" / "instances" / INSTANCE_ID
    instance = load_instance(instance_dir)
    base_file = instance_dir / "model.npz"
    base_file_before = sha_file(base_file)
    base_hash = params_sha256(instance.params)
    new, old = test_rows(download / "scan", instance.private)
    session_dir = download / "hf" / "records" / "sessions" / SESSION_ID
    patch_path = args.replay_run / "replay" / "patch" / DERIVED_PATCH
    published = apply_patch_file(instance.params, patch_path, session_limits(session_dir), base_hash).child
    if params_sha256(published) != CHILD_SHA256:
        raise RuntimeError("reloaded published child hash mismatch")
    if args.out.exists():
        raise FileExistsError(f"output already exists: {args.out}")
    args.out.mkdir(parents=True)
    effective = {k: published[k].astype(np.float64) - instance.params[k].astype(np.float64)
                 for k in instance.params if np.any(published[k] != instance.params[k])}
    if set(effective) != {"tok_emb.weight", "head.weight", "head.bias"}:
        raise RuntimeError(f"unexpected edit support {set(effective)}")
    counters = {"calls": 0, "sequences": 0}

    def forward(params, x):
        counters["calls"] += 1
        counters["sequences"] += len(x)
        return instance.forward(params, x)

    def construct(deltas):
        child = {k: v.copy() for k, v in instance.params.items()}
        for k, delta in deltas.items():
            child[k] = (child[k].astype(np.float64) + delta).astype(child[k].dtype)
        if not all(np.isfinite(v).all() for v in child.values()):
            raise RuntimeError("nonfinite candidate")
        return child

    def make_arm(name):
        if name == "base":
            return {k: v.copy() for k, v in instance.params.items()}
        if name == "published_full":
            return {k: v.copy() for k, v in published.items()}
        if name == "embedding_only":
            return construct({"tok_emb.weight": effective["tok_emb.weight"]})
        if name == "head_weight_and_bias_only":
            return construct({k: v for k, v in effective.items() if k.startswith("head.")})
        if name == "embedding_and_head_weight_without_bias":
            return construct({k: v for k, v in effective.items() if k != "head.bias"})
        if name == "negative_full_direction":
            return construct({k: -v for k, v in effective.items()})
        prefix = "same_support_norm_matched_random_seed"
        if name.startswith(prefix):
            rng = np.random.default_rng(int(name[len(prefix):]))
            result = {}
            for k, delta in effective.items():
                mask = delta != 0
                random = rng.normal(size=int(mask.sum()))
                random *= np.linalg.norm(delta) / np.linalg.norm(random)
                result[k] = np.zeros_like(delta)
                result[k][mask] = random
            return construct(result)
        raise ValueError(name)

    baselines = {}
    rows = []
    predictions = {}
    receipt = {
        "schema": "hepta.weightcode_scan_ablation.result.v1",
        "scope": plan["scope"], "plan_sha256": sha_file(args.plan), "script_sha256": sha_file(Path(__file__)),
        "upstream_commit": commit, "python": platform.python_version(), "numpy": np.__version__,
        "threads": args.threads, "batch_size": args.batch_size, "started_unix": started,
        "base_params_sha256": base_hash, "base_file_sha256": base_file_before,
        "published_child_sha256": CHILD_SHA256, "test_content_sha256": TEST_SHA256,
        "official_result_sha256": sha_file(args.replay_run / "result.json"),
        "test_selection": "Fixed published corpus; no tuning, no arm selection, all arms retained",
        "training_comparison": "No fresh training run; base is the author's previously trained model",
        "arms": rows,
    }
    for name in plan["arms"]:
        a0 = time.perf_counter()
        calls0, seq0 = counters["calls"], counters["sequences"]
        child = make_arm(name)
        arm = {"name": name, "child_sha256": params_sha256(child), "n_changed": count_changed(instance.params, child)}
        arm["tensor_effective_norms"] = {
            k: {"base_norm": float(np.linalg.norm(instance.params[k].astype(np.float64))),
                "delta_norm": float(np.linalg.norm(child[k].astype(np.float64) - instance.params[k].astype(np.float64))),
                "changed": int(np.count_nonzero(child[k] != instance.params[k]))} for k in effective}
        for split, arrays in (("new", new), ("old", old)):
            pred = predict(forward, child, arrays["x"], args.batch_size)
            predictions[f"{name}__{split}"] = pred
            if name == "base":
                baselines[split] = pred
            arm[split] = part_summary(arrays["y"], baselines[split], pred)
            predictions[f"{name}__{split}__correct"] = rows_right(arrays["y"], pred)
        arm["evaluation_wall_seconds"] = time.perf_counter() - a0
        arm["forward_calls"] = counters["calls"] - calls0
        arm["forward_sequences"] = counters["sequences"] - seq0
        arm["gain_points"] = 100.0 * arm["new"]["delta"]
        arm["retention_points"] = 100.0 * arm["old"]["delta"]
        rows.append(arm)
        (args.out / "result.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        print(json.dumps({k: arm[k] for k in ("name", "n_changed", "gain_points", "retention_points", "evaluation_wall_seconds")}), flush=True)
        if name == "published_full":
            save_params(args.out / "published_rebuilt.npz", child)
    np.savez_compressed(args.out / "predictions.npz", **predictions)
    receipt.update({"complete": True, "wall_seconds": time.perf_counter() - t0,
                    "total_forward_calls": counters["calls"], "total_forward_sequences": counters["sequences"],
                    "base_file_unchanged": sha_file(base_file) == base_file_before,
                    "base_memory_unchanged": params_sha256(instance.params) == base_hash})
    if not receipt["base_file_unchanged"] or not receipt["base_memory_unchanged"]:
        raise RuntimeError("base checkpoint was mutated")
    (args.out / "result.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "wall_seconds": receipt["wall_seconds"], "base_unchanged": True}), flush=True)


if __name__ == "__main__":
    main()
