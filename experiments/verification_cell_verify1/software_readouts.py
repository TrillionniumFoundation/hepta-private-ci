"""Training-only logistic heads and development-only affine calibration."""

import math

import numpy as np

from .model_heads import head_score, parameter_digest
from .model_protocol import digest


HEAD_CONFIG = {"seeds": [17, 29, 43], "epochs": 400, "step_size": 0.2, "l2": 0.002}
CALIBRATION_CONFIG = {"steps": 800, "step_size": 0.03, "l2": 0.002}


def fit_readouts(rows, base_sha256):
    if not rows or any(row["split"] != "train" for row in rows):
        raise ValueError("readouts require training sources only")
    if len({row["task_id"] for row in rows}) != len(rows):
        raise ValueError("duplicate training task")
    x = np.asarray([row["features"] for row in rows], dtype=np.float64)
    y = np.asarray([row["target"][0] for row in rows], dtype=np.float64)
    if x.ndim != 2 or not np.isfinite(x).all() or set(y.tolist()) != {0.0, 1.0}:
        raise ValueError("finite features and both actual outcome classes required")
    mean = x.mean(axis=0)
    scale = x.std(axis=0)
    scale = np.where(scale > 1e-8, scale, 1.0) * math.sqrt(x.shape[1])
    x = (x-mean)/scale
    groups = sorted({row["source_group"] for row in rows})
    heads = []
    for seed in HEAD_CONFIG["seeds"]:
        rng = np.random.default_rng(seed)
        sampled = rng.choice(groups, len(groups), replace=True).tolist()
        weights = np.asarray([sampled.count(row["source_group"]) for row in rows], dtype=np.float64)
        weights /= weights.sum()
        w, bias = rng.normal(0, 0.001, x.shape[1]), 0.0
        for _ in range(HEAD_CONFIG["epochs"]):
            p = 1/(1+np.exp(-np.clip(x@w+bias, -40, 40)))
            residual = weights*(p-y)
            w -= HEAD_CONFIG["step_size"]*(x.T@residual+HEAD_CONFIG["l2"]*w)
            bias -= HEAD_CONFIG["step_size"]*residual.sum()
        head = dict(kind="trained_frozen_feature_logistic_readout", base_sha256=base_sha256,
                    seed=seed, config=HEAD_CONFIG, training_data_sha256=digest(rows),
                    training_source_groups=groups, bootstrap_source_groups=sampled,
                    feature_count=x.shape[1], mean=mean.tolist(), scale=scale.tolist(),
                    coefficients=w.tolist(), bias=float(bias), base_weights_updated=False)
        head["parameters_sha256"] = parameter_digest(head)
        head["adapter_sha256"] = digest(head)
        heads.append(head)
    return heads


def readout_predictions(heads, row, base_sha256):
    return [head_score(head, row["features"], base_sha256) for head in heads]


def fit_calibration(scores, targets, source_groups):
    if len(scores) != len(targets) or len(scores) != len(source_groups) or not scores:
        raise ValueError("calibration observations must align")
    p, y = np.asarray(scores, dtype=np.float64), np.asarray(targets, dtype=np.float64)
    if not np.isfinite(p).all() or not ((0 <= p) & (p <= 1)).all() or not set(y) <= {0.0, 1.0}:
        raise ValueError("invalid calibration scores or outcomes")
    p = np.clip(p, 1e-6, 1-1e-6)
    logits = np.log(p)-np.log1p(-p)
    slope, bias = 1.0, 0.0
    for _ in range(CALIBRATION_CONFIG["steps"]):
        residual = (1/(1+np.exp(-np.clip(slope*logits+bias, -40, 40)))-y)/len(y)
        slope = max(0.01, slope-CALIBRATION_CONFIG["step_size"]*(logits@residual+CALIBRATION_CONFIG["l2"]*(slope-1)))
        bias -= CALIBRATION_CONFIG["step_size"]*residual.sum()
    result = dict(slope=float(slope), bias=float(bias), config=CALIBRATION_CONFIG,
                  source_groups=sorted(set(source_groups)), data_sha256=digest([scores, targets, source_groups]))
    result["sha256"] = digest(result)
    return result


def calibrate(mapping, score):
    if digest({k: v for k, v in mapping.items() if k != "sha256"}) != mapping["sha256"]:
        raise ValueError("calibration mapping changed")
    p = min(1-1e-6, max(1e-6, score))
    logit = mapping["slope"]*(math.log(p)-math.log1p(-p))+mapping["bias"]
    return 1/(1+math.exp(-logit)) if logit >= 0 else math.exp(logit)/(1+math.exp(logit))


def binary_metrics(scores, targets):
    p, y = np.asarray(scores), np.asarray(targets)
    if not len(y):
        return {"n": 0}
    positive, negative = p[y == 1], p[y == 0]
    auc = float(np.mean((positive[:, None] > negative[None, :]) + 0.5*(positive[:, None] == negative[None, :]))) if len(positive) and len(negative) else None
    bounded = np.clip(p, 1e-6, 1-1e-6)
    return dict(n=len(y), brier=float(np.mean((p-y)**2)), auc=auc,
                log_loss=float(-np.mean(y*np.log(bounded)+(1-y)*np.log1p(-bounded))))
