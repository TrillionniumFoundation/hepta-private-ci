"""Descriptive tables from all retained outputs; no fitting or selection.

Before evaluation: expectation modes compare with static fixed expectation;
actual samples compare with static actual samples under the same seed recipe.
"""
import numpy as np

from eval_common import ARMS, BASELINES, POLICIES, SEEDS, dump, npz, require

METRICS = ("quality", "utility", "macs", "text_accuracy", "foreground_mse")
ROUTES = ("STOP", "T", "TI", "I", "IT")
COMPARATORS = BASELINES


def modes(policy):
    return ("fixed", "actual") if policy in ("static_T", "initial_static_T") else ("stochastic", "greedy", "actual")


def summarize(values, mask):
    count = int(mask.sum())
    return dict(n=count, **{key: float(values[key][mask].mean()) if count else None for key in METRICS},
                route_probability=values["route_probability"][mask].mean(0).tolist() if count else None)


def differences(values, mask):
    count = int(mask.sum())
    result = {}
    for key in METRICS:
        local = values[key][mask]
        result[key] = dict(mean=float(local.mean()) if count else None,
            minimum=float(local.min()) if count else None, maximum=float(local.max()) if count else None,
            positive=int(np.count_nonzero(local > 0)), negative=int(np.count_nonzero(local < 0)),
            zero=int(np.count_nonzero(local == 0)), n=count,
            higher_is_better=key in ("quality", "utility", "text_accuracy"))
        require(sum(result[key][sign] for sign in ("positive", "negative", "zero")) == count,
                "Difference signs do not cover the full input group")
    return result


def tables(output, scores, retained, ids, labels, training, baseline_evidence):
    expected = {(seed, policy, mode) for seed in SEEDS for policy in POLICIES for mode in modes(policy)}
    old_expected = {(seed, policy, mode) for seed in SEEDS for policy in BASELINES for mode in modes(policy)}
    require(set(scores) == expected and len(expected) == 27 and set(retained) == old_expected
            and len(old_expected) == 48 and not (set(scores) & set(retained)), "Incomplete score inventories")
    groups = dict(scores)
    groups.update(retained)
    for policy in (*POLICIES, *BASELINES):
        for mode in modes(policy):
            groups[("pooled", policy, mode)] = {
                key: np.stack([groups[(seed, policy, mode)][key] for seed in SEEDS]).mean(0)
                for key in (*METRICS, "route_probability")}
    all_rows = np.ones(len(ids), dtype=bool)
    policy_rows, class_rows, old_rows, old_classes = [], [], [], []
    for (seed, policy, mode), values in groups.items():
        meta = dict(seed=seed, policy=policy, mode=mode,
                    source="new_fixed_final" if policy in POLICIES else "retained_scored_arrays")
        rows, classes = (policy_rows, class_rows) if policy in POLICIES else (old_rows, old_classes)
        rows.append(dict(**meta, **summarize(values, all_rows)))
        for label in range(10):
            classes.append(dict(**meta, digit=label, **summarize(values, labels == label)))
    for name, value in (("policy_summary", policy_rows), ("class_summary", class_rows),
                        ("retained_policy_summary", old_rows), ("retained_class_summary", old_classes)):
        dump(output / (name + ".json"), value)
    paired = output / "paired"
    paired.mkdir()
    paired_rows, paired_classes = [], []
    for seed in (*SEEDS, "pooled"):
        for policy in POLICIES:
            for mode in modes(policy):
                left = groups[(seed, policy, mode)]
                for comparator in COMPARATORS:
                    right_mode = "fixed" if comparator in ("static_T", "initial_static_T") and mode != "actual" else mode
                    right = groups[(seed, comparator, right_mode)]
                    delta = {key: left[key] - right[key] for key in (*METRICS, "route_probability")}
                    name = f"{seed}_{policy}_{mode}_minus_{comparator}_{right_mode}.npz"
                    npz(paired / name, dict(id=ids, label=labels, **{"delta_" + k: v for k, v in delta.items()}))
                    meta = dict(seed=seed, policy=policy, mode=mode, comparator=comparator,
                        comparator_mode=right_mode, per_input_file="paired/" + name,
                        comparator_source="previously_closed_fulltree_study",
                        sign_rule="strict saved float64 sign; zero tolerance is 0")
                    paired_rows.append(dict(**meta, metrics=differences(delta, all_rows)))
                    for label in range(10):
                        paired_classes.append(dict(**meta, digit=label, metrics=differences(delta, labels == label)))
    require(len(policy_rows) == 36 and len(old_rows) == 64 and len(paired_rows) == 216
            and len(paired_classes) == 2160, "Incomplete descriptive table inventory")
    dump(output / "paired_summary.json", paired_rows)
    dump(output / "paired_classes.json", paired_classes)
    fits = training["fits"]
    require(set(fits) == {f"{s}_{a}" for s in SEEDS for a in ARMS}, "Training context incomplete")
    gaps = []
    for seed in SEEDS:
        for arm in ARMS:
            fit = fits[f"{seed}_{arm}"]
            require(fit["completed_updates"] == 600, "Unclosed fit in score context")
            for stage, policy in (("initial", "initial_dynamic"), ("final", arm)):
                saved = fit[stage + "_training"]
                for mode in ("stochastic", "greedy"):
                    train_values = {key: saved[mode + "_" + key] for key in ("quality", "utility", "macs")}
                    validation = summarize(groups[(seed, policy, mode)], all_rows)
                    gaps.append(dict(seed=seed, training_arm=arm, stage=stage, validation_policy=policy,
                        validation_mode=mode, train_rows=1078, validation_rows=len(ids),
                        training=train_values, validation=validation,
                        train_minus_validation={key: float(train_values[key] - validation[key]) for key in train_values},
                        numerical_scope="training canonical exp(log_softmax); deployment retained raw F64 softmax"))
    require(len(gaps) == 36, "Incomplete training/development context")
    dump(output / "train_validation_gap.json", gaps)
    dump(output / "training_context.json", dict(fits=fits, totals=training["totals"],
        initial_timings=training["initial_timings"], training_elapsed=training["training_elapsed"],
        diagnostic_forward_macs=training["diagnostic_forward_macs"], backward_macs=None,
        backward_macs_status="not measured; forward MAC is not a substitute",
        equal_update_count_is_not_equal_compute=True, same_generator_static_is_not_retained_trained_static=True,
        retained_training_context=baseline_evidence["training_context"],
        inference_latency_claimed=False, old_models_reexecuted=0))
    return dict(new_per_seed_policy_rows=27, new_pooled_policy_rows=9, retained_policy_rows=64,
        new_class_rows=len(class_rows), retained_class_rows=len(old_classes),
        paired_rows=len(paired_rows), paired_class_rows=len(paired_classes), paired_per_input_files=len(paired_rows),
        train_validation_rows=len(gaps), distinct_input_ids=len(ids), seeds_averaged_before_pooled_pairing=True,
        validation_previously_used=True, bootstrap_performed=False, policy_or_mode_selected=False,
        static_comparison_modes={"stochastic": "fixed", "greedy": "fixed", "actual": "actual"}, routes=list(ROUTES))

