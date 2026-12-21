"""Compare the frozen external evaluator to all retained development outputs.

Uses only the previously evaluated 360-row cohort. No external acquisition,
training, policy selection, new parameter values or metric tuning occurs here.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "external_writers_20261220"))
from contract import ARMS, BATCH, SEEDS, models, frozen, read_npz, sha, require, checkpoint
from frozen_generator import FrozenGenerator, BUDGET
from linear_actor import action_probabilities, visible_features
from law_codec import PAYLOAD, pack, unpack
from metrics import load_evaluator, law_metrics

PRIOR_MANIFEST_SHA = "43af477df25ed0799f9c31b57dd874a2b6fedcdf3ea541961c16e577e02bd9e9"
ABSOLUTE_TOLERANCE = 1e-12


def run(args):
    bundle, prior_run = Path(args.bundle), Path(args.prior_run)
    trained, selection = prior_run / "training", prior_run / "validation/selection.json"
    prior, _ = models(bundle, trained, selection)
    freeze_sha = sha(HERE / "external_writers_20261220/SOURCE_FREEZE.json")
    manifest_path = HERE / "preconditioned/evidence/COMPLETE_RUN_FILES.json"
    require(sha(manifest_path) == PRIOR_MANIFEST_SHA, "Published previous manifest changed")
    records = {row["path"]: row["sha256"] for row in json.loads(manifest_path.read_text())["files"]}
    checked = {}

    def verify(relative):
        path = prior_run / relative
        require(sha(path) == records[relative], "Retained output changed: " + relative)
        checked[relative] = records[relative]
        return path

    old_manifest = json.loads(verify("test/manifest.json").read_text())
    old_summary = json.loads(verify("test/scores/summary.json").read_text())
    require(sha(bundle / "data/test_inputs.npz") == old_manifest["inputs_sha256"]
            and sha(bundle / "data/test_targets.npz") == old_summary["targets_sha256"],
            "Previous cohort identity changed")
    inputs, targets = read_npz(bundle / "data/test_inputs.npz"), read_npz(bundle / "data/test_targets.npz")
    require(len(inputs["id"]) == 360 and np.array_equal(inputs["id"], targets["id"]),
            "Expected the complete paired 360-row previous cohort")
    evaluator = load_evaluator(prior_run / "test", prior)
    maxima, normalized_maxima, counts = {}, {}, {}

    def compare(name, actual, expected, exact=False):
        require(actual.shape == expected.shape, "Shape changed: " + name)
        error = float(np.max(np.abs(actual.astype(np.float64) - expected.astype(np.float64))))
        scale = BUDGET if name.startswith("score::") and name.endswith("::macs") else 1
        maxima[name] = max(maxima.get(name, 0.0), error)
        normalized_maxima[name] = max(normalized_maxima.get(name, 0.0), error / scale)
        counts[name] = counts.get(name, 0) + actual.size
        if not (np.isfinite(error) and error / scale <= (0 if exact else ABSOLUTE_TOLERANCE)):
            failure = ValueError("Compatibility mismatch: " + name + " error=" + repr(error))
            failure.comparison_details = dict(failed_field=name,
                per_field_maximum_absolute_error=maxima,
                per_field_maximum_normalized_error=normalized_maxima,
                compared_scalar_counts=counts, expected_mac_comparison_scale=BUDGET)
            raise failure

    for seed in SEEDS:
        generator = FrozenGenerator(checkpoint(bundle, seed))
        parameters = {arm: read_npz(trained / f"{seed}_{arm}.npz") for arm in ARMS[:3]}
        old_law, old_scores = read_npz(verify(f"test/{seed}.npz")), read_npz(verify(f"test/scores/{seed}.npz"))
        require(np.array_equal(old_law["id"], inputs["id"])
                and np.array_equal(old_scores["id"], inputs["id"]), "Retained output ids changed")
        for start in range(0, 360, BATCH):
            end = min(start + BATCH, 360)
            x = inputs["x"][start:end]
            tree, original = generator.tree(x), generator.tree(x, actor_macs=1536)
            require(all(np.array_equal(tree[key], original[key]) for key in PAYLOAD),
                    "Generator payload depends on actor fee")
            probabilities = {arm: action_probabilities(visible_features(tree, arm),
                (parameters[arm]["weight"], parameters[arm]["bias"]), greedy=True) for arm in ARMS[:3]}
            probabilities["original"] = generator.original_probabilities(original, greedy=True)
            law = unpack(pack(tree, probabilities, inputs["id"][start:end], x[:, :64]))
            for key in law:
                expected = old_law[key] if key.startswith("macs::") else old_law[key][start:end]
                compare(key, law[key], expected, exact=(key in ("id", "token", "observed_pixels")
                                                       or key.startswith("macs::")))
            scored = law_metrics(law, {key: value[start:end] for key, value in targets.items()}, evaluator)
            for key, value in scored.items():
                old_key = key[:-6] + "::expected_macs" if key.endswith("::macs") else key
                compare("score::" + key, value, old_scores[old_key][start:end])
        print(f"Compatibility checked seed {seed}, all 360 previous inputs", flush=True)
    for relative, digest in checked.items():
        require(sha(prior_run / relative) == digest, "Retained output changed during qualification")
    frozen()
    require(freeze_sha == sha(HERE / "external_writers_20261220/SOURCE_FREEZE.json"), "Freeze changed")
    return dict(passed=True, input_count=360, seed_count=3, policy_count=9,
                policy_input_pairs=9720, per_field_maximum_absolute_error=maxima,
                per_field_maximum_normalized_error=normalized_maxima,
                expected_mac_comparison_scale=BUDGET,
                leaf_mac_comparison="exact integer values; only probability-weighted MAC uses budget units",
                compared_scalar_counts=counts, absolute_tolerance=ABSOLUTE_TOLERANCE,
                source_freeze_sha256=freeze_sha, previous_manifest_sha256=PRIOR_MANIFEST_SHA,
                retained_output_sha256=checked, external_data_read=False, parameter_updates=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "prior-run", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    try:
        result = run(args)
    except Exception as error:
        result = dict(passed=False, error_type=type(error).__name__, error=str(error), external_data_read=False)
        result.update(getattr(error, "comparison_details", {}))
    result.update(started_utc=started, completed_utc=datetime.now(timezone.utc).isoformat(),
                  source_sha256=sha(Path(__file__)), numpy_version=np.__version__)
    (destination / "report.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key in ("passed", "error", "policy_input_pairs")}))
    raise SystemExit(0 if result["passed"] else 1)
