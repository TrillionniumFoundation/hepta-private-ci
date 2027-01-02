"""The preregistered direct field fit, baselines, decoding, and fit counters."""
import math
import numpy as np
import scipy.linalg
from scipy.special import logsumexp
from sklearn.svm import SVC

METHODS = ("shared_field", "linear_ridge", "rbf_svc", "unnormalized_rbf")


class SvdCounter:
    """Count actual NumPy/SciPy SVD calls during one explicit operation scope."""
    def __enter__(self):
        self.counts = {"numpy_attempted": 0, "numpy_completed": 0,
                       "scipy_attempted": 0, "scipy_completed": 0}
        self.originals = []
        for library, name in ((np.linalg, "numpy"), (scipy.linalg, "scipy")):
            original = library.svd
            self.originals.append((library, original))
            def counted(*args, _original=original, _name=name, **kwargs):
                self.counts[_name + "_attempted"] += 1
                result = _original(*args, **kwargs)
                self.counts[_name + "_completed"] += 1
                return result
            library.svd = counted
        return self

    def __exit__(self, *args):
        for library, original in self.originals:
            library.svd = original


def kernel(x, centers, variance):
    diff = x[:, None, :] - centers[None, :, :]
    values = np.exp(-np.einsum("nkd,nkd->nk", diff, diff) / (2 * variance))
    if not np.isfinite(values).all():
        raise ValueError("nonfinite RBF features")
    return values


def normal_check(phi, target, readout, ridge, limit):
    normal = phi.T @ phi / len(phi) + ridge * np.eye(phi.shape[1])
    rhs = phi.T @ target / len(phi)
    residual = normal @ readout - rhs
    denominator = np.linalg.norm(normal) * np.linalg.norm(readout) + np.linalg.norm(rhs)
    relative = float(np.linalg.norm(residual) / max(float(denominator), np.finfo(float).tiny))
    if not math.isfinite(relative) or relative > limit:
        raise ValueError(f"normal-equation residual exceeds limit: {relative}")
    return {"relative_normal_equation_residual": relative,
            "normal_equation_residual_limit": limit,
            "weighted_data_half_mse": float(np.sum((phi @ readout - target) ** 2) / (2 * len(phi))),
            "readout_l2": float(np.linalg.norm(readout))}


def solve_ridge(phi, target, ridge, limit):
    scale = math.sqrt(len(phi))
    u, singular, vt = np.linalg.svd(phi / scale, full_matrices=False)
    readout = vt.T @ ((singular / (singular ** 2 + ridge))[:, None] * (u.T @ (target / scale)))
    return readout, normal_check(phi, target, readout, ridge, limit)


def geometry(protocol, scale, multiplier):
    nominal = multiplier * scale ** 2
    ell2 = nominal / 2
    sigma = math.sqrt(nominal / 2)
    nu = sigma ** 2
    horizon = protocol["geometry"]["horizon"]
    return {"nominal_initial_variance": nominal, "ell2": ell2, "sigma": sigma,
            "nu": nu, "horizon": horizon, "actual_initial_variance": ell2 + sigma ** 2 * horizon}


def grid(protocol):
    for count in protocol["centers"]["counts"]:
        for multiplier in protocol["geometry"]["initial_variance_multipliers"]:
            for ridge in protocol["shared_field"]["ridge"]:
                yield "shared_field", {"centers": count, "variance_multiplier": multiplier, "ridge": ridge}
    for ridge in protocol["baselines"]["linear_ridge"]["ridge"]:
        yield "linear_ridge", {"ridge": ridge}
    for c in protocol["baselines"]["rbf_svc"]["C"]:
        for multiplier in protocol["geometry"]["initial_variance_multipliers"]:
            yield "rbf_svc", {"C": c, "variance_multiplier": multiplier}
    for count in protocol["centers"]["counts"]:
        for multiplier in protocol["geometry"]["initial_variance_multipliers"]:
            for ridge in protocol["baselines"]["unnormalized_rbf"]["ridge"]:
                yield "unnormalized_rbf", {"centers": count, "variance_multiplier": multiplier, "ridge": ridge}


def fit_candidate(method, params, protocol, z, target, labels, all_centers, scale, field_module):
    limit = protocol["numerical"]["relative_normal_equation_residual_limit"]
    if method == "linear_ridge":
        x_mean, y_mean = z.mean(axis=0), target.mean(axis=0)
        readout, report = solve_ridge(z - x_mean, target - y_mean, params["ridge"], limit)
        return {"readout": readout, "intercept": y_mean - x_mean @ readout}, report
    geom = geometry(protocol, scale, params["variance_multiplier"])
    if method == "rbf_svc":
        options = protocol["baselines"]["rbf_svc"]
        model = SVC(C=params["C"], kernel="rbf", gamma=1 / (2 * geom["actual_initial_variance"]),
                    probability=options["probability"], decision_function_shape=options["decision_function_shape"],
                    break_ties=options["break_ties"], tol=options["tol"], max_iter=options["max_iter"],
                    cache_size=options["cache_size_mib"])
        model.fit(z, labels)
        if model.fit_status_ != 0 or model.classes_.tolist() != protocol["dataset"]["classes"]:
            raise ValueError("SVC did not converge or training classes differ")
        return model, {"geometry": geom, "solver": "libsvm C-SVC",
                       "fit_status": int(model.fit_status_), "pairwise_iterations": model.n_iter_.tolist(),
                       "support_vectors_per_class": model.n_support_.tolist(),
                       "neural_backward_calls": 0, "gradient_optimizer_steps": None}
    centers = all_centers[:params["centers"]]
    if method == "unnormalized_rbf":
        phi = kernel(z, centers, geom["actual_initial_variance"])
        readout, report = solve_ridge(phi, target, params["ridge"], limit)
        return {"centers": centers, "variance": geom["actual_initial_variance"],
                "readout": readout}, {**report, "geometry": geom}
    if method != "shared_field":
        raise ValueError("unknown method")
    field = field_module.GaussianField(centers, np.ones(len(centers)), np.zeros((len(centers), 10)),
                geom["ell2"], geom["sigma"], geom["nu"], geom["horizon"])
    candidate, report = field_module.fit_readout(field, z, target, params["ridge"])
    return candidate, {"fit_readout": report, "geometry": geom}


def audit_candidate(method, model, params, protocol, z, target):
    if method != "shared_field":
        return {"normal_equation_checked_within_fit": method != "rbf_svc"}
    phi = model.features(0.0, z)
    report = normal_check(phi, target, model.readout, params["ridge"],
                          protocol["numerical"]["relative_normal_equation_residual_limit"])
    explicit = kernel(z[:8], model.centers, model.ell2 + model.sigma ** 2 * model.horizon)
    explicit /= explicit.sum(axis=1, keepdims=True)
    if not np.isfinite(explicit).all():
        raise ValueError("normalized explicit field features are nonfinite")
    difference = float(np.max(np.abs(phi[:8] - explicit)))
    if not math.isfinite(difference) or difference > protocol["numerical"]["field_feature_formula_check_absolute_limit"]:
        raise ValueError("normalized field formula disagrees")
    return {**report, "field_feature_formula_max_abs": difference, "formula_rows": 8}


def scores(method, model, z):
    if method == "shared_field":
        result = model.evaluate(0.0, z)["semantic_u"]
    elif method == "rbf_svc":
        result = model.decision_function(z)
    elif method == "linear_ridge":
        result = z @ model["readout"] + model["intercept"]
    elif method == "unnormalized_rbf":
        result = kernel(z, model["centers"], model["variance"]) @ model["readout"]
    else:
        raise ValueError("unknown method")
    if result.shape != (len(z), 10) or not np.isfinite(result).all():
        raise ValueError("invalid model scores")
    return result


def selection_key(method, params, correct):
    if method in ("shared_field", "unnormalized_rbf"):
        return (-correct, params["centers"], -params["ridge"], -params["variance_multiplier"])
    if method == "linear_ridge":
        return (-correct, -params["ridge"])
    return (-correct, params["C"], -params["variance_multiplier"])


def decoded(raw_scores, temperature):
    scaled = raw_scores / temperature
    log_probabilities = scaled - logsumexp(scaled, axis=1, keepdims=True)
    probabilities = np.exp(log_probabilities)
    if not np.isfinite(log_probabilities).all() or not np.isfinite(probabilities).all():
        raise ValueError("nonfinite decoder output")
    return log_probabilities, probabilities


def calibrate(raw_scores, labels, temperatures):
    rows = []
    for temperature in temperatures:
        log_probabilities, _ = decoded(raw_scores, temperature)
        rows.append({"temperature": temperature,
                     "validation_nll": float(-np.mean(log_probabilities[np.arange(len(labels)), labels]))})
    winner = min(rows, key=lambda row: (row["validation_nll"], abs(math.log(row["temperature"])), -row["temperature"]))
    return winner["temperature"], rows


def metrics(raw_scores, labels, temperature):
    predictions = np.argmax(raw_scores, axis=1)
    log_probs, probs = decoded(raw_scores, temperature)
    correct = int(np.sum(predictions == labels))
    confusion = np.zeros((10, 10), dtype=np.int64)
    np.add.at(confusion, (labels, predictions), 1)
    return {"rows": len(labels), "correct": correct, "accuracy": correct / len(labels),
            "nll": float(-np.mean(log_probs[np.arange(len(labels)), labels])),
            "brier_sum": float(np.mean(np.sum(probs ** 2, axis=1) - 2 * probs[np.arange(len(labels)), labels] + 1)),
            "confusion_matrix_true_rows_predicted_columns": confusion.tolist()}, predictions, probs
