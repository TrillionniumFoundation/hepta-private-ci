"""Receipt and saved-prediction arithmetic shared by training audits."""

import numpy as np

from audit_common import file_hash, finite_nonnegative, metric_record


def near(audit, name, observed, expected, absolute=1e-12, relative=1e-12):
    a, b = np.asarray(observed, dtype=np.float64), np.asarray(expected, dtype=np.float64)
    finite = bool(np.isfinite(a).all() and np.isfinite(b).all())
    same_shape = a.shape == b.shape
    error = float(np.max(np.abs(a - b))) if finite and same_shape and a.size else None
    return audit.check(name, finite and same_shape and np.allclose(a, b, atol=absolute, rtol=relative),
                       details={"maximum_absolute_error": error, "absolute_tolerance": absolute,
                                "relative_tolerance": relative})


def check_metric(audit, name, reported, computed):
    for key in ("examples", "confusion"):
        audit.equal(name + ":" + key, reported[key], computed[key], "raw-arithmetic")
    for key in ("accuracy", "macro_f1", "per_class_f1", "cross_entropy"):
        near(audit, name + ":" + key, reported[key], computed[key])


def check_confusion(audit, name, record, labels):
    matrix = np.asarray(record["confusion"])
    valid = (matrix.shape == (6, 6) and np.issubdtype(matrix.dtype, np.integer)
             and np.all(matrix >= 0))
    if not audit.check(name + ":valid_confusion", valid):
        return
    audit.equal(name + ":row_label_counts", matrix.sum(1).tolist(), np.bincount(labels, minlength=6).tolist(), "raw-arithmetic")
    audit.equal(name + ":examples", record["examples"], len(labels))
    denominator = matrix.sum(0) + matrix.sum(1)
    f1 = np.divide(2 * np.diag(matrix), denominator, out=np.zeros(6), where=denominator > 0)
    near(audit, name + ":accuracy", record["accuracy"], np.trace(matrix) / len(labels))
    near(audit, name + ":macro_f1", record["macro_f1"], f1.mean())
    near(audit, name + ":class_f1", record["per_class_f1"], f1)
    audit.check(name + ":finite_nonnegative_ce", finite_nonnegative(record["cross_entropy"]), "receipt-consistency")


def examples_for_calls(calls, total, batch_size):
    per_pass = (total + batch_size - 1) // batch_size
    passes, remainder = divmod(calls, per_pass)
    return passes * total + remainder * batch_size


def check_costs(audit, name, record):
    seconds = record["ledger"]["seconds"]
    counts = record["ledger"]["counts"]
    audit.check(name + ":all_phase_seconds", all(finite_nonnegative(value) for value in seconds.values()), "receipt-consistency")
    audit.check(name + ":all_counts", all(type(value) is int and value >= 0 for value in counts.values()), "receipt-consistency")
    elapsed = record["elapsed_seconds"]
    audit.check(name + ":elapsed_covers_disjoint_phases",
                finite_nonnegative(elapsed) and elapsed + 1e-6 >= sum(seconds.values()), "receipt-consistency")
    for key in ("cuda_baseline_allocated_bytes", "cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
        audit.check(name + ":" + key, type(record[key]) is int and record[key] >= 0, "receipt-consistency")
    audit.check(name + ":memory_order", record["cuda_baseline_allocated_bytes"] <= record["cuda_peak_allocated_bytes"]
                <= record["cuda_peak_reserved_bytes"], "receipt-consistency")


def check_test(audit, name, record, folder, data, completed_schedule):
    started = record["test_evaluations_started"]
    audit.check(name + ":at_most_one_test", type(started) is int and 0 <= started <= 1, "receipt-consistency")
    audit.check(name + ":test_requires_complete_schedule", started == 0 or completed_schedule, "receipt-consistency")
    count = record["ledger"]["counts"].get("test_passes", 0)
    audit.equal(name + ":completed_test_count", count, int(record["test"] is not None))
    audit.check(name + ":reported_test_requires_one_start_and_complete_schedule",
                record["test"] is None or (started == 1 and completed_schedule), "receipt-consistency")
    path = folder / "test_predictions.npz"
    if record["test"] is None:
        audit.check(name + ":no_unreported_test_file", not path.exists(), "artifact-coverage")
        return
    if not audit.check(name + ":test_raw_present", path.is_file(), "artifact-coverage"):
        return
    with np.load(path, allow_pickle=False) as archive:
        scores, labels, subjects = archive["scores"], archive["labels"], archive["subjects"]
        prediction, indices = archive["predictions"], archive["official_window_indices"]
    audit.check(name + ":test_labels", np.array_equal(labels, data["test_y"]), "identity")
    audit.check(name + ":test_subjects", np.array_equal(subjects, data["test_subjects"]), "identity")
    audit.check(name + ":official_indices", np.array_equal(indices, np.arange(len(labels))), "identity")
    audit.check(name + ":stored_predictions", np.array_equal(prediction, scores.argmax(1)))
    check_metric(audit, name + ":test_metric", record["test"], metric_record(scores, labels))
    audit.report.setdefault("verified_prediction_sha256", {})[name] = file_hash(path)
