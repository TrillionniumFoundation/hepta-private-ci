"""SOURCE_ONLY supplemental Adam; not the unpublished paper trainer.
No NumPy import, RNG, model operation or file access at module import.
Separate synthetic functional qualification has not executed.
"""
from __future__ import annotations
import math

STEPS = 1000
SEEDS = (0, 1, 2)
LOG_STEPS = (1, 10, 100, 500, 1000)
LR, BETA1, BETA2, EPSILON = 0.001, 0.9, 0.999, 1e-8

class ControlFailure(RuntimeError):
    pass

def need(ok, message):
    if not bool(ok):
        raise ControlFailure(message)

def add(counts, key, value=1):
    counts[key] = counts.get(key, 0) + int(value)

def finite(np, array, label):
    need(bool(np.isfinite(array).all()), "nonfinite: " + label)

def copy_layers(layers):
    return [(w.copy(order="C"), b.copy(order="C")) for w, b in layers]

def shape_signature(layers):
    return [{"W": list(w.shape), "b": list(b.shape)} for w, b in layers]

def initialize(np, shapes, case_ordinal, fold, seed, counts):
    need(case_ordinal in (0, 1, 2) and fold in range(5) and seed in SEEDS,
         "unfrozen RNG coordinates")
    add(counts, "initializations_started")
    seq = np.random.SeedSequence([20261221, case_ordinal, fold, seed])
    rng = np.random.Generator(np.random.PCG64(seq))
    layers = []
    for item in shapes:
        rows, cols = item["W"]
        need(rows > 0 and cols > 0 and item["b"] == [rows], "shape")
        bound = math.sqrt(6.0 / (rows + cols))
        w = np.ascontiguousarray(rng.uniform(-bound, bound, (rows, cols)),
                                 dtype=np.float64)
        b = np.zeros(rows, dtype=np.float64)
        finite(np, w, "initial W")
        layers.append((w, b))
        add(counts, "initial_weight_uniform_values", rows * cols)
        add(counts, "initial_zero_bias_values", rows)
    add(counts, "initializations_completed")
    return layers

def fit_standardizer(np, z, counts):
    add(counts, "standardizer_fits_started")
    need(z.ndim == 2 and min(z.shape) > 0, "training phi shape")
    need(z.dtype == np.dtype("float64"), "training phi dtype")
    finite(np, z, "training phi")
    mean = np.mean(z, axis=0, dtype=np.float64)
    centered = z - mean
    variance = np.mean(centered * centered, axis=0, dtype=np.float64)
    finite(np, mean, "mean")
    finite(np, variance, "variance")
    need(bool((variance >= 0.0).all()), "negative variance")
    scale = np.sqrt(variance)
    computed_zero_variance = scale == 0.0
    scale = np.where(computed_zero_variance, 1.0, scale)
    normalized = np.ascontiguousarray(centered / scale, dtype=np.float64)
    finite(np, normalized, "standardized training phi")
    add(counts, "standardizer_fits_completed")
    add(counts, "standardizer_training_rows", len(z))
    add(counts, "computed_zero_variance_columns", int(computed_zero_variance.sum()))
    return normalized, {"mean": mean, "scale": scale, "computed_zero_variance": computed_zero_variance}

def apply_standardizer(np, z, state, counts):
    add(counts, "standardizer_applications_started")
    need(z.ndim == 2 and z.shape[1] == len(state["mean"]), "heldout phi shape")
    finite(np, z, "heldout phi")
    out = np.ascontiguousarray((z - state["mean"]) / state["scale"],
                               dtype=np.float64)
    finite(np, out, "standardized heldout phi")
    add(counts, "standardizer_applications_completed")
    add(counts, "standardizer_heldout_rows", len(z))
    return out

def forward(np, x, layers, counts, role, keep_cache=False):
    need(role in ("train_gradient", "train_final", "heldout_internal"), "role")
    add(counts, role + "_forward_started")
    h, activations, preactivations = x, [x], []
    for index, (w, b) in enumerate(layers):
        add(counts, role + "_matmul_started")
        z = h @ w.T + b
        add(counts, role + "_matmul_completed")
        add(counts, role + "_nominal_dot_products", len(h) * len(b))
        add(counts, role + "_nominal_dot_terms", len(h) * w.size)
        finite(np, z, "forward layer")
        preactivations.append(z)
        h = np.maximum(z, 0.0) if index + 1 < len(layers) else z
        activations.append(h)
    need(h.shape == (len(x), 1), "one logit")
    result = h[:, 0]
    add(counts, role + "_forward_completed")
    add(counts, role + "_forward_rows", len(x))
    if keep_cache:
        return result, activations, preactivations
    return result

def logistic_loss(np, logits, labels, counts):
    need(logits.shape == labels.shape and len(labels) > 0, "loss shapes")
    finite(np, logits, "logits")
    add(counts, "bce_loss_evaluations_started")
    loss = float(np.mean(np.logaddexp(0.0, logits) - labels * logits,
                         dtype=np.float64))
    need(math.isfinite(loss), "nonfinite BCE")
    add(counts, "bce_logaddexp_elements", len(labels))
    add(counts, "bce_loss_evaluations_completed")
    return loss

def loss_and_gradient(np, x, labels, layers, counts):
    logits, activations, preactivations = forward(
        np, x, layers, counts, "train_gradient", keep_cache=True)
    loss = logistic_loss(np, logits, labels, counts)
    p = np.empty_like(logits)
    positive = logits >= 0.0
    negative = ~positive
    ep = np.exp(-logits[positive])
    en = np.exp(logits[negative])
    p[positive] = 1.0 / (1.0 + ep)
    p[negative] = en / (1.0 + en)
    add(counts, "sigmoid_exp_elements", len(logits))
    derivative = ((p - labels) / len(labels))[:, None]
    add(counts, "backward_started")
    gradients = [None] * len(layers)
    for index in range(len(layers) - 1, -1, -1):
        w, _ = layers[index]
        add(counts, "backward_weight_matmul_started")
        gw = derivative.T @ activations[index]
        add(counts, "backward_weight_matmul_completed")
        gb = np.sum(derivative, axis=0, dtype=np.float64)
        finite(np, gw, "gradient W")
        finite(np, gb, "gradient b")
        gradients[index] = (gw, gb)
        if index:
            add(counts, "backward_activation_matmul_started")
            derivative = derivative @ w
            add(counts, "backward_activation_matmul_completed")
            derivative *= preactivations[index - 1] > 0.0
    add(counts, "backward_completed")
    return loss, gradients

def adam_step(np, layers, gradients, moments, variances, step, counts):
    """One frozen Adam update; exposed only for independent synthetic qualification."""
    need(isinstance(step, int) and 1 <= step <= STEPS, "Adam step index")
    add(counts, "adam_step_kernel_started")
    c1, c2 = 1.0 - BETA1 ** step, 1.0 - BETA2 ** step
    for index, pair in enumerate(layers):
        for which in (0, 1):
            gradient = gradients[index][which]
            moments[index][which] = (BETA1 * moments[index][which]
                                    + (1.0 - BETA1) * gradient)
            variances[index][which] = (BETA2 * variances[index][which]
                                      + (1.0 - BETA2) * gradient * gradient)
            m_hat = moments[index][which] / c1
            v_hat = variances[index][which] / c2
            pair[which][...] -= LR * m_hat / (np.sqrt(v_hat) + EPSILON)
            finite(np, pair[which], "Adam parameter")
            add(counts, "adam_coordinate_updates", pair[which].size)
    add(counts, "adam_step_kernel_completed")

def train_fixed(np, x, labels, initial_layers, counts, check_budget, emit_log):
    """Exactly 1000 updates or a preserved failure; never choose an earlier point."""
    need(x.dtype == labels.dtype == np.dtype("float64"), "training dtypes")
    need(labels.ndim == 1 and len(labels) == len(x), "labels")
    need(bool(np.isin(labels, (0.0, 1.0)).all()), "binary labels")
    add(counts, "fits_started")
    layers = copy_layers(initial_layers)
    moments = [[np.zeros_like(w), np.zeros_like(b)] for w, b in layers]
    variances = [[np.zeros_like(w), np.zeros_like(b)] for w, b in layers]
    records = []
    for step in range(1, STEPS + 1):
        check_budget()
        add(counts, "optimizer_updates_started")
        loss, gradients = loss_and_gradient(np, x, labels, layers, counts)
        adam_step(np, layers, gradients, moments, variances, step, counts)
        add(counts, "optimizer_updates_completed")
        if step in LOG_STEPS:
            item = {"completed_updates": step, "loss_at_preceding_iterate": loss,
                    "used_for_selection": False}
            records.append(item)
            emit_log(item)
        check_budget()
    final_logits = forward(np, x, layers, counts, "train_final")
    final_loss = logistic_loss(np, final_logits, labels, counts)
    check_budget()
    add(counts, "fits_completed")
    return {"layers": layers, "moments": moments, "variances": variances,
            "records": records, "final_train_loss": final_loss,
            "completed_updates": STEPS}

def export_to_original_phi(np, layers, standardizer, original_pre, counts):
    """Real-arithmetic equivalence only; actual heldout discrepancy is retained."""
    add(counts, "exports_started")
    exported = copy_layers(layers)
    w, b = exported[0]
    w[...] /= standardizer["scale"][None, :]
    add(counts, "first_layer_export_matvec_started")
    b[...] -= w @ standardizer["mean"]
    add(counts, "first_layer_export_matvec_completed")
    for ew, eb in exported:
        finite(np, ew, "export W")
        finite(np, eb, "export b")
    add(counts, "exports_completed")
    return {"pre": original_pre,
            "layers": [{"W": ew, "b": eb} for ew, eb in exported]}
