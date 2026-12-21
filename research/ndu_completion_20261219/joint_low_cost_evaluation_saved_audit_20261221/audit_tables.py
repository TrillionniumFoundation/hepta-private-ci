"""Audit all saved descriptive tables, retaining every negative comparison."""
import math
import numpy as np
from audit_common import ARMS, COMPARATORS, METRICS, POLICIES, SEEDS, need, policy_modes, read_json
from audit_laws import arrays, close


def mean(value):
    return math.fsum(float(v) for v in value) / len(value) if len(value) else None


def match(value, expected, metric):
    if expected is None:
        need(value is None, "Empty-class statistic")
    else:
        close(value, expected, "table_" + metric, 2e-8 if metric == "macs" else 2e-12)


def summary(values, mask, row):
    need(row["n"] == int(mask.sum()), "Summary sample count")
    for name in METRICS:
        match(row[name], mean(values[name][mask]), name)
    for route in range(5):
        if mask.any():
            match(row["route_probability"][route], mean(values["route_probability"][mask, route]), "route_probability")
        else:
            need(row["route_probability"] is None, "Empty class routes")


def signed(values, mask, row):
    output = {}
    for name in METRICS:
        local = values[name][mask]
        stats = dict(mean=mean(local), minimum=float(min(local)) if len(local) else None,
            maximum=float(max(local)) if len(local) else None,
            positive=int(np.count_nonzero(local > 0)), negative=int(np.count_nonzero(local < 0)),
            zero=int(np.count_nonzero(local == 0)), n=len(local),
            higher_is_better=name in ("quality", "utility", "text_accuracy"))
        need(set(row[name]) == set(stats), "Paired statistic inventory")
        for key, expected in stats.items():
            if key in ("mean", "minimum", "maximum"):
                match(row[name][key], expected, name)
            else:
                need(row[name][key] == expected, "Strict F64 sign/count")
        output[name] = stats
    return output


def indexed(path, keys):
    rows = read_json(path)
    result = {tuple(row[k] for k in keys): row for row in rows}
    need(len(rows) == len(result), "Duplicate table row")
    return result


def check_tables(root, scores, ids, labels, fits):
    groups = dict(scores)
    for policy in POLICIES:
        for mode in policy_modes(policy):
            a, b, c = [scores[(s, policy, mode)] for s in SEEDS]
            # Same specified order of the three saved F64 arrays, before any subtraction.
            groups[("pooled", policy, mode)] = {key: ((a[key] + b[key]) + c[key]) / 3.0 for key in a}
    all_rows = np.ones(len(ids), dtype=bool)
    policy_rows = indexed(root / "policy_summary.json", ("seed", "policy", "mode"))
    class_rows = indexed(root / "class_summary.json", ("seed", "policy", "mode", "digit"))
    need(set(policy_rows) == set(groups) and len(policy_rows) == 64
         and set(class_rows) == {(*key, digit) for key in groups for digit in range(10)}, "Complete policy/class tables")
    for key, values in groups.items():
        summary(values, all_rows, policy_rows[key])
        for digit in range(10):
            summary(values, labels == digit, class_rows[(*key, digit)])
    rows = indexed(root / "paired_summary.json", ("seed", "mode", "comparator"))
    classes = indexed(root / "paired_classes.json", ("seed", "mode", "comparator", "digit"))
    expected = {(s, m, c) for s in (*SEEDS, "pooled") for m in ("stochastic", "greedy", "actual") for c in COMPARATORS}
    need(set(rows) == expected and len(rows) == 48
         and set(classes) == {(*key, digit) for key in expected for digit in range(10)}, "Complete paired/class tables")
    primary = []
    for seed, mode, comparator in sorted(expected, key=str):
        right_mode = "fixed" if comparator == "static_T" and mode != "actual" else mode
        left, right = groups[(seed, "joint", mode)], groups[(seed, comparator, right_mode)]
        delta = {key: left[key] - right[key] for key in left}
        filename = f"paired/{seed}_joint_{mode}_minus_{comparator}_{right_mode}.npz"
        saved = arrays(root / filename)
        need(set(saved) == {"id", "label", *("delta_" + key for key in delta)}
             and saved["id"].dtype == np.int64 and saved["label"].dtype == np.int64
             and np.array_equal(saved["id"], ids) and np.array_equal(saved["label"], labels), "Paired identity")
        for name, value in delta.items():
            need(saved["delta_" + name].dtype == np.float64 and np.array_equal(saved["delta_" + name], value), "Paired F64 arithmetic/order")
        def metadata(row):
            need(row["policy"] == "joint" and row["comparator_mode"] == right_mode
                 and row["per_input_file"] == filename
                 and row["sign_rule"] == "strict saved float64 sign; zero tolerance is 0", "Pairing mode/metadata")
        row = rows[(seed, mode, comparator)]
        metadata(row)
        stats = signed(delta, all_rows, row["metrics"])
        diagnostics = []
        for digit in range(10):
            row = classes[(seed, mode, comparator, digit)]
            metadata(row)
            diagnostics.append(dict(digit=digit, metrics=signed(delta, labels == digit, row["metrics"])))
        if seed == "pooled":
            primary.append(dict(mode=mode, comparator=comparator, comparator_mode=right_mode,
                                metrics=stats, all_ten_classes=diagnostics))
    context = read_json(root / "training_context.json")
    need(context["fits"] == fits and context["equal_update_count_is_not_equal_compute"] is True
         and context["wall_scope"] == "initial scoring, updates, saves and final scoring; setup excluded", "Training context")
    gaps = indexed(root / "train_validation_gap.json", ("seed", "training_arm", "stage"))
    need(set(gaps) == {(s, a, t) for s in SEEDS for a in ARMS for t in ("initial", "final")}, "24 training gaps")
    for (seed, arm, stage), row in gaps.items():
        policy = arm if stage == "final" else "initial_static_T" if arm == "static_T" else "initial_dynamic"
        mode = "fixed" if arm == "static_T" else "stochastic"
        training = fits[f"{seed}_{arm}"][stage + "_training"]
        need(row["training"] == training and row["train_rows"] == 1078 and row["validation_rows"] == 359
             and row["validation_policy"] == policy and row["validation_mode"] == mode, "Training gap alignment")
        summary(groups[(seed, policy, mode)], all_rows, row["validation"])
        for name in ("quality", "utility", "macs"):
            match(row["train_minus_validation"][name], training[name] - mean(groups[(seed, policy, mode)][name]), name)
    return dict(primary_comparisons=primary, policies=64, classes=640, paired=48, paired_classes=480,
                paired_input_arrays=48, train_validation_gaps=24,
                sign_scope="Strict sign of the saved F64 arithmetic; no numerical tolerance used for sign counts")
