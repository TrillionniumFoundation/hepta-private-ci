"""Descriptive tables from all retained outputs; no fitting or selection.

Before evaluation: expectation modes compare with static fixed expectation;
actual samples compare with static actual samples under the same seed recipe.
"""
import numpy as np

from eval_common import ARMS, POLICIES, SEEDS, dump, npz, require

METRICS = ("quality", "utility", "macs", "text_accuracy", "foreground_mse")
ROUTES = ("STOP", "T", "TI", "I", "IT")
COMPARATORS = ("actor_only", "generator_only", "static_T", "initial_dynamic")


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


def tables(output, scores, ids, labels, training_fits):
    expected = {(seed, policy, mode) for seed in SEEDS for policy in POLICIES for mode in modes(policy)}
    require(set(scores) == expected and len(expected) == 48, "Incomplete fixed score inventory")
    groups = dict(scores)
    for policy in POLICIES:
        for mode in modes(policy):
            groups[("pooled", policy, mode)] = {
                key: np.stack([scores[(seed, policy, mode)][key] for seed in SEEDS]).mean(0)
                for key in (*METRICS, "route_probability")}
    all_rows = np.ones(len(ids), dtype=bool)
    policy_rows, class_rows = [], []
    for (seed, policy, mode), values in groups.items():
        meta = dict(seed=seed, policy=policy, mode=mode)
        policy_rows.append(dict(**meta, **summarize(values, all_rows)))
        for label in range(10):
            class_rows.append(dict(**meta, digit=label, **summarize(values, labels == label)))
    dump(output / "policy_summary.json", policy_rows)
    dump(output / "class_summary.json", class_rows)
    paired = output / "paired"
    paired.mkdir()
    paired_rows, paired_classes = [], []
    for seed in (*SEEDS, "pooled"):
        for mode in ("stochastic", "greedy", "actual"):
            left = groups[(seed, "joint", mode)]
            for comparator in COMPARATORS:
                right_mode = "fixed" if comparator == "static_T" and mode != "actual" else mode
                right = groups[(seed, comparator, right_mode)]
                delta = {key: left[key] - right[key] for key in (*METRICS, "route_probability")}
                name = f"{seed}_joint_{mode}_minus_{comparator}_{right_mode}.npz"
                npz(paired / name, dict(id=ids, label=labels, **{"delta_" + k: v for k, v in delta.items()}))
                meta = dict(seed=seed, policy="joint", mode=mode, comparator=comparator,
                            comparator_mode=right_mode, per_input_file="paired/" + name,
                            sign_rule="strict saved float64 sign; zero tolerance is 0")
                paired_rows.append(dict(**meta, metrics=differences(delta, all_rows)))
                for label in range(10):
                    paired_classes.append(dict(**meta, digit=label, metrics=differences(delta, labels == label)))
    dump(output / "paired_summary.json", paired_rows)
    dump(output / "paired_classes.json", paired_classes)
    require(set(training_fits) == {f"{s}_{a}" for s in SEEDS for a in ARMS}, "Training context incomplete")
    gaps = []
    for seed in SEEDS:
        for arm in ARMS:
            fit = training_fits[f"{seed}_{arm}"]
            require(fit["completed_updates"] == 600, "Unclosed training fit in score context")
            mode = "fixed" if arm == "static_T" else "stochastic"
            initial_policy = "initial_static_T" if arm == "static_T" else "initial_dynamic"
            for stage, policy in (("initial", initial_policy), ("final", arm)):
                training = fit[stage + "_training"]
                validation = summarize(groups[(seed, policy, mode)], all_rows)
                gaps.append(dict(seed=seed, training_arm=arm, stage=stage, validation_policy=policy,
                    validation_mode=mode, train_rows=1078, validation_rows=len(ids),
                    training=training, validation=validation,
                    train_minus_validation={key: float(training[key] - validation[key])
                                           for key in ("quality", "utility", "macs")}))
    dump(output / "train_validation_gap.json", gaps)
    dump(output / "training_context.json", dict(fits=training_fits,
        wall_scope="initial scoring, updates, saves and final scoring; setup excluded",
        equal_update_count_is_not_equal_compute=True))
    return dict(per_seed_policy_rows=48, pooled_policy_rows=16, class_rows=len(class_rows),
        paired_rows=len(paired_rows), paired_class_rows=len(paired_classes),
        paired_per_input_files=len(paired_rows), train_validation_rows=len(gaps),
        distinct_input_ids=len(ids), seeds_averaged_before_pooled_pairing=True,
        validation_previously_used=True, bootstrap_performed=False, policy_or_mode_selected=False,
        static_comparison_modes={"stochastic": "fixed", "greedy": "fixed", "actual": "actual"},
        routes=list(ROUTES))
