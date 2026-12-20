"""Independent arithmetic; no repository imports, data generation or alpha fit.

Basic probability/calibration oracles were retained from the prior independently
validated review, before this macro-replay runner was implemented.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def close(actual, expected, message, atol=1e-11, rtol=1e-12):
    a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
    require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), message+": shape/finite")
    error = float(np.max(np.abs(a-b))) if a.size else 0.0
    require(np.all(np.abs(a-b) <= atol+rtol*np.abs(b)), message+": numerical mismatch")
    return error

def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def canonical_digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()

def load_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}

def sigmoid(values):
    values = np.asarray(values, dtype=np.float64)
    result = np.empty_like(values)
    positive = values >= 0
    result[positive] = 1/(1+np.exp(-values[positive]))
    small = np.exp(values[~positive])
    result[~positive] = small/(1+small)
    return result

def inputs(margin, labels):
    margin, labels = np.asarray(margin, dtype=np.float64), np.asarray(labels)
    require(margin.ndim == 1 and margin.size and margin.shape == labels.shape, "nonempty binary prediction vector")
    require(np.isfinite(margin).all() and np.isin(labels, (0, 1)).all(), "finite margins and binary labels")
    return margin, labels.astype(np.float64, copy=False)

def mean_nonnegative(values):
    values = np.asarray(values, dtype=np.float64)
    maximum = float(np.max(values))
    if maximum == 0:
        return 0.0
    return maximum * (math.fsum(float(value/maximum) for value in values)/len(values))

def scores(margin, labels):
    margin, labels = inputs(margin, labels)
    probability = sigmoid(margin)
    signed = margin*(1-2*labels)
    losses = np.maximum(signed, 0)+np.log1p(np.exp(-np.abs(signed)))
    return dict(nll=mean_nonnegative(losses), error=float(np.mean((margin > 0) != labels)),
                brier=float(np.mean((probability-labels)**2)))

def calibration_diagnostics(margin, labels):
    margin, labels = inputs(margin, labels)
    probability = sigmoid(margin)
    confidence = np.maximum(probability, 1-probability)
    correct = (margin > 0) == labels
    indexes = np.minimum(np.floor(10*confidence).astype(int), 9)
    bins, ece = [], 0.0
    for index in range(10):
        selected = indexes == index
        n = int(selected.sum())
        if n:
            conf, acc = float(np.mean(confidence[selected])), float(np.mean(correct[selected]))
            bins.append(dict(bin=index, rows=n, confidence=conf, accuracy=acc))
            ece += n/len(labels)*abs(conf-acc)
    return dict(ece=ece, bins=bins, rows=len(labels), accuracy=float(np.mean(correct)),
                confidence=float(np.mean(confidence)), confidence_minus_accuracy=float(np.mean(confidence)-np.mean(correct)))

def context_features26(episodes):
    episodes = np.asarray(episodes, dtype=np.float64)
    require(episodes.ndim == 3 and len(episodes) and episodes.shape[1:] == (6, 5)
            and np.isfinite(episodes).all(), "full finite observed sequence")
    context = episodes[:, 0, 2:]
    require(np.isin(context, (0, 1)).all() and np.all(context.sum(axis=1) == 1)
            and np.all(context[:, 2] == 0), "public contexts 0/1 only")
    require(np.array_equal(episodes[:, :, 2:], np.repeat(context[:, None, :], 6, axis=1)), "context constant through episode")
    raw = np.column_stack((np.ones(len(episodes)), episodes[:, :, :2].reshape(len(episodes), 12)))
    # Directly form the two context products, independent of source indexed writes.
    return np.column_stack((raw*context[:, 0, None], raw*context[:, 1, None]))

def normalized_derivative(alpha, margin, labels):
    scale = float(np.max(np.abs(margin)))
    if scale == 0:
        return 0.0
    wrong_signed = (1-2*labels)*margin
    terms = wrong_signed/scale*sigmoid(alpha*wrong_signed)
    return math.fsum(float(value) for value in terms)/len(terms)

def verify_alpha_receipt(margin, labels, receipt, maximum_iterations=64):
    margin, labels = inputs(margin, labels)
    scale, maximum_error = float(np.max(np.abs(margin))), 0.0
    close(receipt["normalized_derivative_scale"], scale, "calibration margin scale")
    trace = receipt["search_trace"]
    for entry in trace:
        require(0 <= entry["alpha"] <= 1, "derivative outside permitted alpha range")
        derivative = normalized_derivative(entry["alpha"], margin, labels)
        maximum_error = max(maximum_error, close(entry["normalized_derivative"], derivative, "independent normalized derivative", atol=1e-13))
    lo, hi, iterations = 0.0, 1.0, 0
    if scale == 0:
        require(not trace, "all-zero margin derivative trace")
        hi, location = 0.0, "all_zero_margins"
    else:
        require(len(trace) >= 2 and trace[0]["alpha"] == 0 and trace[1]["alpha"] == 1, "both endpoint derivatives")
        d0, d1 = trace[0]["normalized_derivative"], trace[1]["normalized_derivative"]
        if d0 >= 0:
            hi, location = 0.0, "lower_boundary"
            require(len(trace) == 2, "unexpected lower-boundary search")
        elif d1 <= 0:
            lo, location = 1.0, "upper_boundary"
            require(len(trace) == 2, "unexpected upper-boundary search")
        else:
            location = "interior"
            for entry in trace[2:]:
                midpoint = (lo+hi)/2
                require(entry["alpha"] == midpoint and midpoint not in (lo, hi), "bisection query order")
                derivative = entry["normalized_derivative"]
                iterations += 1
                if derivative == 0:
                    lo = hi = midpoint
                elif derivative < 0:
                    lo = midpoint
                else:
                    hi = midpoint
            require(iterations <= maximum_iterations, "calibration iteration cap")
            require(iterations == maximum_iterations or lo == hi or (lo+hi)/2 in (lo, hi), "unexplained early bisection stop")
    require(receipt["location"] == location and receipt["bisection_iterations"] == iterations
            and receipt["bracket"] == [lo, hi], "calibration bracket certificate")
    candidates = receipt["candidate_losses"]
    require([entry["alpha"] for entry in candidates] == sorted({0.0, 1.0, lo, hi}), "complete calibrated candidate set including uniform")
    for entry in candidates:
        maximum_error = max(maximum_error, close(entry["nll"], scores(entry["alpha"]*margin, labels)["nll"], "independent calibration candidate BCE"))
    selected = min(candidates, key=lambda row: (row["nll"], row["alpha"]))
    require(receipt["alpha"] == selected["alpha"], "calibration selection and tie rule")
    maximum_error = max(maximum_error, close(receipt["calibration_nll"], selected["nll"], "selected calibration BCE"),
                        close(receipt["uniform_nll"], math.log(2), "uniform endpoint BCE"),
                        close(receipt["raw_nll"], scores(margin, labels)["nll"], "raw endpoint BCE"))
    require(receipt["calibration_nll"] <= math.log(2)+1e-12, "uniform fallback absent from measured minimum")
    return dict(alpha=receipt["alpha"], boundary=location, iterations=iterations,
                maximum_metric_error=maximum_error, derivative_queries=len(trace), candidate_loss_queries=len(candidates),
                calibration_nll=selected["nll"], raw_nll=receipt["raw_nll"], uniform_nll=receipt["uniform_nll"],
                scope="Verifies stored queries and candidate scores with independent arithmetic; no alpha refit or confirmation-based choice.")


def parameter_digest(value):
    value = np.asarray(value)
    shape = list(value.shape) if value.ndim else [1]
    meta = json.dumps([value.dtype.str, shape], separators=(",", ":"))
    return hashlib.sha256(meta.encode() + b"\0" + value.tobytes(order="C")).hexdigest()


def pair_identity(values, config):
    return canonical_digest({"config": config, "arrays": {
        key: parameter_digest(value) for key, value in values.items()}})


def mem_features(episodes):
    context_features26(episodes)
    first = episodes[:, 0, :]
    cross = np.column_stack([first[:, a] * first[:, b]
                             for a in (2, 3, 4) for b in (0, 1)])
    return np.column_stack((first, cross))


def composed_margin(episodes, values):
    """Independent reset-per-episode GRU forward from plain retained arrays."""
    x = np.asarray(episodes, dtype=np.float64)
    features = mem_features(x)
    weights = {key.split("__", 1)[1]: value for key, value in values.items()
               if key.startswith("pred_params__")}
    h = np.zeros((len(x), 6), dtype=np.float64)
    for frame in np.moveaxis(x, 1, 0):
        z = sigmoid(np.einsum("ij,jk->ik", frame, weights["Wz"]) +
                    np.einsum("ij,jk->ik", h, weights["Uz"]) + weights["bz"])
        r = sigmoid(np.einsum("ij,jk->ik", frame, weights["Wr"]) +
                    np.einsum("ij,jk->ik", h, weights["Ur"]) + weights["br"])
        proposed = np.tanh(np.einsum("ij,jk->ik", frame, weights["Wn"]) +
                           np.einsum("ij,jk->ik", r*h, weights["Un"]) + weights["bn"])
        h = h*(1-z) + proposed*z
    head = np.column_stack((h, np.zeros(len(h))))
    q = np.tanh(np.einsum("ij,jk->ik", head, weights["Wh"]) + weights["bh"])
    q = np.einsum("ij,jk->ik", q, weights["Wy"]) + weights["by"]
    m = np.einsum("ij,jk->ik", features, values["mem_weight"]) + values["mem_bias"]
    logits = m + q
    return logits[:, 1] - logits[:, 0]


def weighted_replay(episodes, labels, parent, retained, trace, weights):
    """Expected GD trajectory from already released rows, without new samples."""
    x = context_features26(episodes)
    y = np.asarray(labels, dtype=np.float64)
    a = np.asarray(weights, dtype=np.float64)
    a = (a / a.max()) / (a / a.max()).sum()
    ridge = 0.1
    bound = 0.25*math.fsum(float(w)*math.fsum(float(z*z) for z in row)
                           for w, row in zip(a, x, strict=True)) + ridge
    error = max(close(bound, trace["smoothness_bound"], "independent weighted smoothness"),
                close(1/bound, trace["learning_rate"], "independent weighted step"))
    beta = np.asarray(parent, dtype=np.float64).copy()
    require(parameter_digest(beta) == trace["source"], "actual warm-start identity")
    observed, predicted, gradients = [], [], []
    for step in range(len(trace["iterations"])+1):
        margin = np.einsum("ij,j->i", x, beta)
        signs = 1-2*y
        signed = signs*margin
        losses = np.maximum(signed, 0)+np.log1p(np.exp(-np.abs(signed)))
        loss = math.fsum(float(w*v) for w, v in zip(a, losses, strict=True))
        objective = loss + ridge/2*math.fsum(float(v*v) for v in beta)
        predicted.append(objective)
        if step == len(trace["iterations"]):
            expected = trace["final"]
            error = max(error, close(loss, expected["prediction_loss"], "final prediction loss"),
                        close(objective, expected["objective"], "final regularized J"))
            observed.append(expected["objective"])
            break
        expected = trace["iterations"][step]
        residual = a*signs*sigmoid(signed)
        gradient = np.einsum("ij,i->j", x, residual) + ridge*beta
        squared = math.fsum(float(v*v) for v in gradient)
        error = max(error, close(loss, expected["prediction_loss"], "trace prediction loss"),
                    close(objective, expected["objective"], "trace regularized J"),
                    close(squared, expected["gradient_squared"], "trace weighted gradient norm"))
        require(expected["step"] == step, "sequential ordinary update indices")
        observed.append(expected["objective"])
        gradients.append(squared)
        beta -= gradient/bound
    error = max(error, close(beta, retained, "independently reconstructed final beta"))
    require(parameter_digest(retained) == trace["result"] == trace["final"]["parameter_sha256"],
            "retained terminal identity")
    require(max(np.diff(observed)) <= 1e-10, "regularized J descent from actual source")
    return {"maximum_error": error, "updates": len(trace["iterations"]),
            "initial_objective": predicted[0], "final_objective": predicted[-1],
            "final_beta_maximum_error": float(np.max(np.abs(beta-retained))),
            "initialization": "provided saved source; not a universal zero-state claim",
            "scope": "independent expected trajectory; intermediate parameters were not directly observed"}
