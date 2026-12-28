"""Actual inherited eta=4 CE, with explicit raw/normalized and shared paths."""
import numpy as np
import natural400_objective_adaptive_actor_native as ce
from natural400_common import checked, owned
from gc_contract import call, keep
import math

def scalar(value, label, bound=2.0**20):
    if type(value) not in (float,int) or not math.isfinite(value) or abs(value)>bound:
        raise ValueError(label+': finite bounded scalar')
    return float(value)

ETA = 4.0


def evaluate(logs, values, *, normalized, retain, label):
    if type(normalized) is not bool or ce.ETA != ETA:
        raise ValueError("Pinned negative-exponent eta4 CE")
    if type(logs) is not np.ndarray or logs.ndim != 1:
        raise ValueError("One complete finite supported log-law row")
    checked(values, logs.shape, "CE value row")
    raw, post = call(retain, label + ".raw", ce._ce,
                     logs[None, :], values[None, :])
    zero, prior = call(retain, label + ".zero", ce._ce,
                       logs[None, :], np.zeros((1, len(logs)), dtype="<f8"))
    value = float(raw[0] - zero[0]) if normalized else float(raw[0])
    result = {"value": value, "raw_value": float(raw[0]), "zero_value": float(zero[0]),
            "values": owned(values), "log_words": owned(logs),
            "posterior": owned(post[0]), "prior": owned(prior[0]),
            "normalized": normalized, "eta": ETA,
            "IEEE_graph_gradient": False}
    keep(retain, label + ".cell.return", result)
    return result


def pullback(cell, *, seed=1.0):
    seed = scalar(seed, "CE seed")
    if cell["eta"] != ETA:
        raise ValueError("This profile freezes eta4")
    w, p = cell["posterior"], cell["prior"]
    value_bar = owned(seed * w)
    log_bar = owned(seed * ((p - w) if cell["normalized"] else -w) / ETA)
    eta_bar = seed * (float(np.dot(w, cell["values"])) - cell["value"]) / ETA
    return {"value": value_bar, "log_mass": log_bar, "eta_diagnostic": eta_bar,
            "eta_trained": False, "support_fixed": True}


def event_probability_bar(cell, probability_plus, seed):
    """ell=(log(1-p),log(p)): both normalized-log-law paths are included."""
    p = scalar(probability_plus, "event p", bound=1.0)
    if not 1.0/16.0 <= p <= 15.0/16.0 or len(cell["values"]) != 2:
        raise ValueError("Same interior two-atom law")
    pb = pullback(cell, seed=seed)
    return float(-pb["log_mass"][0] / (1.0 - p) + pb["log_mass"][1] / p)


def shared_value_pullback(cell, alpha, *, seed=1.0):
    """Only when the actual same q feeds both value and logits=alpha*q."""
    if not cell["normalized"]:
        raise ValueError("Shared softmax-Q formula requires normalized CE")
    alpha = scalar(alpha, "shared logit multiplier", bound=16.0)
    pb = pullback(cell, seed=seed)
    return {"shared_q": owned(pb["value"] + alpha * pb["log_mass"]),
            "value_path": pb["value"], "logit_path": owned(alpha * pb["log_mass"]),
            "alpha": float(np.dot(pb["log_mass"], cell["values"])),
            "eta_fixed_alpha_diagnostic": pb["eta_diagnostic"],
            "nonexpansiveness_not_assumed_for_coupled_policy": True}

