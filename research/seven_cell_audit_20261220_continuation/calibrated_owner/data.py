"""Unlabelled inputs and separately opened, predeclared admission labels."""

import numpy as np
from hepta_cells.joint_continual_support import panel


def panel_keys(p, mode):
    spec = p[mode]
    return [(task, family) for task in spec["tasks"] for family in spec["families"]]


def generate(p, mode, source, task, family, *, reveal):
    spec = p[mode]
    if (task, family) not in panel_keys(p, mode):
        raise ValueError("panel is not in the frozen admission set")
    if mode == "import":
        if (
            spec["logical_release_clock"]
            < spec["batch"] + source["base"]["feedback_delay_batches"]
        ):
            raise ValueError("new admission feedback has not been released")
        result = panel(
            source["base"],
            spec["seed"],
            spec["rho_index"],
            task,
            spec["batch"],
            spec["generator_role"],
            spec["rows_per_panel"],
            family=family,
            clock=spec["logical_release_clock"],
            reveal=reveal,
        )
        return result["episodes"], result["labels"]
    rng = np.random.default_rng(
        np.random.SeedSequence([spec["input_seed"], task, family])
    )
    n = spec["rows_per_panel"]
    x = rng.normal(size=(n, 6, 2))
    signs = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    x[:, 0, 0] = signs
    order = rng.permutation(n)
    context = np.broadcast_to(np.eye(3)[task], (n, 6, 3))
    episodes = np.concatenate((x, context), axis=2)[order]
    labels = None
    if reveal:
        flip = (np.arange(n) // 2) % 4 == 0
        labels = np.logical_xor(signs > 0, flip).astype(np.int64)[order]
    return episodes, labels


def probe():
    result = np.zeros((2, 6, 5))
    result[:, :, 2:] = np.eye(3)[[0, 1], None]
    result[:, 0, 0] = [0.75, -0.75]
    return result.tolist()


def metrics(logits, labels):
    logits, labels = np.asarray(logits), np.asarray(labels)
    if (
        logits.shape != (len(labels), 2)
        or not np.isfinite(logits).all()
        or not np.isin(labels, [0, 1]).all()
    ):
        raise ValueError("finite binary logits and released labels required")
    margin = logits[:, 1] - logits[:, 0]
    probability = np.exp(-np.logaddexp(0.0, -margin))
    return {
        "nll": float(
            np.mean(np.logaddexp(0.0, np.where(labels == 1, -margin, margin)))
        ),
        "brier": float(np.mean((probability - labels) ** 2)),
        "error": float(np.mean((margin > 0) != labels)),
    }
