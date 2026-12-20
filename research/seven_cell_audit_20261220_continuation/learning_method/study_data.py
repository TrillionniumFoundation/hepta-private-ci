"""Only declared panel namespaces; fixture data never calls the study generator."""

import numpy as np
from learning_core import public_features
from study_io import save_arrays, write


def make_panel(p, case, role, task, batch, rows, *, family=0, clock=None, sealed=False):
    if p.get("fixture_mode"):
        roles = {"warmup": 1, "train": 2, "old": 3, "confirmation": 4}
        shift = 17 * roles[role] + 31 * task + 13 * batch + 7 * family
        index = np.arange(rows * 12, dtype=float).reshape(rows, 6, 2) + shift
        numeric = np.sin(index / 7) + 0.4 * np.cos(index / 3)
        if family:
            numeric = numeric * [1.5, 0.65] + [0.35, -0.35]
        context = np.broadcast_to(np.eye(3)[task], (rows, 6, 3))
        episode = np.concatenate((numeric, context), axis=2)
        features = public_features(episode)[1]
        labels = ((np.arange(rows) + shift) % 3 == 1).astype(np.int64)
        return {
            "features": features,
            "episodes": episode,
            "labels": labels,
            "role": role,
            "task": task,
            "batch": batch,
            "clock": clock,
            "family": family,
        }
    from hepta_cells.joint_continual_support import panel

    generator = {
        "episode_length": 6,
        "feedback_delay_batches": 2,
        "correlations": p["correlations"],
    }
    result = panel(
        generator,
        case["seed"],
        case["rho"],
        task,
        batch,
        role,
        rows,
        family=family,
        clock=clock,
        sealed=sealed,
    )
    result["family"] = family
    return result


def retain_panel(directory, name, data):
    arrays = {key: np.asarray(data[key]) for key in ("features", "episodes", "labels")}
    if arrays["episodes"].shape != (len(arrays["labels"]), 6, 5) or not np.array_equal(
        arrays["features"], public_features(arrays["episodes"])[1]
    ):
        raise ValueError("public feature/episode or row contract differs")
    metadata = {key: data[key] for key in ("role", "task", "batch", "clock", "family")}
    pin = save_arrays(directory / (name + ".npz"), **arrays)
    write(
        directory / (name + ".json"),
        {"metadata": metadata, "rows": len(arrays["labels"]), "npz_sha256": pin},
    )
    return {
        "name": name,
        "npz_sha256": pin,
        "rows": len(arrays["labels"]),
        "metadata": metadata,
    }
