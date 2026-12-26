"""Declared synthetic development/qualification observations, with all costs.

Teacher parameters and full traces are archived for provenance. Editing calls
receive only per-cell event masses, inputs, and known initial states.
"""

import copy
import math
import time

import numpy as np

from dynamic_edit import modules


def serializable(value):
    if isinstance(value, np.ndarray):
        return serializable(value.tolist())
    if isinstance(value, np.generic):
        return serializable(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(item) for item in value]
    return value


def generate(seed):
    started = time.perf_counter()
    model, _ = modules()
    layer, _ = model.modules()
    rng = np.random.default_rng(seed)
    cells, physics = [], []
    count, nodes, queue = 4, 4, 2
    x0 = np.concatenate([.5 * rng.dirichlet(np.full(nodes + queue, 3.)) + .5 / (nodes + queue)
                         for _ in range(count)])
    L = np.zeros((2 * count, (nodes + queue) * count))
    H = np.zeros((count, 2 * count))
    Z = H.copy()
    desired_boundaries = [.4, .6, .85, .7]
    centers = []
    inverse_records = []
    for i in range(count):
        physical = {"drift": .1 - .02 * (i % 3), "diffusion": .3, "discount": .8,
                    "refractory": .08, "reset_level": [.7, .8, .95, 1.][i],
                    "reward_slope": 1.2, "event_cost": .015}
        _, g = layer._physics(physical)
        cells.append({"nodes": nodes, "queue_length": queue, "spacing": .25, "step": .04,
            "diffusion": .3, "minimum_speed": .2, "maximum_speed": .8,
            "feature_decay": g["lambda"], "feature_gain": 1.5,
            "weight_call": .4, "weight_risk": .7, "reset_distribution": [0., 1., 0., 0.]})
        physics.append(physical)
        start = i * (nodes + queue)
        L[2 * i, start:start + nodes] = np.arange(1, nodes + 1) * .25
        L[2 * i + 1, start + nodes:start + nodes + queue] = 1.
        Z[i, 2 * i:2 * i + 2] = (.1, -.1)
        if i == count - 1:
            H[i, 2 * i:2 * i + 2] = (.8, -.2)
        inverse = layer.inverse_boundary(physical, desired_boundaries[i])
        inverse_records.append(inverse)
        centers.append(inverse["center"])
    beta = np.asarray(centers) - H @ (L @ x0)
    W = np.zeros((count, count))
    W[-1, :3] = .1
    config = {"cells": cells, "physics": physics, "L": L, "readout_owners": np.repeat(np.arange(count), 2).tolist(),
              "W": W, "Z": Z, "H": H, "beta": beta, "center_limit": 20.}
    boundary_roots = [layer.boundary_map(p, c) for p, c in zip(physics, centers)]
    b0 = np.array([root["boundary"] for root in boundary_roots])
    perturbation, drive_change = np.array([.2, .1, 0.]), .0175
    matrix = np.vstack((b0[:3], perturbation))
    projection_delta = matrix.T @ np.linalg.solve(matrix @ matrix.T, np.array([0., drive_change]))
    teacher_delta = np.empty(3)
    teacher_delta[1] = -.1
    teacher_delta[0] = (drive_change - perturbation[1] * teacher_delta[1]) / perturbation[0]
    teacher_delta[2] = -(b0[0] * teacher_delta[0] + b0[1] * teacher_delta[1]) / b0[2]
    teacher = copy.deepcopy(config)
    teacher["W"][-1, :3] += teacher_delta
    projection_l1 = float(np.abs(W[-1, :3] + projection_delta).sum())
    teacher_l1 = float(np.abs(teacher["W"][-1]).sum())
    if not teacher_l1 < projection_l1 - 1e-5:
        raise ValueError("Declared constructed example lacks a nontrivial active budget")
    budget = (teacher_l1 + projection_l1) / 2
    mask = np.zeros((count, count), dtype=bool)
    mask[-1, :3] = True
    provenance = {"seed": int(seed), "original_config": config, "teacher_generation_only": teacher,
        "window_inverse_records": inverse_records, "initial_boundary_roots": boundary_roots,
        "known_feasible_teacher_delta": teacher_delta, "unconstrained_delta": projection_delta,
        "teacher_row_l1": teacher_l1, "unconstrained_row_l1": projection_l1,
        "active_row_budget": budget, "full_observation_generation": [],
        "counts": {"network_forward_calls": 0, "scalar_qvi_solves_in_forwards": 0,
                   "scalar_root_iterations_in_forwards": 0, "initial_inverse_calls": count,
                   "initial_boundary_calls": count, "inverse_internal_roundtrip_root_calls": count,
                   "inverse_internal_roundtrip_root_iterations": None,
                   "initial_boundary_iterations": sum(root["qvi"]["iterations"] for root in boundary_roots),
                   "two_by_two_generation_solves": 1}}

    def observation(parameters, steps, initial_x, initial_b, label, inputs=None):
        u = rng.uniform(-.35, .35, (steps, count)) if inputs is None else inputs
        trace = model.forward(parameters, u, initial_x, initial_b)
        provenance["counts"]["network_forward_calls"] += 1
        provenance["counts"]["scalar_qvi_solves_in_forwards"] += trace["counts"]["scalar_qvi_solves"]
        provenance["counts"]["scalar_root_iterations_in_forwards"] += trace["counts"]["scalar_root_iterations"]
        provenance["full_observation_generation"].append({"label": label, "u": u, "x0": initial_x.copy(),
            "b0": initial_b.copy(), "x": trace["x"], "b": trace["b"], "e": trace["e"], "counts": trace["counts"]})
        return {"label": label, "u": u, "e": trace["e"], "x0": initial_x.copy(), "b0": initial_b.copy()}

    kept = [observation(config, steps, x0, b0, "keep_" + str(index)) for index, steps in enumerate((12, 7))]
    target_b0 = b0.copy()
    target_b0[:3] += perturbation
    target_x0 = np.concatenate([.5 * rng.dirichlet(np.full(nodes + queue, 3.)) + .5 / (nodes + queue)
                                for _ in range(count)])
    target = observation(teacher, 9, target_x0, target_b0, "target")
    baseline = model.forward(config, target["u"], target_x0, target_b0)
    provenance["counts"]["network_forward_calls"] += 1
    provenance["counts"]["scalar_qvi_solves_in_forwards"] += baseline["counts"]["scalar_qvi_solves"]
    provenance["counts"]["scalar_root_iterations_in_forwards"] += baseline["counts"]["scalar_root_iterations"]
    provenance["old_target_baseline"] = {key: baseline[key] for key in ("x", "b", "e", "counts")}
    fullrank = []
    for j in range(3):
        initial_b = b0.copy()
        initial_b[j] += .15
        fullrank.append(observation(config, 1, x0, initial_b, "fullrank_keep_" + str(j)))
    common = {"original": config, "keep": kept, "targets": [target], "editable_mask": mask}
    bounded = copy.deepcopy(common)
    bounded["row_l1_budget"] = np.array([2., 2., 2., budget])
    frozen = copy.deepcopy(common)
    frozen["editable_mask"][:] = False
    inconsistent = copy.deepcopy(common)
    inconsistent["keep"] = [target]
    zero_event = copy.deepcopy(common)
    zero_event["targets"][0]["e"][0, -1] = 0.
    missing = copy.deepcopy(common)
    missing["targets"][0]["e"] = missing["targets"][0]["e"][:, :-1]
    rank_locked = copy.deepcopy(common)
    rank_locked["keep"] = fullrank
    too_small = copy.deepcopy(common)
    too_small["row_l1_budget"] = np.array([2., 2., 2., .01])
    cases = [
        {"name": "affine_minimum_change", "request": common, "expected_accepted": True},
        {"name": "active_l1_budget", "request": bounded, "expected_accepted": True},
        {"name": "genuine_noop", "request": dict(common, targets=[kept[0]]), "expected_accepted": True},
        {"name": "all_weights_frozen", "request": frozen, "expected_accepted": False},
        {"name": "inconsistent_retained_events", "request": inconsistent, "expected_accepted": False},
        {"name": "impossible_zero_event", "request": zero_event, "expected_accepted": False},
        {"name": "missing_cell_events", "request": missing, "expected_accepted": False},
        {"name": "fullrank_retention_leaves_no_edit", "request": rank_locked, "expected_accepted": False},
        {"name": "insufficient_l1_budget", "request": too_small, "expected_accepted": False},
    ]
    # These senders have changing boundaries and synchronize only on kept inputs.
    moving = copy.deepcopy(config)
    moving["physics"][1] = copy.deepcopy(moving["physics"][0])
    moving["cells"][1] = copy.deepcopy(moving["cells"][0])
    moving_x0 = x0.copy()
    moving_x0[nodes + queue:2 * (nodes + queue)] = moving_x0[:nodes + queue]
    moving["H"][0, :2] = (3., -.4)
    moving["H"][1, 2:4] = (3., -.4)
    moving["beta"][0] = centers[0] - moving["H"][0] @ (L @ moving_x0)
    moving["beta"][1] = moving["beta"][0]
    moving_b0 = b0.copy()
    moving_b0[1] = moving_b0[0]
    moving_teacher = copy.deepcopy(moving)
    moving_teacher["W"][-1, :2] += np.array([.08, -.08])
    keep_u = rng.uniform(-.35, .35, (10, count))
    keep_u[:, 1] = keep_u[:, 0]
    moving_keep = observation(moving, 10, moving_x0, moving_b0, "dynamic_keep", keep_u)
    target_u = rng.uniform(-.35, .35, (12, count))
    target_u[:, 1] = target_u[:, 0] + 1.25
    moving_target = observation(moving_teacher, 12, moving_x0, moving_b0, "dynamic_target", target_u)
    moving_baseline = model.forward(moving, target_u, moving_x0, moving_b0)
    provenance["counts"]["network_forward_calls"] += 1
    provenance["counts"]["scalar_qvi_solves_in_forwards"] += moving_baseline["counts"]["scalar_qvi_solves"]
    provenance["counts"]["scalar_root_iterations_in_forwards"] += moving_baseline["counts"]["scalar_root_iterations"]
    provenance["dynamic_teacher_generation_only"] = moving_teacher
    provenance["dynamic_target_baseline"] = {key: moving_baseline[key] for key in ("x", "b", "e", "counts")}
    cases.append({"name": "dynamic_sender_boundary_edit", "expected_accepted": True,
                  "request": {"original": moving, "keep": [moving_keep], "targets": [moving_target],
                              "editable_mask": mask}})
    provenance["wall_seconds"] = time.perf_counter() - started
    return cases, provenance
