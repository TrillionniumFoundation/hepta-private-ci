"""Public-vector ridge predictors and whole-source cross validation.

Predictors accept numeric public vectors only: no source IDs, stream keys, row
objects, targets or observers. Source IDs are separate grouping metadata for
cross validation, never appended to features. This is a finite conditional-risk
regression diagnostic, not a certified value function or a deployed controller.
"""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np


SCHEMA = "hepta.sampled-innovation.public-ridge.v3"
RIDGE = .001


def array_sha(value):
    value = np.ascontiguousarray(value)
    digest = hashlib.sha256(str((value.dtype.str, value.shape)).encode())
    digest.update(value.tobytes())
    return digest.hexdigest()


def _matrix(value, *, width=None):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64 or value.ndim != 2
            or not value.shape[0] or (width is not None and value.shape[1] != width)
            or not np.isfinite(value).all()):
        raise ValueError("A finite nonempty float64 matrix with the declared width is required")
    return value


@dataclass(frozen=True)
class PublicRidge:
    mean: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    intercept: np.ndarray
    training_rows: int
    ridge: float = RIDGE

    def __post_init__(self):
        width = len(self.mean)
        for name, shape in (("mean", (width,)), ("scale", (width,)),
                            ("weights", (width, 5)), ("intercept", (5,))):
            source = getattr(self, name)
            if (not isinstance(source, np.ndarray) or source.dtype != np.float64
                    or source.shape != shape or not np.isfinite(source).all()):
                raise ValueError("Invalid finite public-ridge parameters")
            owned = np.array(source, dtype=np.float64, copy=True)
            owned.setflags(write=False)
            object.__setattr__(self, name, owned)
        if (width < 1 or not (self.scale > 0).all() or type(self.training_rows) is not int
                or self.training_rows < 2 or not np.isfinite(self.ridge) or self.ridge <= 0):
            raise ValueError("Invalid public-ridge fit contract")

    def predict(self, public_features):
        matrix = _matrix(public_features, width=len(self.mean))
        result = ((matrix - self.mean) / self.scale) @ self.weights + self.intercept
        if not np.isfinite(result).all():
            raise ValueError("Public prediction overflowed; no row may be silently dropped")
        return result

    def actions(self, public_features):
        # Canonical STOP/image/audio/video/text order also resolves exact ties.
        return self.predict(public_features).argmin(axis=1)

    def receipt(self):
        return {"schema": SCHEMA, "feature_width": len(self.mean), "outputs": 5,
                "training_rows": self.training_rows, "ridge": self.ridge,
                "parameter_sha256": {name: array_sha(getattr(self, name))
                                     for name in ("mean", "scale", "weights", "intercept")},
                "objective": "mean_over_rows_sum_over_five_outputs_squared_error_plus_lambda_weight_norm_squared",
                "intercept_penalized": False, "source_id_and_target_are_predict_inputs": False,
                "prediction_nonnegativity_claimed": False}


def fit_public_ridge(public_features, terminal_risk_moments, *, ridge=RIDGE):
    """Fit (1/n) sum_i ||X_i W+b-Y_i||² + ridge ||W||².

    Each row is one observed public prefix; its five labels average the frozen
    future repetitions, including late failures. No CAL normalizer is fitted.
    """
    features = _matrix(public_features)
    target = _matrix(terminal_risk_moments, width=5)
    if len(features) != len(target) or len(features) < 2 or not (target > 0).all():
        raise ValueError("Every public prefix needs five positive complete-population risk labels")
    if not np.isfinite(ridge) or ridge <= 0:
        raise ValueError("Ridge must be positive and finite")
    mean, scale = features.mean(axis=0), features.std(axis=0, ddof=0)
    constant = np.all(features == features[0], axis=0)
    # Repeated non-binary floats can have a rounded mean and a tiny numerical
    # std despite being exactly equal. Preserve the declared zero-variance rule.
    mean[constant] = features[0, constant]
    scale = np.where(constant | (scale == 0.), 1., scale)
    x = (features - mean) / scale
    intercept = target.mean(axis=0)
    y = target - intercept
    n, width = x.shape
    if width > n:
        coefficients = np.linalg.solve(x @ x.T + n * ridge * np.eye(n), y)
        weights = x.T @ coefficients
    else:
        weights = np.linalg.solve(x.T @ x + n * ridge * np.eye(width), x.T @ y)
    return PublicRidge(mean, scale, weights, intercept, n, float(ridge))


def source_cross_validation(public_features, terminal_risk_moments, source_ids, *, folds=4):
    """Predictions hold out all rows of each source; lambda is never selected."""
    features = _matrix(public_features); target = _matrix(terminal_risk_moments, width=5)
    source_ids = np.asarray(source_ids)
    if (source_ids.ndim != 1 or len(source_ids) != len(features) or len(target) != len(features)
            or not np.issubdtype(source_ids.dtype, np.integer) or (source_ids < 0).any()
            or type(folds) is not int or folds < 2):
        raise ValueError("Source grouping is separate nonnegative integer metadata")
    predictions = np.empty_like(target)
    fixed_actions = np.empty(len(features), dtype=np.int64)
    receipts = []
    for fold in range(folds):
        held = source_ids % folds == fold
        if not held.any() or (~held).sum() < 2:
            raise ValueError("Every prespecified fold needs held sources and enough fitting rows")
        head = fit_public_ridge(features[~held], target[~held])
        predictions[held] = head.predict(features[held])
        fixed_actions[held] = int(target[~held].mean(axis=0).argmin())
        receipts.append({"fold": fold, "fit_sources": sorted(set(source_ids[~held].tolist())),
                         "held_sources": sorted(set(source_ids[held].tolist())), "head": head.receipt()})
    sources = sorted(set(source_ids.tolist()))
    source_mse = [float(np.square(predictions[source_ids == source] - target[source_ids == source]).mean())
                  for source in sources]
    return {"predictions": predictions, "actions": predictions.argmin(axis=1),
            "fold_fixed_actions": fixed_actions, "fold_receipts": receipts,
            "source_ids_for_audit_only": sources, "source_mse": source_mse,
            "source_rmse": float(np.sqrt(np.mean(source_mse))),
            "negative_predictions": int((predictions < 0).sum()), "hyperparameter_selection": False}


def save_head(directory, head):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    parameters = directory / "PARAMETERS.npz"
    np.savez(parameters, **{name: getattr(head, name) for name in ("mean", "scale", "weights", "intercept")})
    receipt = {**head.receipt(), "parameters_file_sha256": hashlib.sha256(parameters.read_bytes()).hexdigest()}
    (directory / "HEAD.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return receipt


def load_head(directory, expected_receipt):
    directory = Path(directory)
    actual = json.loads((directory / "HEAD.json").read_text())
    if actual != expected_receipt or actual.get("schema") != SCHEMA:
        raise ValueError("Frozen public-head receipt changed")
    parameters = directory / "PARAMETERS.npz"
    if hashlib.sha256(parameters.read_bytes()).hexdigest() != actual["parameters_file_sha256"]:
        raise ValueError("Frozen public-head parameter bytes changed")
    with np.load(parameters, allow_pickle=False) as arrays:
        if set(arrays.files) != {"mean", "scale", "weights", "intercept"}:
            raise ValueError("Unexpected data in public predictor archive")
        head = PublicRidge(*(arrays[name] for name in ("mean", "scale", "weights", "intercept")),
                           actual["training_rows"], actual["ridge"])
    if any(head.receipt()[key] != value for key, value in actual.items() if key != "parameters_file_sha256"):
        raise ValueError("Frozen public-head parameter identity changed")
    return head
