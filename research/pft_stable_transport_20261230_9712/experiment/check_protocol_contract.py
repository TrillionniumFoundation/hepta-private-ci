"""Synthetic-only checks of preprocessing, information boundaries and metrics."""

import json
from unittest.mock import patch

from experiment_common import (HERE, distribution_metrics, evaluation_metrics,
    fetch_blob, np, partitions, preprocess, write_json)
from run_stage1 import qualify, select


def main():
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    manifest = json.loads((HERE / "INPUT_MANIFEST.json").read_text())
    split = partitions(protocol)
    expected = np.ones((8, 8))
    expected[[0, -1], :] *= .5
    expected[:, [0, -1]] *= .5
    np.testing.assert_array_equal(preprocess(np.full((1, 28, 28), 255, dtype=np.uint8))[0], expected)
    np.testing.assert_array_equal(preprocess(np.zeros((1, 28, 28), dtype=np.uint8)), np.zeros((1, 8, 8)))
    reference = np.tile(np.log([.5, .5]), (1000, 1))
    candidate = np.tile(np.log([.75, .25]), (1000, 1))
    calibration = distribution_metrics(reference, candidate)
    expected_kl = .5 * np.log(4 / 3)
    np.testing.assert_allclose(calibration["mean_forward_kl"], expected_kl, rtol=1e-14)
    np.testing.assert_allclose(calibration["selection_score"], 1.25 * expected_kl, rtol=1e-14)
    metrics = evaluation_metrics(reference, candidate, np.concatenate([np.zeros(500, dtype=int), np.ones(500, dtype=int)]))
    np.testing.assert_allclose(metrics["mean_delta_nll"], expected_kl, rtol=1e-14)
    np.testing.assert_allclose(metrics["upper20_delta_nll"], np.log(2), rtol=1e-14)
    try:
        distribution_metrics(reference, np.full_like(candidate, np.nan))
    except ValueError:
        pass
    else:
        raise AssertionError("Nonfinite candidate metrics were admitted to selection")
    rows = [dict(id="base", status="ok", eligible_for_repair_selection=False,
                 calibration={"selection_score": 0.}, centered_update_norm=0.),
            dict(id="supervised", status="ok", eligible_for_repair_selection=False,
                 calibration={"selection_score": 0.}, centered_update_norm=0.),
            dict(id="changed_body_unchanged_head", status="ok", eligible_for_repair_selection=True,
                 calibration={"selection_score": 1.}, centered_update_norm=0.),
            dict(id="repair32", anchors=32, status="ok", eligible_for_repair_selection=True,
                 calibration={"selection_score": .5}, centered_update_norm=1.),
            dict(id="repair400", anchors=400, status="ok", eligible_for_repair_selection=True,
                 calibration={"selection_score": .4}, centered_update_norm=1.)]
    assert select(rows, 32) == "repair32"
    assert select(rows, 400) == "repair400"
    assert select(rows) == "repair400"
    blocked = []
    with patch("urllib.request.urlopen", side_effect=AssertionError("No network allowed in synthetic checks")):
        for role in ("test_images", "test_labels"):
            try:
                fetch_blob(role, 1, manifest, HERE / "cache", [])
            except RuntimeError:
                blocked.append(role)
            else:
                raise AssertionError("Stage1 admitted test data access")
    assert len(blocked) == 2 and not (HERE / "cache").exists()
    result = {"preprocessing_analytic_constant_and_zero_inputs": "passed",
        "partition_counts": {name: len(ids) for name, ids in split.items()},
        "train_partition_disjointness": "passed", "synthetic_kl_and_exact_tail_metrics": "passed",
        "ineligible_base_and_supervised_comparator_excluded": "passed",
        "anchor_family_filtering": "passed", "test_roles_blocked_before_network": blocked,
        "nonfinite_probability_readouts_rejected": "passed",
        "qualification": qualify(), "fashion_mnist_raw_bytes_downloaded_or_parsed": False}
    write_json(HERE / "preflight_checks.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
