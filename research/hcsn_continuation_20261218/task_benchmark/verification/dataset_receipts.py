"""Frozen-package identity and training-only preprocessing recomputation."""

import json

import numpy as np

from audit_common import file_hash
from record_checks import near


def verify_dataset(audit, package, protocol, preprocessing_path):
    specification = protocol["data"]
    audit.equal("dataset:package_sha256", file_hash(package), specification["sha256"], "identity")
    with np.load(package, allow_pickle=False) as archive:
        signals = archive["signals_train"]
        official_train_y, train_subjects = archive["y_train"], archive["subject_train"]
        test_y, test_subjects = archive["y_test"], archive["subject_test"]
    audit.check("dataset:signal_shape_dtype", signals.shape == (7352, 128, 9) and signals.dtype == np.float32, "identity")
    audit.check("dataset:finite_signals", np.isfinite(signals).all(), "identity")
    for name, labels in (("official_training", official_train_y), ("test", test_y)):
        audit.check("dataset:" + name + ":labels", labels.ndim == 1 and np.issubdtype(labels.dtype, np.integer)
                    and np.all((labels >= 0) & (labels < 6)), "identity")
    train = np.flatnonzero(np.isin(train_subjects, specification["training_subject_ids"]))
    validation = np.flatnonzero(np.isin(train_subjects, specification["validation_subject_ids"]))
    audit.equal("dataset:subset_counts", [len(train), len(validation), len(test_y)], specification["subset_counts"], "identity")
    audit.check("dataset:train_validation_cover", np.array_equal(np.sort(np.concatenate((train, validation))), np.arange(len(official_train_y))), "identity")
    audit.check("dataset:subject_disjoint", not set(train_subjects).intersection(set(test_subjects)), "identity")
    audit.equal("dataset:test_subjects", sorted(np.unique(test_subjects).tolist()), specification["test_subject_ids"], "identity")
    data = {"train_y": official_train_y[train], "validation_y": official_train_y[validation],
            "test_y": test_y, "test_subjects": test_subjects}
    if not audit.check("dataset:preprocessing_record_present", preprocessing_path.is_file(), "artifact-coverage"):
        return data
    saved = json.loads(preprocessing_path.read_text())
    audit.equal("dataset:training_indices", saved["training_indices"], train.tolist(), "identity")
    audit.equal("dataset:validation_indices", saved["validation_indices"], validation.tolist(), "identity")
    for key, expected in (("training_subject_ids", sorted(np.unique(train_subjects[train]).tolist())),
                           ("validation_subject_ids", sorted(np.unique(train_subjects[validation]).tolist())),
                           ("training_label_counts", np.bincount(data["train_y"], minlength=6).tolist()),
                           ("validation_label_counts", np.bincount(data["validation_y"], minlength=6).tolist())):
        audit.equal("dataset:" + key, saved[key], expected, "identity")
    training = signals[train].astype(np.float64)
    observations = training.shape[0] * training.shape[1]
    mean = np.sum(training, axis=(0, 1), dtype=np.float64) / observations
    centered = training - mean
    std = np.sqrt(np.sum(centered * centered, axis=(0, 1), dtype=np.float64) / observations)
    scale = np.maximum(std, specification["normalization"]["std_floor"])
    for key, expected in (("mean", mean), ("raw_std", std), ("scale", scale)):
        near(audit, "dataset:training_only_" + key, saved[key], expected)
    audit.report["preprocessing_sha256"] = file_hash(preprocessing_path)
    return data
