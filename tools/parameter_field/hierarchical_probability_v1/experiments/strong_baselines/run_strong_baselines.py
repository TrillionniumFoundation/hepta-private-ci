"""Fit two predeclared baselines once on the original frozen digits split."""
import argparse
from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import resource
import sys
import time
import warnings

import numpy as np
import sklearn
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(probabilities, labels):
    correct = int(np.sum(probabilities.argmax(axis=1) == labels))
    return {"mean_nll": float(-np.log(probabilities[np.arange(len(labels)), labels]).mean()),
            "correct": correct, "rows": len(labels), "accuracy": correct / len(labels)}


def run(experiment, output):
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    protocol_path = here / "PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())
    frozen = experiment / "frozen_data.npz"
    if sha(frozen) != protocol["experiment_frozen_data_sha256"]:
        raise ValueError("original frozen data mismatch")
    source = sha(Path(__file__))
    report = {"protocol": protocol, "protocol_sha256": sha(protocol_path),
              "source_sha256": source, "started_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "sklearn_version": sklearn.__version__,
              "numpy_version": np.__version__, "original_data_sha256": sha(frozen),
              "logistic_source_sha256": sha(Path(inspect.getsourcefile(LogisticRegression))),
              "models": {}, "status": "running"}
    data = np.load(frozen, allow_pickle=False)
    pixels, labels = load_digits(return_X_y=True)
    train_ids, test_ids = data["train_ids"], data["test_ids"]
    train_y, test_y = data["train_labels"], data["test_labels"]
    if (len(np.intersect1d(train_ids, test_ids)) or
            not np.array_equal(labels[train_ids], train_y) or
            not np.array_equal(labels[test_ids], test_y)):
        raise ValueError("frozen split labels")
    features = {
        "same_gates_softmax": (data["train_gates"].astype(float) / 2**24,
                               data["test_gates"].astype(float) / 2**24),
        "pixels_softmax": (pixels[train_ids] / 16, pixels[test_ids] / 16)}
    for specification in protocol["models"]:
        name = specification["name"]
        train_x, test_x = features[name]
        classifier = LogisticRegression(C=protocol["C"], l1_ratio=protocol["l1_ratio"],
            tol=protocol["tolerance"], max_iter=protocol["max_iterations"],
            fit_intercept=specification["fit_intercept"], solver="lbfgs",
            class_weight=None, warm_start=False)
        with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
            warnings.simplefilter("always")
            wall, cpu = time.perf_counter(), time.process_time()
            classifier.fit(train_x, train_y)
            fit_wall, fit_cpu = time.perf_counter()-wall, time.process_time()-cpu
            train_p, test_p = classifier.predict_proba(train_x), classifier.predict_proba(test_x)
        artifact = output / (name + ".npz")
        np.savez_compressed(artifact, coefficients=classifier.coef_, intercept=classifier.intercept_,
                            classes=classifier.classes_, train_probabilities=train_p,
                            test_probabilities=test_p)
        saved = np.load(artifact, allow_pickle=False)
        errors = []
        for x, expected in ((train_x, train_p), (test_x, test_p)):
            scores = x @ saved["coefficients"].T + saved["intercept"]
            actual = np.exp(scores - logsumexp(scores, axis=1)[:, None])
            errors.append(float(np.max(np.abs(actual-expected))))
        if not np.array_equal(saved["classes"], np.arange(10)) or max(errors) > 1e-12:
            raise ValueError("saved baseline probability readback mismatch")
        report["models"][name] = {
            "train": metrics(train_p, train_y), "test": metrics(test_p, test_y),
            "fit_wall_seconds": fit_wall, "fit_cpu_seconds": fit_cpu,
            "iterations": classifier.n_iter_.tolist(), "fit_calls": 1,
            "warnings": [{"category": type(w.message).__name__, "text": str(w.message)} for w in caught],
            "coefficient_shape": list(classifier.coef_.shape),
            "fit_intercept": specification["fit_intercept"],
            "stored_parameter_scalars": int(classifier.coef_.size +
                (classifier.intercept_.size if specification["fit_intercept"] else 0)),
            "max_saved_probability_error": max(errors), "artifact": artifact.name,
            "artifact_sha256": sha(artifact)}
        (output / "checkpoint.json").write_text(json.dumps(report, indent=2)+"\n")
    if sha(frozen) != report["original_data_sha256"] or sha(Path(__file__)) != source:
        raise ValueError("input or source changed")
    report.update(status="completed_two_declared_fits", completed_utc=datetime.now(timezone.utc).isoformat(),
                  max_rss_linux_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  original_experiment_files_modified=False, hyperparameter_search=False)
    (output / "result.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report["models"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.experiment, args.output)
