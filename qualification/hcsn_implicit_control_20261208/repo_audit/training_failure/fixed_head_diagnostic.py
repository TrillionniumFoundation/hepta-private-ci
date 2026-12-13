"""Fit/validation-only convex fixed-feature probe; never a benchmark candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "fp32"))
from primal import REFERENCE
from diagnose import convert, load_reference, sha256


def feature_forward(net, params, inputs, batch_size=256):
    return np.concatenate([
        net.forward(params, inputs[start:start+batch_size])["features"]
        for start in range(0, len(inputs), batch_size)
    ])


def cross_entropy(logits, labels):
    shifted = logits-logits.max(axis=1, keepdims=True)
    return float(np.mean(np.log(np.exp(shifted).sum(axis=1))-shifted[np.arange(len(labels)), labels]))


def fit_probe(train_phi, validation_phi, train_labels, validation_labels):
    whitening_start = time.perf_counter()
    center = train_phi.mean(axis=0)
    scale = np.maximum(train_phi.std(axis=0), 1e-12)
    z = (train_phi-center)/scale
    _, singular, right = np.linalg.svd(z, full_matrices=False)
    keep = singular > singular[0]*1e-12
    transform = right[keep].T * (np.sqrt(len(z))/singular[keep])
    train = np.column_stack((z@transform, np.ones(len(z))))
    validation = np.column_stack(((validation_phi-center)/scale@transform, np.ones(len(validation_phi))))
    whitening_seconds = time.perf_counter()-whitening_start
    shape = (train.shape[1], 10)
    regularization = 1e-4

    def objective(vector):
        weight = vector.reshape(shape)
        logits = train@weight
        shifted = logits-logits.max(axis=1, keepdims=True)
        exponential = np.exp(shifted)
        probability = exponential/exponential.sum(axis=1, keepdims=True)
        error = probability.copy()
        error[np.arange(len(train_labels)), train_labels] -= 1
        loss = cross_entropy(logits, train_labels)+.5*regularization*np.sum(weight*weight)
        gradient = train.T@error/len(train_labels)+regularization*weight
        return float(loss), gradient.ravel()

    fit_start = time.perf_counter()
    fit = minimize(objective, np.zeros(np.prod(shape)), jac=True, method="L-BFGS-B",
                   options=dict(maxiter=2000, gtol=1e-8, ftol=1e-13, maxls=50))
    fit_seconds = time.perf_counter()-fit_start
    head = fit.x.reshape(shape)
    train_logits, validation_logits = train@head, validation@head
    report = dict(
        original_feature_dimension=train_phi.shape[1], retained_rank=int(np.sum(keep)),
        standardized_singular_values=singular.tolist(),
        standardized_feature_condition=float(singular[0]/singular[-1]),
        whitening_seconds=whitening_seconds, head_fit_seconds=fit_seconds,
        optimizer_success=bool(fit.success), optimizer_message=str(fit.message),
        iterations=int(fit.nit), function_evaluations=int(fit.nfev),
        final_gradient_infinity_norm=float(abs(fit.jac).max()),
        regularized_fit_objective=float(fit.fun),
        train_cross_entropy=cross_entropy(train_logits, train_labels),
        train_accuracy=float(np.mean(train_logits.argmax(1)==train_labels)),
        validation_cross_entropy=cross_entropy(validation_logits, validation_labels),
        validation_accuracy=float(np.mean(validation_logits.argmax(1)==validation_labels)),
        head_parameter_count=int(head.size),
        raw_feature_linf_head_amplification=float(np.sum(abs((transform@head[:-1])/scale[:,None]),axis=0).max()),
    )
    return report, dict(center=center, scale=scale, whitening=transform, head=head,
                        validation_logits=validation_logits)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference-root", type=Path, default=REFERENCE)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((args.results/"PROTOCOL.json").read_text())
    for name in ("classifier.py", "train_classifier.py"):
        assert sha256(args.reference_root/name) == protocol["source_sha256"][name]
    data_path = args.reference_root/"data/pendigits_u8.npz"
    assert sha256(data_path) == protocol["source_sha256"]["data/pendigits_u8.npz"]
    with np.load(args.results/"split.npz", allow_pickle=False) as data:
        fit_indices = data["fit"].copy()
        validation_indices = data["validation"].copy()
    assert len(np.intersect1d(fit_indices, validation_indices)) == 0
    assert len(fit_indices) == protocol["train_count"]
    assert len(validation_indices) == protocol["validation_count"]
    with np.load(data_path, allow_pickle=False) as data:
        raw = data["train"].copy()
    train_x, train_labels = convert(raw[fit_indices])
    validation_x, validation_labels = convert(raw[validation_indices])
    model = load_reference(args.reference_root)
    reports = []
    cases = [(f"{pricing}_{seed}_initial", pricing) for seed in (85101, 85102)
             for pricing in ("live", "frozen")]
    cases.append(("live_85101_selected", "live"))
    for stem, pricing in cases:
        checkpoint = args.results/f"{stem}.npz"
        with np.load(checkpoint, allow_pickle=False) as data:
            params = {k:data[k].copy() for k in data.files}
        if stem.endswith("selected"):
            history = json.loads((args.results/"live_85101_fit.json").read_text())
            assert history["selected_epoch"] == 40
        net = model.Network(pricing=pricing)
        start = time.perf_counter()
        train_phi = feature_forward(net, params, train_x)
        validation_phi = feature_forward(net, params, validation_x)
        feature_seconds = time.perf_counter()-start
        report, artifact = fit_probe(train_phi, validation_phi, train_labels, validation_labels)
        report.update(name=stem, feature_extraction_seconds=feature_seconds,
                      checkpoint_sha256=sha256(checkpoint))
        np.savez_compressed(args.output/f"{stem}_diagnostic_head.npz", **artifact)
        reports.append(report)
        print(json.dumps(report), flush=True)
    start = time.perf_counter()
    train_raw = raw[fit_indices, :16].astype(float)/100
    validation_raw = raw[validation_indices, :16].astype(float)/100
    feature_seconds = time.perf_counter()-start
    report, artifact = fit_probe(train_raw, validation_raw, train_labels, validation_labels)
    report.update(name="raw_coordinates_16", feature_extraction_seconds=feature_seconds)
    np.savez_compressed(args.output/"raw_coordinates_16_diagnostic_head.npz", **artifact)
    reports.append(report)
    print(json.dumps(report), flush=True)
    result = dict(
        scope="Fixed-feature convex-head diagnostic; original fit/validation only; no official test access or original checkpoint mutation",
        protocol=json.loads((HERE/"FIXED_HEAD_PROTOCOL.json").read_text()),
        train_count=len(fit_indices), validation_count=len(validation_indices), cases=reports,
        source_sha256={
            "fixed_head_diagnostic.py":sha256(__file__),
            "FIXED_HEAD_PROTOCOL.json":sha256(HERE/"FIXED_HEAD_PROTOCOL.json"),
            "classifier.py":sha256(args.reference_root/"classifier.py"),
            "train_classifier.py":sha256(args.reference_root/"train_classifier.py"),
            "data":sha256(data_path), "split":sha256(args.results/"split.npz"),
        },
    )
    (args.output/"RESULT.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
