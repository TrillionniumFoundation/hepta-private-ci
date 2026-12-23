"""Six short synthetic arithmetic/manifest checks; never read training results."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np

import analyze_training as audit


def synthetic_predictions():
    probabilities = np.zeros((2, 10))
    probabilities[0, :2], probabilities[1, :2] = [.2, .8], [.1, .9]
    image = np.stack([np.ones(64), np.full(64, .5)])
    return probabilities, image, np.zeros((2, 64)), np.array([0, 1])


def four_metrics_literal():
    actual = audit.derive_metrics(*synthetic_predictions())
    expected = dict(expected_joint_quality=[0, .675], expected_correct_label_probability=[.2, .9],
                    argmax_accuracy=[0, 1], weighted_pixel_mse=[1, .25])
    for name, values in expected.items():
        np.testing.assert_allclose(actual[name], values, rtol=0, atol=1e-15)


def descriptive_statistics_literal():
    actual = audit.describe(np.array([-1, 0, 2]))
    assert actual["positive_count"] == actual["zero_count"] == actual["negative_count"] == 1
    assert actual["minimum"] == -1 and actual["maximum"] == 2
    np.testing.assert_allclose([actual["mean"], actual["population_standard_deviation"]],
                               [1/3, np.sqrt(14/9)], rtol=0, atol=1e-15)


def work_counters_literal():
    assert audit.work_for("phase_trainable", 7545, 4, 4312) == dict(
        cell_rhs_evaluations=1931520, scalar_channel_evaluations=2172960,
        rk4_cell_substeps=482880, registered_dense_forward_macs=44304240,
        phase_forward_calls=7545, cell_jacobian_transposes=1103872, affine_pullbacks=34496)


def rejected(call):
    try:
        call()
    except AssertionError:
        return
    raise AssertionError("Invalid synthetic input was accepted")


def probability_normalization_rejected():
    probabilities, image, target, label = synthetic_predictions()
    rejected(lambda: audit.derive_metrics(probabilities*.9, image, target, label))


def manifest_fixture(root):
    value = b"synthetic manifest format check\n"
    (root/"marker.txt").write_bytes(value)
    manifest = {"marker.txt": dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())}
    (root/"FILE_MANIFEST.json").write_text(json.dumps(manifest))
    return value


def direct_manifest_format():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        value = manifest_fixture(root)
        files, digest = audit.load_results(root)
        assert files == {"marker.txt": value}
        assert digest == hashlib.sha256((root/"FILE_MANIFEST.json").read_bytes()).hexdigest()


def manifest_mutation_rejected():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        value = manifest_fixture(root)
        (root/"marker.txt").write_bytes(value+b"changed")
        rejected(lambda: audit.load_results(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here, checks = Path(__file__).resolve().parent, []
    for check in (four_metrics_literal, descriptive_statistics_literal, work_counters_literal,
                  probability_normalization_rejected, direct_manifest_format, manifest_mutation_rejected):
        try:
            check()
            checks.append(dict(name=check.__name__, passed=True))
        except Exception as error:
            checks.append(dict(name=check.__name__, passed=False, error_type=type(error).__name__, error=str(error)))
    receipt = dict(schema="hepta.ndu.hcsn-bridge.analysis-synthetic-checks.v1", passed=all(row["passed"] for row in checks),
        checks=checks, source_sha256={name: hashlib.sha256((here/name).read_bytes()).hexdigest() for name in
        ("analyze_training.py", "test_analyze_training.py", "ANALYSIS_PROTOCOL.json", "TRAINING_PROTOCOL.json")},
        real_training_results_read=False, real_dataset_rows_read=0, neural_forward_calls=0, optimizer_updates=0)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(passed=receipt["passed"], checks=len(checks),
                          receipt_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())))
    if not receipt["passed"]:
        raise SystemExit(1)
