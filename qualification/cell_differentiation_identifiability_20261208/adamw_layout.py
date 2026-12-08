"""Small, explicit NumPy optimizer algebra; this is not a Hepta AdamW path.

The private and bank layouts call the same per-block arithmetic. Negative arms
change exactly the clock/decay/zero-gradient semantics named in the frozen plan.
"""

import json
from pathlib import Path

import numpy as np

from native_layout import array_digest, panel, require_equal, targets


ARMS = (
    "private_blocks", "sparse_conditioned_bank", "global_bias_step_only",
    "global_decay_only", "global_dense_zero_grad",
)


def augmented(features):
    return np.column_stack([features, np.ones(len(features))])


def adamw_block(weight, first, second, gradient, step, config, decay=True):
    """Explicit bias-corrected moments; epsilon after sqrt; no AMSGrad."""
    b1, b2 = config["beta1"], config["beta2"]
    first = b1 * first + (1 - b1) * gradient
    second = b2 * second + (1 - b2) * gradient**2
    corrected_first = first / (1 - b1**step)
    corrected_second = second / (1 - b2**step)
    rate = config["learning_rate"]
    if decay:
        weight = weight * (1 - rate * config["weight_decay"])
    weight = weight - rate * corrected_first / (
        np.sqrt(corrected_second) + config["epsilon"]
    )
    return weight, first, second


class AdamWLayout:
    def __init__(self, kind, initial, config):
        if kind not in ARMS:
            raise ValueError("unknown optimizer arm")
        self.kind, self.config = kind, dict(config)
        self.tasks, self.width = initial.shape
        if kind == "private_blocks":
            self.weights = [row.copy() for row in initial]
            self.first = [np.zeros_like(row) for row in initial]
            self.second = [np.zeros_like(row) for row in initial]
        else:
            self.weights = initial.copy()
            self.first = np.zeros_like(initial)
            self.second = np.zeros_like(initial)
        self.steps = np.zeros(self.tasks, dtype=np.int64)
        self.selected_events = np.zeros(self.tasks, dtype=np.int64)
        self.events = 0
        self.counts = dict(gradient_rows=0, gradient_scalars=0,
                           moment_scalars=0, decay_scalars=0,
                           training_forward_calls=0)

    def snapshot(self):
        return {
            "weights": np.array(self.weights), "first": np.array(self.first),
            "second": np.array(self.second), "steps": self.steps.copy(),
            "selected_events": self.selected_events.copy(),
        }

    def predict_all(self, features):
        # Diagnostics are outside the sparse training work ledger.
        return np.stack([features @ self.weights[t] for t in range(self.tasks)])

    def update(self, task, features, target):
        before = features @ self.weights[task]
        error = before - target
        gradient = 2 * features.T @ error / len(features)
        self.events += 1
        self.selected_events[task] += 1
        self.counts["gradient_rows"] += len(features)
        self.counts["gradient_scalars"] += self.width
        self.counts["training_forward_calls"] += 2
        if self.kind == "global_decay_only":
            factor = 1 - self.config["learning_rate"] * self.config["weight_decay"]
            self.weights *= factor
            self.counts["decay_scalars"] += self.tasks * self.width
        active = range(self.tasks) if self.kind == "global_dense_zero_grad" else (task,)
        for block in active:
            block_gradient = gradient if block == task else np.zeros(self.width)
            self.steps[block] += 1
            clock = (self.events if self.kind in (
                "global_bias_step_only", "global_dense_zero_grad"
            ) else int(self.steps[block]))
            self.weights[block], self.first[block], self.second[block] = adamw_block(
                self.weights[block], self.first[block], self.second[block],
                block_gradient, clock, self.config,
                decay=self.kind != "global_decay_only",
            )
            self.counts["moment_scalars"] += 2 * self.width
            if self.kind != "global_decay_only":
                self.counts["decay_scalars"] += self.width
        after = features @ self.weights[task]
        return float(np.mean(error**2)), float(np.mean((after-target)**2))


def events_for(plan, seed, schedule, event_limit=None):
    cfg = plan["adamw_reference"]
    count, tasks = cfg["events"], plan["tasks"]
    rng = np.random.default_rng(seed)
    if schedule == "round_robin":
        task_ids = np.arange(count) % tasks
    elif schedule == "blocked":
        task_ids = np.repeat(np.arange(tasks), count // tasks)
        if len(task_ids) != count:
            raise ValueError("frozen blocked schedule needs equal blocks")
    elif schedule == "imbalanced":
        task_ids = np.concatenate([
            rng.permutation(tasks),
            rng.choice(tasks, count-tasks, p=cfg["imbalance_probabilities"]),
        ])
    else:
        raise ValueError("unknown schedule")
    row_ids = rng.integers(0, 16, (count, plan["common_data"]["batch_rows"]))
    # Initializer is independently seeded, identical across all arms. It is a
    # synthetic start, not a pretrained model or an extra trainable feature map.
    initial = np.random.default_rng(seed + 10_000).normal(
        0, 0.05, (tasks, plan["features"] + 1)
    )
    if event_limit is not None:
        task_ids, row_ids = task_ids[:event_limit], row_ids[:event_limit]
    return task_ids, row_ids, initial, rng.bit_generator.state


def run_adamw_case(plan, seed, schedule, directory, event_limit=None):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    task_ids, row_ids, initial, rng_state = events_for(
        plan, seed, schedule, event_limit
    )
    cfg = plan["adamw_reference"]
    features = panel(plan["features"])
    design = augmented(features)
    labels = np.stack([targets(features, t, 1)[:, 0] for t in range(plan["tasks"])])
    layouts = {name: AdamWLayout(name, initial, cfg) for name in ARMS}
    histories = {name: {key: [value] for key, value in model.snapshot().items()}
                 for name, model in layouts.items()}
    predictions = {name: [model.predict_all(design)] for name, model in layouts.items()}
    losses = {name: [] for name in ARMS}
    inactive_changes = {name: 0 for name in ARMS}
    first_differences = {name: {key: None for key in (
        "weights", "first", "second", "steps"
    )} for name in ARMS[2:]}
    for index, (task, rows) in enumerate(zip(task_ids, row_ids, strict=True), 1):
        task = int(task)
        current = {}
        inactive = np.arange(plan["tasks"]) != task
        for name, model in layouts.items():
            previous = model.snapshot()
            losses[name].append(model.update(task, design[rows], labels[task, rows]))
            snapshot = model.snapshot()
            if not np.array_equal(previous["weights"][inactive], snapshot["weights"][inactive]):
                inactive_changes[name] += 1
            if name in ARMS[:2]:
                for key in ("weights", "first", "second", "steps"):
                    require_equal(previous[key][inactive], snapshot[key][inactive],
                                  f"{name} inactive {key} event {index}")
            for key, value in snapshot.items():
                histories[name][key].append(value)
            current[name] = snapshot
            predictions[name].append(model.predict_all(design))
        for key in current[ARMS[0]]:
            require_equal(current[ARMS[0]][key], current[ARMS[1]][key],
                          f"AdamW fair {key} event {index}")
        require_equal(predictions[ARMS[0]][-1], predictions[ARMS[1]][-1],
                      f"AdamW fair prediction event {index}")
        if losses[ARMS[0]][-1] != losses[ARMS[1]][-1]:
            raise AssertionError("AdamW fair losses differ")
        for name in ARMS[2:]:
            for key in first_differences[name]:
                if first_differences[name][key] is None and not np.array_equal(
                    current[ARMS[0]][key], current[name][key]
                ):
                    first_differences[name][key] = index
    if layouts[ARMS[0]].counts != layouts[ARMS[1]].counts:
        raise AssertionError("fair optimizer work differs")
    if event_limit is None:
        for name in ARMS[2:]:
            if first_differences[name]["weights"] is None:
                raise AssertionError(f"negative optimizer control did not diverge: {name}")
        if inactive_changes["global_bias_step_only"] != 0:
            raise AssertionError("clock-only negative changed inactive weights")
        if not (inactive_changes["global_decay_only"] > 0 and
                inactive_changes["global_dense_zero_grad"] > 0):
            raise AssertionError("global-decay controls did not affect inactive weights")
    raw = dict(task_ids=task_ids, row_ids=row_ids, feature_panel=features, labels=labels)
    summary = {}
    fair_final = predictions[ARMS[0]][-1]
    fair_mse = float(np.mean((fair_final-labels)**2))
    for name in ARMS:
        for key, values in histories[name].items():
            raw[f"{name}_{key}"] = np.array(values)
        raw[f"{name}_predictions"] = np.array(predictions[name])
        raw[f"{name}_losses"] = np.array(losses[name])
        mse = np.mean((predictions[name][-1]-labels)**2, axis=1)
        summary[name] = dict(
            first_panel_mse=float(np.mean((predictions[name][0]-labels)**2)),
            final_panel_mse=float(np.mean(mse)),
            final_task_mse=mse.tolist(),
            final_mse_minus_fair=float(np.mean(mse))-fair_mse,
            final_mse_ratio_to_fair=float(np.mean(mse))/fair_mse,
            first_difference_event=first_differences.get(name),
            inactive_weight_change_events=inactive_changes[name],
            max_parameter_difference_from_fair=float(np.max(np.abs(
                raw[f"{name}_weights"]-raw[f"{ARMS[0]}_weights"]
            ))),
            work_counts=layouts[name].counts,
            final_optimizer_steps=layouts[name].steps.tolist(),
        )
    np.savez_compressed(directory / "trajectory.npz", **raw)
    result = dict(
        seed=seed, schedule=schedule, events=len(task_ids),
        fair_bitwise_equivalent=True,
        fair_max_parameter_moment_clock_prediction_difference=0.0,
        task_update_counts=np.bincount(task_ids, minlength=plan["tasks"]).tolist(),
        input_stream_sha256=array_digest(np.column_stack([task_ids, row_ids])),
        generator_final_state=rng_state,
        total_parameter_scalars_per_arm=int(initial.size),
        active_gradient_parameter_scalars_per_event=initial.shape[1],
        diagnostic_all_head_forward_calls_per_arm=(len(task_ids)+1)*plan["tasks"],
        scope="independent NumPy algebra reference; not Hepta production AdamW",
        arms=summary,
    )
    (directory / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    return result


def analytic_controls(plan):
    features = panel(plan["features"])
    tasks, width = plan["tasks"], plan["features"]
    x = np.tile(features, (tasks, 1))
    role = np.repeat(np.eye(tasks), len(features), axis=0)
    y = np.concatenate([targets(features, t, 1)[:, 0] for t in range(tasks)])
    additive = np.column_stack([x, role])
    interaction = (role[:, :, None] * augmented(x)[:, None, :]).reshape(len(y), -1)
    padded = np.pad(additive, ((0, 0), (0, interaction.shape[1]-additive.shape[1])))
    design_results = {}
    tolerance = plan["numeric_policy"]["analytic_absolute_tolerance"]
    for name, design, expected in (
        ("additive_no_task_feature_interaction", additive, 4.0),
        ("padded_additive_no_interaction", padded, 4.0),
        ("correct_task_conditioned_block_bank", interaction, 0.0),
    ):
        coefficients = np.linalg.lstsq(design, y, rcond=None)[0]
        mse = float(np.mean((design @ coefficients-y)**2))
        if abs(mse-expected) > tolerance:
            raise AssertionError(f"analytic design error: {name} MSE {mse}")
        design_results[name] = dict(
            total_parameter_scalars=design.shape[1],
            design_rank=int(np.linalg.matrix_rank(design)),
            best_mse=mse, expected_mse=expected,
        )
    cfg = plan["adamw_reference"]
    controls = plan["analytic_controls"]
    initial = np.zeros((tasks, width+1))
    remembered = controls["remembered_slope"]
    initial[0, 0] = remembered
    models = {name: AdamWLayout(name, initial, cfg) for name in (ARMS[0], ARMS[3])}
    for _ in range(controls["inactive_decay_updates"]):
        for model in models.values():
            model.update(1, augmented(features), np.zeros(len(features)))
    fair = float(models[ARMS[0]].weights[0][0])
    decayed = float(models[ARMS[3]].weights[0][0])
    expected = remembered*(1-cfg["learning_rate"]*cfg["weight_decay"])**controls["inactive_decay_updates"]
    if fair != remembered or abs(decayed-expected) > tolerance:
        raise AssertionError("inactive decay closed-form mismatch")
    return dict(
        additive_capacity=design_results,
        inactive_retention=dict(
            updates=controls["inactive_decay_updates"],
            selected_task=1, never_selected_task=0,
            remembered_initial_slope=remembered,
            fair_retained_slope=fair, global_decay_slope=decayed,
            closed_form_expected_slope=expected,
            fair_old_task_mse=(remembered-fair)**2,
            global_decay_old_task_mse=(remembered-decayed)**2,
        ),
        interpretation="Capacity/optimizer mismatches create differences without a functional-role mechanism.",
    )
