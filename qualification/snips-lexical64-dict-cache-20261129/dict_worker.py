"""One cold process: the original head with baseline or one cached encoder."""
import argparse
import json
import os
import resource
import sys
from pathlib import Path

from dict_common import BASELINE, ROOT, THREAD_KEYS, encoded, fsync_directory, sha, software_check, source_check, write_synced

if any(os.environ.get(key) != "1" for key in THREAD_KEYS):
    raise RuntimeError("use the frozen single-thread runner environment")

sys.path.insert(0, str(BASELINE))
import numpy as np
from study_common import clock, elapsed, features, load_rows, metrics, protocol
from study_models import fit
from study_worker import environment, persist
from dict_cache_features import dict_cached_features


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--method", required=True, choices=("ridge", "sgd"))
    parser.add_argument("--encoder", required=True, choices=("baseline", "cache"))
    parser.add_argument("--harness-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    started = clock()
    config, new_harness_sha, selection = source_check()
    if new_harness_sha != args.harness_sha256:
        raise ValueError("child source identity differs from the pre-spawn claim")
    frozen_case = next(case for case in json.loads((ROOT / "SCHEDULE.json").read_bytes()) if case["case_id"] == args.case_id)
    if (frozen_case["method"], frozen_case["encoder"], frozen_case["cells"]) != (args.method, args.encoder, 1):
        raise ValueError("case method or encoder differs from frozen schedule")
    environment_sha = software_check(np)
    baseline_config, old_harness_sha = protocol()
    if old_harness_sha != config["baseline"]["harness_sha256"]:
        raise ValueError("old algorithm identity differs from the old selection")
    if baseline_config["seed"] != config["fixed_head"]["seed"]:
        raise ValueError("baseline model seed changed")
    args.out.mkdir(parents=True, exist_ok=False)
    phases = {}
    begin = clock()
    rows = load_rows(baseline_config)
    phases["load_verify_derive"] = elapsed(begin)
    begin = clock()
    if args.encoder == "baseline":
        arrays = features(rows, baseline_config)
        cache_observation = {"enabled": False, "scope": "exact original features() imported without modification"}
    else:
        arrays, cache_observation = dict_cached_features(rows, baseline_config)
        cache_observation = {"enabled": True, **cache_observation}
    x, y, labels, roles, identities = arrays
    phases["encode"] = elapsed(begin)
    feature_sha = sha(x.astype("<f8", copy=False).tobytes())
    target_sha = sha(y.tobytes())
    train_mask, test_mask = roles != "holdout", roles == "holdout"
    train_ids = [identity for identity, include in zip(identities, train_mask, strict=True) if include]
    begin = clock()
    weights, state, packets, extra = fit(
        args.method, x[train_mask], y[train_mask], labels[train_mask], train_ids,
        1, selection["selected"], baseline_config,
    )
    phases["fit_transport_reduce"] = elapsed(begin)
    begin = clock()
    heldout_scores = x[test_mask] @ weights.T
    training = metrics(x[train_mask] @ weights.T, y[train_mask])
    holdout = metrics(heldout_scores, y[test_mask])
    objective = 0.5 * training["mse"] + 0.005 * float(np.sum(weights * weights))
    phases["evaluation"] = elapsed(begin)
    weight_sha = sha(weights.astype("<f8", copy=False).tobytes())
    score_sha = sha(heldout_scores.astype("<f8", copy=False).tobytes())
    expected = config["expected"][args.method]
    references = json.loads((ROOT / "EXPECTED_IDENTITIES.json").read_bytes())["references"]
    reference = next(item for item in references if item["method"] == args.method)
    identities_observed = {
        "feature_matrix_sha256": feature_sha, "target_matrix_sha256": target_sha,
        "weight_sha256": weight_sha, "heldout_score_sha256": score_sha,
    }
    identities_expected = {
        "feature_matrix_sha256": expected["feature_matrix_sha256"],
        "target_matrix_sha256": reference["target_matrix_sha256"],
        "weight_sha256": expected["weight_sha256"],
        "heldout_score_sha256": expected["heldout_score_sha256"],
    }
    identity_checks = {key: identities_observed[key] == value for key, value in identities_expected.items()}
    role_counts = {role: int(np.count_nonzero(roles == role)) for role in ("fit", "dev", "holdout")}
    identity_checks["feature_shape"] = list(x.shape) == reference["feature_shape"]
    identity_checks["role_counts"] = role_counts == reference["role_counts"]
    begin = clock()
    artifacts = persist(args.out, weights, state, heldout_scores, packets)
    phases["persist_readback"] = elapsed(begin)
    result = {
        "schema": "snips.lexical64.dict-cache.trial.v1", "case_id": args.case_id,
        "block": frozen_case["block"], "position": frozen_case["position"],
        "method": args.method, "encoder": args.encoder, "cells": 1,
        "new_harness_manifest_sha256": new_harness_sha, "old_harness_manifest_sha256": old_harness_sha,
        "new_protocol_sha256": sha((ROOT / "PROTOCOL.json").read_bytes()),
        "old_protocol_sha256": config["baseline"]["protocol_sha256"],
        "data_manifest_sha256": baseline_config["data_manifest_sha256"],
        "derived_rows_sha256": baseline_config["derived_rows_sha256"],
        "old_selection_sha256": sha((ROOT / "BASELINE_SELECTION.json").read_bytes()),
        "environment_lock_sha256": environment_sha, "environment": environment(),
        "python_hash_seed": os.environ.get("PYTHONHASHSEED"),
        "hash_marker_result_decimal": str(hash(b"snips-dict4096-environment-v1")),
        "feature_shape": list(x.shape), "role_counts": role_counts, **identities_observed,
        "frozen_identity_checks": identity_checks, "frozen_identity_gate": all(identity_checks.values()),
        "cache": cache_observation, "training": training, "holdout": holdout,
        "training_objective": objective, "method_observation": extra, "artifacts": artifacts,
        "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "phases": phases, "worker_elapsed": elapsed(started),
        "scope": "already observed holdout; byte-identity engineering study; no new generalization estimate",
    }
    write_synced(args.out / "observation.json", encoded(result))
    fsync_directory(args.out)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
