"""Development-only metrics and explicit retrieval controls on committed features."""

import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

from .retention_controls import Retrieval
from .software_retention import canonical
from .software_training import forward_mac


def write_json(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def prediction_metrics(predictions, target):
    scores = np.asarray(predictions, dtype=np.float64).reshape(-1)
    labels = np.asarray(target, dtype=np.float64).reshape(-1)
    if scores.shape != labels.shape or not np.isfinite(scores).all():
        raise ValueError("finite paired outcome predictions required")
    predicted = scores >= 0.5
    return dict(
        rows=len(labels),
        mse=float(np.mean((scores - labels) ** 2)),
        binary_error=float(np.mean(predicted != labels)),
        true_positive=int(np.sum(predicted & (labels == 1))),
        false_positive=int(np.sum(predicted & (labels == 0))),
        true_negative=int(np.sum(~predicted & (labels == 0))),
        false_negative=int(np.sum(~predicted & (labels == 1))),
        predictions=scores.tolist(),
        score_semantics="raw uncalibrated goal_error regression",
    )


def observe(model, panels, budget):
    rows = {}
    for context, (features, target) in panels.items():
        budget.charge("validation", forward_mac(model, context, len(features)))
        rows[context] = prediction_metrics(
            model.head(context).predict(features), target
        )
    return dict(
        per_context=rows,
        macro_mse=float(np.mean([row["mse"] for row in rows.values()])),
        macro_binary_error=float(
            np.mean([row["binary_error"] for row in rows.values()])
        ),
    )


def feature_keys(features):
    return [
        hashlib.sha256(np.asarray(row, dtype="<f8").tobytes()).hexdigest()
        for row in features
    ]


def retrieval_controls(training, development):
    """Retain abstentions; quantized-hidden BM25 is not source-code lexical BM25."""
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = {
        name: {} for name in ("train_prevalence", "exact_kv", "bm25", "nearest_record")
    }
    retrievals = {name: Retrieval(name) for name in ("bm25", "nearest_record")}
    for context, (x, y) in training.items():
        query, target = development[context]
        train_keys, query_keys = feature_keys(x), feature_keys(query)
        datum = dict(task=context, features=x, targets=y, keys=train_keys)
        requested = dict(task=context, features=query, keys=query_keys)
        constant = np.full_like(target, float(np.mean(y)))
        result["train_prevalence"][context] = prediction_metrics(constant, target)
        labels = {}
        for key, value in zip(train_keys, y[:, 0]):
            labels.setdefault(key, set()).add(float(value))
        covered = np.array(
            [key in labels and len(labels[key]) == 1 for key in query_keys]
        )
        scores = [
            next(iter(labels[key]))
            for key, admitted in zip(query_keys, covered)
            if admitted
        ]
        result["exact_kv"][context] = dict(
            rows=len(query),
            covered=int(covered.sum()),
            ambiguous_training_keys=sum(len(values) > 1 for values in labels.values()),
            covered_metrics=prediction_metrics(scores, target[covered])
            if covered.any()
            else None,
            uncovered_behavior="abstain; no invented zero prediction",
        )
        for name, retrieval in retrievals.items():
            retrieval.admit(datum)
            scores, found = retrieval.predict(requested)
            result[name][context] = dict(
                **prediction_metrics(scores, target),
                covered=int(found.sum()),
                stored_bytes_so_far=retrieval.stored_bytes,
            )
    return dict(
        controls=result,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
        scope="Separate diagnostic reference controls; no structure selection and no confirmation access",
        bm25_scope="Fixed quantized hidden-feature tokens, tf=1 and equal document lengths; not lexical software retrieval",
        nearest_distance_scalar_multiplications=sum(
            len(x) * len(development[t][0]) * x.shape[1]
            for t, (x, y) in training.items()
        ),
        cost_scope="Actual CPU/wall includes Python retrieval; diagnostic scalar/lexical operations are not charged as model dense MAC",
    )


def source_manifest():
    root = Path(__file__).parent
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.glob("*.py"))
    }


def verify_reused_ridge(reference, inputs):
    if reference is None:
        return None
    directory = "qualification/cell-retention-closure-20261207/software-development-v2"
    if reference["relative_directory"] != directory:
        raise ValueError("only the predeclared retained ridge reference is supported")
    root = Path(__file__).parents[2] / directory
    for name, key in (
        ("RESULT.json", "result_sha256"),
        ("INPUTS.json", "inputs_sha256"),
        ("EVIDENCE.tar.gz", "archive_sha256"),
    ):
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != reference[key]:
            raise ValueError("original ridge reference commitment changed")
    original_inputs = json.loads((root / "INPUTS.json").read_bytes())
    for key in (
        "train_file_sha256",
        "development_file_sha256",
        "encoder_identity",
        "width",
    ):
        if original_inputs[key] != inputs[key]:
            raise ValueError("reused ridge reference has different original inputs")
    result = json.loads((root / "RESULT.json").read_bytes())["ordinary_dual_ridge"]
    return dict(
        status="verified_original_not_reexecuted",
        original_reference=reference,
        original_result=result,
        new_fits=0,
        new_dense_mac=0,
        original_training_dense_mac_already_paid=result["dense_mac"],
    )


def seal_output(directory):
    root = Path(directory)
    files = {
        path.relative_to(root).as_posix(): dict(
            bytes=path.stat().st_size,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        )
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != "MANIFEST.json"
    }
    return write_json(
        root / "MANIFEST.json",
        dict(schema="hepta.software-retention-evidence.v1", files=files),
    )
