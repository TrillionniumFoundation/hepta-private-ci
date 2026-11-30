"""Fixed mechanism ablations of the reproduced WeightCode SCAN checkpoint.

Run after the unchanged author's ``reproduce scan`` command. This script reads
the same hash-checked holdout once per fixed arm and never selects an edit from
the scores. It neither trains the base model nor synthesizes a weight program.
"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


REPOSITORY_COMMIT = "297c24db4b63c09a78d3552ac5f90865eaf95c9a"
SEED = 20261130


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    actual = subprocess.check_output(
        ["git", "-C", str(args.checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != REPOSITORY_COMMIT:
        raise RuntimeError(f"Expected author commit {REPOSITORY_COMMIT}, got {actual}")
    if subprocess.check_output(
        ["git", "-C", str(args.checkout), "diff", "--name-only", "HEAD"], text=True
    ).strip():
        raise RuntimeError("Author checkout has modified tracked files")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "4"
    sys.path.insert(0, str(args.checkout))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import count_changed, params_sha256
    from weightcode.evalkit.metrics import rows_right, token_accuracy
    from weightcode.evalkit.patch_check import predict
    from weightcode.examples import scan
    from weightcode.examples.replay import session_limits
    from weightcode.patch import apply_patch_file

    started = time.perf_counter()
    original = json.loads((args.run / "result.json").read_text())
    if not original["matches_paper"]:
        raise RuntimeError("The unmodified author reproduction has not passed")
    instance = load_instance(
        args.evidence / "downloads" / "hf" / "weights" / "instances" / scan.INSTANCE_ID
    )
    new, old = scan.test_rows(args.evidence / "downloads" / "scan", instance.private)
    session = args.evidence / "downloads" / "hf" / "records" / "sessions" / scan.SESSION_ID
    replay = apply_patch_file(
        instance.params,
        args.run / "replay" / "patch" / "derived_patch.json",
        session_limits(session),
        instance.params_sha256,
    )
    if replay.child_sha256 != scan.CHILD_SHA256:
        raise RuntimeError("Reconstructed child differs from the published checkpoint")
    base, child = instance.params, replay.child
    embedding_only = dict(base)
    embedding_only["tok_emb.weight"] = child["tok_emb.weight"]
    head_only = dict(base)
    for name in ("head.weight", "head.bias"):
        head_only[name] = child[name]
    rng = np.random.default_rng(SEED)
    permuted = dict(base)
    for name in ("tok_emb.weight", "head.weight", "head.bias"):
        delta = child[name].astype(np.float64) - base[name].astype(np.float64)
        changed = np.flatnonzero(delta.ravel())
        flat = delta.ravel().copy()
        flat[changed] = rng.permutation(flat[changed])
        permuted[name] = (base[name].astype(np.float64) + flat.reshape(delta.shape)).astype(base[name].dtype)
    arms = {
        "base": base,
        "published_combined_edit": child,
        "embedding_only": embedding_only,
        "head_only": head_only,
        f"permuted_delta_same_support_seed_{SEED}": permuted,
    }
    output = {
        "repository_commit": actual,
        "parent_sha256": instance.params_sha256,
        "published_child_sha256": scan.CHILD_SHA256,
        "test_sha256": scan.TEST_SHA256,
        "gradient_updates": 0,
        "additional_llm_calls": 0,
        "selection_on_test": False,
        "permutation_note": "Shuffle changed coordinate values separately within each edited tensor; the single bias coordinate is unchanged. Same support and near-identical delta norm after FP32 rounding.",
        "arms": {},
    }
    for name, params in arms.items():
        arm_started = time.perf_counter()
        arm = {
            "params_sha256": params_sha256(params),
            "n_changed": count_changed(base, params),
            "delta_l2": float(np.sqrt(sum(np.sum((params[k].astype(np.float64) - base[k].astype(np.float64)) ** 2) for k in base))),
        }
        for split_name, rows in (("new", new), ("old", old)):
            pred = predict(instance.forward, params, rows["x"], 1024)
            right = rows_right(rows["y"], pred)
            arm[split_name] = {
                "n": len(right), "correct": int(right.sum()),
                "exact_match": float(right.mean()),
                "token_accuracy": token_accuracy(rows["y"], pred),
            }
        arm["evaluation_seconds"] = time.perf_counter() - arm_started
        output["arms"][name] = arm
        output["elapsed_seconds"] = time.perf_counter() - started
        (args.evidence / "ablations.json").write_text(json.dumps(output, indent=2) + "\n")
        print(json.dumps({"arm": name, **arm}), flush=True)
    output["completed_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    output["elapsed_seconds"] = time.perf_counter() - started
    (args.evidence / "ablations.json").write_text(json.dumps(output, indent=2) + "\n")
    print(f"All fixed ablations complete in {output['elapsed_seconds']:.3f}s", flush=True)


if __name__ == "__main__":
    main()
