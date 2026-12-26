"""Fixed T=1 classification decoder; no labels or calibration inputs."""
import numpy as np


def decode(logits):
    logits = np.asarray(logits)
    if (logits.dtype != np.float64 or logits.ndim != 2 or not len(logits)
            or not 2 <= logits.shape[1] <= 64 or not np.isfinite(logits).all()):
        raise ValueError("nonempty finite FP64 logits with 2..64 classes required")
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        shifted = logits-logits.max(1, keepdims=True)
        exponential = np.exp(shifted)
        denominator = exponential.sum(1, keepdims=True)
        probability = exponential/denominator
        log_probability = shifted-np.log(denominator)
    if not np.isfinite(log_probability).all():
        raise ArithmeticError("log probabilities exceed the representable profile")
    mass_error = float(np.max(abs(probability.sum(1)-1)))
    if not np.isfinite(probability).all() or probability.min() < 0 or mass_error > 1e-12:
        raise ArithmeticError("decoder output failed numerical simplex checks")
    decision = logits.argmax(1)
    return probability, log_probability, decision, dict(
        minimum=float(probability.min()), mass_error=mass_error,
        probability_argmax_mismatch=int(np.sum(probability.argmax(1) != decision)))


def metrics(probability, log_probability, decision, labels):
    """Post-decoder evaluator; labels never enter decode() or an editor."""
    labels = np.asarray(labels)
    if labels.dtype.kind not in "iu" or labels.shape != (len(probability),):
        raise ValueError("integer labels must match the completed decoded batch")
    if labels.min() < 0 or labels.max() >= probability.shape[1]:
        raise ValueError("label outside class range")
    n = len(labels); selected = probability[np.arange(n), labels]
    return dict(n=n, hits=int(np.sum(decision == labels)),
        mean_nll=float(-log_probability[np.arange(n), labels].mean()),
        mean_brier=float((np.sum(probability**2, axis=1)-2*selected+1).mean()))
