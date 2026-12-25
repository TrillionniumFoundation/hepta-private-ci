"""Raw two-event features and the unchanged, guarded physical inverse."""

import time

import numpy as np
from scipy.special import erfc, expit, logsumexp

from affine_identification.inverse import invert


def raw_features(latent, protocol):
    populations = protocol["dimensions"]["populations"]
    latent = np.asarray(latent, dtype=np.float64)
    if latent.ndim != 2 or latent.shape[0] != 4 * populations:
        raise ValueError("latent must have four rows per population")
    lower = np.asarray(protocol["physical_box"]["lower"])[None, :, None]
    upper = np.asarray(protocol["physical_box"]["upper"])[None, :, None]
    physical = lower + (upper - lower) * expit(latent.reshape(populations, 4, -1))
    if not np.isfinite(physical).all() or np.any(physical <= lower) or np.any(physical >= upper):
        raise ValueError("floating-point sigmoid left the strict physical box")
    x, sigma, refractory, kappa = (physical[:, index] for index in range(4))
    horizon = protocol["physics"]["horizon"]
    reset = protocol["physics"]["reset_margin"]
    duration = horizon - refractory
    if np.any(refractory <= horizon / 2) or np.any(duration <= 0):
        raise ValueError("two-event open chart required")
    w = x / (sigma * np.sqrt(horizon))
    v = (x + reset) / (sigma * np.sqrt(duration))
    phi_w = np.exp(-0.5 * w * w) / np.sqrt(2 * np.pi)
    phi_v = np.exp(-0.5 * v * v) / np.sqrt(2 * np.pi)
    first_count = erfc(w / np.sqrt(2))
    call = kappa * x * x
    put = (1 - w * w) * first_count + 2 * w * phi_w
    mean = first_count + erfc(v / np.sqrt(2))
    rate = w * phi_w / horizon + v * phi_v / duration
    raw = np.stack((call, put, mean, rate), axis=1).reshape(4 * populations, -1)
    if not np.isfinite(raw).all():
        raise ValueError("nonfinite raw feature")
    return raw, physical


def forward(encoder, inputs, readout, bias, protocol):
    latent = encoder @ inputs
    raw, physical = raw_features(latent, protocol)
    logits = readout @ raw + bias[:, None]
    if not np.isfinite(logits).all():
        raise ValueError("nonfinite logits")
    return {"latent": latent, "physical": physical, "raw": raw, "logits": logits}


def metrics(logits, labels):
    logits, labels = np.asarray(logits), np.asarray(labels)
    if logits.ndim != 2 or not np.isfinite(logits).all():
        raise ValueError("finite logit matrix required")
    if labels.ndim != 1 or not np.issubdtype(labels.dtype, np.integer):
        raise ValueError("integer label vector required")
    classes, examples = logits.shape
    if labels.size != examples or examples == 0 or np.any(labels < 0) or np.any(labels >= classes):
        raise ValueError("label shape or range mismatch")
    losses = logsumexp(logits, axis=0) - logits[labels, np.arange(examples)]
    prediction = np.argmax(logits, axis=0)
    confusion = np.zeros((classes, classes), dtype=np.int64)
    np.add.at(confusion, (labels, prediction), 1)
    denominator = confusion.sum(axis=0) + confusion.sum(axis=1)
    f1 = np.divide(2 * np.diag(confusion), denominator,
                   out=np.zeros(classes), where=denominator != 0)
    return {"mean_ce": float(losses.mean()), "accuracy": float(np.mean(prediction == labels)),
            "macro_f1": float(f1.mean()), "confusion": confusion.tolist()}, losses, prediction


def inverse_target(raw, protocol, ledger):
    populations = protocol["dimensions"]["populations"]
    lower = np.asarray(protocol["physical_box"]["lower"])
    upper = np.asarray(protocol["physical_box"]["upper"])
    recovered = np.zeros((populations, 4, raw.shape[1]), dtype=np.float64)
    available = np.zeros((populations, raw.shape[1]), dtype=bool)
    latent = np.zeros_like(raw)
    records = []
    for sample in range(raw.shape[1]):
        for group in range(populations):
            started = time.perf_counter()
            ledger.count("inverse_attempts")
            observation = raw[4 * group:4 * group + 4, sample]
            record = {"sample": sample, "population": group, "physical_inverse_completed": False}
            try:
                parameters, diagnostic = invert(observation,
                    protocol["physics"]["horizon"], protocol["physics"]["reset_margin"])
                ledger.count("inverse_completed")
                record.update({"physical_inverse_completed": True, "diagnostic": diagnostic,
                               "parameters": parameters.tolist()})
                recovered[group, :, sample] = parameters
                available[group, sample] = True
                if np.any(parameters <= lower) or np.any(parameters >= upper):
                    raise ValueError("recovered parameters outside strict physical box")
                value = np.log(parameters - lower) - np.log(upper - parameters)
                if not np.isfinite(value).all():
                    raise ValueError("nonfinite inverse-logistic target")
                latent[4 * group:4 * group + 4, sample] = value
                record["box_feasible"] = True
                ledger.count("inverse_box_feasible")
            except (ValueError, RuntimeError, FloatingPointError, OverflowError) as error:
                ledger.count("inverse_rejected")
                record.update({"box_feasible": False, "error_type": type(error).__name__,
                               "rejection": str(error)})
                records.append(record)
                return {"complete": False, "records": records, "parameters": recovered,
                        "available": available, "latent": None}
            finally:
                ledger.add_time("inverse", time.perf_counter() - started)
            records.append(record)
    return {"complete": True, "records": records, "parameters": recovered,
            "available": available, "latent": latent}
