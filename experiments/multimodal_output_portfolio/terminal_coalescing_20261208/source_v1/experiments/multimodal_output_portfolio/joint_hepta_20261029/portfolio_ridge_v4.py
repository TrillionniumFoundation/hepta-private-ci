"""Versioned 5/41-output public risk regressors for paid online selection.

Only numeric public feature matrices enter prediction. Parent Q5 imports are
explicit numeric transfers, not restoration of the parent's execution profile.
"""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

from .sampled_branch_predictor_v3 import array_sha, load_head as load_parent_q5


SCHEMA = "hepta.public-portfolio-risk-ridge.v4"
RIDGE = .001
OUTPUT_COUNTS = (5, 41)


def _matrix(value, width=None):
    if (type(value) is not np.ndarray or value.dtype != np.float64 or value.ndim != 2
            or not value.shape[0] or not value.shape[1] or not np.isfinite(value).all()
            or (width is not None and value.shape[1] != width)):
        raise ValueError("An owned numeric-interface float64 matrix of the exact width is required")
    return value


def _source_sha():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _pin(value):
    return type(value) is str and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


@dataclass(frozen=True, slots=True)
class PortfolioRidgeV4:
    mean: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    intercept: np.ndarray
    training_rows: int
    outputs: int
    ridge: float = RIDGE
    origin_json: str = '{"kind":"v4_fit"}'

    def __post_init__(self):
        if type(self.outputs) is not int or self.outputs not in OUTPUT_COUNTS:
            raise ValueError("The output count must explicitly be 5 or 41")
        width = len(self.mean)
        if (width < 1 or type(self.training_rows) is not int or self.training_rows < 2
                or not np.isfinite(self.ridge) or self.ridge <= 0 or type(self.origin_json) is not str
                or len(self.origin_json) > 8192 or not isinstance(json.loads(self.origin_json), dict)):
            raise ValueError("Invalid public portfolio fit/provenance contract")
        for name, shape in (("mean", (width,)), ("scale", (width,)),
                            ("weights", (width, self.outputs)), ("intercept", (self.outputs,))):
            value = getattr(self, name)
            if type(value) is not np.ndarray or value.dtype != np.float64 or value.shape != shape or not np.isfinite(value).all():
                raise ValueError("Public portfolio parameters must be finite numeric arrays of the declared shapes")
            owned = np.array(value, dtype=np.float64, copy=True); owned.setflags(write=False)
            object.__setattr__(self, name, owned)
        if not (self.scale > 0).all():
            raise ValueError("Public feature scales must be strictly positive")
        object.__setattr__(self, "origin_json", json.dumps(json.loads(self.origin_json), sort_keys=True, separators=(",", ":")))

    @property
    def feature_width(self):
        return len(self.mean)

    def predict(self, public_features):
        features = _matrix(public_features, self.feature_width)
        values = ((features - self.mean) / self.scale) @ self.weights + self.intercept
        if not np.isfinite(values).all():
            raise ValueError("A prediction overflow is a retained request failure, never a dropped row")
        return values

    def receipt(self):
        return {"schema": SCHEMA, "outputs": self.outputs, "feature_width": self.feature_width,
            "training_rows": self.training_rows, "ridge": self.ridge, "origin": json.loads(self.origin_json),
            "implementation_sha256": _source_sha(),
            "parameter_sha256": {name: array_sha(getattr(self, name)) for name in ("mean", "scale", "weights", "intercept")},
            "objective": "mean_row_sum_output_squared_error_plus_ridge_weight_norm_squared",
            "intercept_penalized": False, "source_id_target_and_future_are_predict_inputs": False,
            "numeric_feature_provenance_requires_closed_runtime": True,
            "negative_predictions_clipped": False, "tie_rule": "first_canonical_output"}


def fit_portfolio_ridge(public_features, terminal_risk_moments, *, ridge=RIDGE):
    features = _matrix(public_features); labels = _matrix(terminal_risk_moments)
    outputs = labels.shape[1]
    if (outputs not in OUTPUT_COUNTS or len(features) != len(labels) or len(features) < 2
            or not (labels > 0).all() or not np.isfinite(ridge) or ridge <= 0):
        raise ValueError("Every public row requires the complete positive 5/41-output risk population")
    mean, scale = features.mean(0), features.std(0, ddof=0)
    constant = np.all(features == features[0], axis=0)
    mean[constant] = features[0, constant]; scale = np.where(constant | (scale == 0.), 1., scale)
    x = (features - mean) / scale; intercept = labels.mean(0); y = labels - intercept
    n, width = x.shape
    if width > n:
        weights = x.T @ np.linalg.solve(x @ x.T + n * ridge * np.eye(n), y)
    else:
        weights = np.linalg.solve(x.T @ x + n * ridge * np.eye(width), x.T @ y)
    return PortfolioRidgeV4(mean, scale, weights, intercept, n, outputs, float(ridge))


def portfolio_source_cross_validation(public_features, terminal_risk_moments, source_ids, *, folds=4):
    features, labels = _matrix(public_features), _matrix(terminal_risk_moments)
    ids = np.asarray(source_ids)
    if (len(features) != len(labels) or labels.shape[1] not in OUTPUT_COUNTS or ids.ndim != 1
            or len(ids) != len(features) or not np.issubdtype(ids.dtype, np.integer) or (ids < 0).any()
            or type(folds) is not int or folds < 2):
        raise ValueError("Source IDs are separate grouping metadata over a complete output population")
    predictions = np.empty_like(labels); fold_fixed = np.empty(len(features), dtype=np.int64); receipts = []
    for fold in range(folds):
        held = ids % folds == fold
        if not held.any() or (~held).sum() < 2:
            raise ValueError("Every prespecified source fold must have fitting and held-out observations")
        head = fit_portfolio_ridge(features[~held], labels[~held])
        predictions[held] = head.predict(features[held]); fold_fixed[held] = int(labels[~held].mean(0).argmin())
        receipts.append({"fold": fold, "fit_sources": sorted(set(ids[~held].tolist())),
                         "held_sources": sorted(set(ids[held].tolist())), "head": head.receipt()})
    source_mse = [float(np.square(predictions[ids == source] - labels[ids == source]).mean()) for source in sorted(set(ids.tolist()))]
    return {"predictions": predictions, "actions": predictions.argmin(1), "fold_fixed_actions": fold_fixed,
            "fold_receipts": receipts, "source_mse": source_mse, "source_rmse": float(np.sqrt(np.mean(source_mse))),
            "outputs": labels.shape[1], "negative_predictions": int((predictions < 0).sum()),
            "source_ids_are_feature_coordinates": False, "hyperparameter_selection": False}


def import_q5_head(directory, parent_receipt, *, parent_train_freeze_sha256):
    if not _pin(parent_train_freeze_sha256):
        raise ValueError("Explicit parent TRAIN-seal provenance is required for a Q5 numeric import")
    parent = load_parent_q5(directory, parent_receipt)
    origin = {"kind": "explicit_parent_q5_numeric_import", "parent_schema": parent_receipt["schema"],
              "parent_parameters_file_sha256": parent_receipt["parameters_file_sha256"],
              "parent_train_freeze_sha256": parent_train_freeze_sha256, "old_execution_profile_restored": False}
    imported = PortfolioRidgeV4(parent.mean, parent.scale, parent.weights, parent.intercept,
                                parent.training_rows, 5, parent.ridge, json.dumps(origin))
    if imported.receipt()["parameter_sha256"] != parent_receipt["parameter_sha256"]:
        raise ValueError("Parent Q5 numerical values changed during explicit import")
    return imported


def save_portfolio_head(directory, head):
    if type(head) is not PortfolioRidgeV4:
        raise ValueError("Only the closed V4 regressor type may be serialized")
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    path = directory / "PARAMETERS.npz"
    np.savez(path, **{name: getattr(head, name) for name in ("mean", "scale", "weights", "intercept")})
    receipt = {**head.receipt(), "parameters_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (directory / "HEAD.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return receipt


def load_portfolio_head(directory, expected_receipt):
    directory = Path(directory); receipt = json.loads((directory / "HEAD.json").read_text())
    if (receipt != expected_receipt or receipt.get("schema") != SCHEMA
            or receipt.get("implementation_sha256") != _source_sha()):
        raise ValueError("Frozen policy head/source schema changed")
    path = directory / "PARAMETERS.npz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != receipt["parameters_file_sha256"]:
        raise ValueError("Frozen policy array bytes changed")
    with np.load(path, allow_pickle=False) as arrays:
        if set(arrays.files) != {"mean", "scale", "weights", "intercept"}:
            raise ValueError("Unexpected arrays in the public portfolio head")
        result = PortfolioRidgeV4(*(arrays[name] for name in ("mean", "scale", "weights", "intercept")),
            receipt["training_rows"], receipt["outputs"], receipt["ridge"], json.dumps(receipt["origin"]))
    if result.receipt() != {key: value for key, value in receipt.items() if key != "parameters_file_sha256"}:
        raise ValueError("Frozen policy semantic array identities changed")
    return result
