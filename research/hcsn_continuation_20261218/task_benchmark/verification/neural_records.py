"""Accounting and selection checks for saved neural-training records."""

import hashlib

import numpy as np

from audit_common import finite_nonnegative, metric_record, file_hash
from record_checks import (check_confusion, check_costs, check_metric, check_test,
                           examples_for_calls, near)


def verify_neural(audit, record, folder, protocol, data, science_elapsed):
    name, seed = record["model"], record["seed"]
    specification = protocol["training"]
    batch, requested = specification["batch_size"], specification["epochs"]
    nt, nv, ns = len(data["train_y"]), len(data["validation_y"]), len(data["test_y"])
    bt, bv, bs = [(n + batch - 1) // batch for n in (nt, nv, ns)]
    history, completed = record["history"], record["epochs_completed"]
    audit.equal(name + ":epoch_sequence", [row["epoch"] for row in history], list(range(1, completed + 1)))
    audit.check(name + ":epoch_budget", type(completed) is int and 0 <= completed <= requested, "receipt-consistency")
    if "parameter_count" in record:
        audit.equal(name + ":parameters", record["parameter_count"], protocol["models"][name]["parameter_count"], "static-arithmetic")
    train_times, validation_times = [], []
    for row in history:
        label = name + f":epoch_{row['epoch']}"
        check_confusion(audit, label + ":validation", row["validation"], data["validation_y"])
        for field in ("training_loss_online_before_each_batch_update", "training_seconds", "validation_seconds"):
            audit.check(label + ":" + field, finite_nonnegative(row[field]), "receipt-consistency")
        train_times.append(row["training_seconds"])
        validation_times.append(row["validation_seconds"])
        rng = np.random.default_rng(np.random.SeedSequence([seed, row["epoch"], 731]))
        permutation_hash = hashlib.sha256(rng.permutation(nt).astype("<i8").tobytes()).hexdigest()
        audit.equal(label + ":permutation", row["permutation_sha256"], permutation_hash, "identity")
    if history:
        best = min(history, key=lambda row: (-row["validation"]["macro_f1"],
                                             row["validation"]["cross_entropy"], row["epoch"]))
        audit.equal(name + ":best_epoch", record["best_epoch"], best["epoch"])
        audit.check(name + ":best_validation_record", record["best_validation"] == best["validation"], "receipt-consistency")
        path = folder / "best_validation_predictions.npz"
        if audit.check(name + ":best_validation_raw_present", path.is_file(), "artifact-coverage"):
            with np.load(path, allow_pickle=False) as archive:
                labels, scores = archive["labels"], archive["scores"]
            audit.check(name + ":best_validation_labels", np.array_equal(labels, data["validation_y"]), "identity")
            check_metric(audit, name + ":best_validation_raw", record["best_validation"], metric_record(scores, labels))
    else:
        audit.equal(name + ":empty_best_epoch", record["best_epoch"], None)
        audit.equal(name + ":empty_best_validation", record["best_validation"], None)
    for filename in ("best_model.pt", "latest_training_state.pt"):
        path = folder / filename
        if history or path.is_file():
            if audit.check(name + ":checkpoint_present:" + filename, path.is_file(), "artifact-coverage"):
                audit.report.setdefault("checkpoint_sha256", {})[name + "/" + filename] = file_hash(path)
    for threshold in specification["validation_f1_thresholds"]:
        observed = record["first_validation_thresholds"][str(threshold)]
        hits = [row for row in history if row["validation"]["macro_f1"] >= threshold]
        label = name + ":threshold_" + str(threshold)
        if not hits:
            audit.equal(label + ":not_observed", observed, None)
            continue
        first = hits[0]
        audit.equal(label + ":first_epoch", observed["epoch"], first["epoch"])
        near(audit, label + ":observed_f1", observed["validation_macro_f1"], first["validation"]["macro_f1"])
        cost = sum(train_times[:first["epoch"]]) + sum(validation_times[:first["epoch"]])
        near(audit, label + ":actual_train_validation_cost", observed["training_plus_validation_seconds"], cost, 1e-8, 1e-10)
        elapsed = observed["science_elapsed_seconds"]
        audit.check(label + ":science_elapsed_bounds", finite_nonnegative(elapsed) and cost <= elapsed + 1e-8
                    and elapsed <= science_elapsed + 1e-8, "receipt-consistency")
    counts, seconds = record["ledger"]["counts"], record["ledger"]["seconds"]
    known_counts = {"training_forward_calls", "training_examples", "backward_calls", "optimizer_updates",
                    "validation_forward_calls", "validation_examples", "validation_passes",
                    "test_forward_calls", "test_examples", "test_passes"}
    audit.check(name + ":all_count_fields_recognized", set(counts) <= known_counts, "receipt-consistency")
    progress = record.get("in_progress")
    partial_batches = 0 if progress is None else progress["batches_completed"]
    if progress is not None:
        audit.equal(name + ":partial_epoch", progress["epoch"], completed + 1)
        audit.check(name + ":partial_batches", type(partial_batches) is int and 0 <= partial_batches <= bt, "receipt-consistency")
        audit.equal(name + ":partial_examples", progress["examples"], min(partial_batches * batch, nt))
        audit.check(name + ":partial_loss_sum", finite_nonnegative(progress["loss_sum"]), "receipt-consistency")
    updates = completed * bt + partial_batches
    audit.equal(name + ":optimizer_updates", counts.get("optimizer_updates", 0), updates)
    forwards, backwards = counts.get("training_forward_calls", 0), counts.get("backward_calls", 0)
    audit.check(name + ":forward_backward_update_order", updates <= backwards <= forwards <= updates + 1
                and forwards <= requested * bt, "receipt-consistency")
    audit.equal(name + ":training_examples", counts.get("training_examples", 0), examples_for_calls(forwards, nt, batch))
    validation_calls = counts.get("validation_forward_calls", 0)
    audit.check(name + ":validation_calls_prefix", completed * bv <= validation_calls <= min((completed + 1) * bv, requested * bv), "receipt-consistency")
    audit.equal(name + ":validation_passes", counts.get("validation_passes", 0), completed)
    audit.equal(name + ":validation_examples", counts.get("validation_examples", 0), examples_for_calls(validation_calls, nv, batch))
    for field, total in (("training", sum(train_times)), ("validation", sum(validation_times))):
        audit.check(name + ":epoch_costs_covered:" + field, seconds.get(field, 0.0) + 1e-8 >= total, "receipt-consistency")
        if progress is None:
            near(audit, name + ":complete_epoch_cost_sum:" + field, seconds.get(field, 0.0), total, 1e-8, 1e-10)
    complete = completed == requested
    audit.equal(name + ":full_training_flag", record["full_training_completed"], complete)
    check_test(audit, name, record, folder, data, complete)
    test_calls = counts.get("test_forward_calls", 0)
    audit.check(name + ":test_calls_require_start", test_calls == 0 or record["test_evaluations_started"] == 1, "receipt-consistency")
    audit.check(name + ":test_call_budget", 0 <= test_calls <= bs, "receipt-consistency")
    audit.equal(name + ":test_examples", counts.get("test_examples", 0), examples_for_calls(test_calls, ns, batch))
    if record["test"] is not None:
        audit.equal(name + ":full_test_calls", test_calls, bs)
    if record["status"] == "complete":
        audit.check(name + ":complete_means_full_schedule_and_test", complete and record["test"] is not None, "receipt-consistency")
        audit.equal(name + ":complete_forward_calls", forwards, requested * bt)
        audit.equal(name + ":complete_backward_calls", backwards, requested * bt)
    elif record["status"] in ("failed", "budget-exhausted"):
        audit.check(name + ":failure_recorded", bool(record.get("error", {}).get("type")), "receipt-consistency")
    else:
        audit.check(name + ":recognized_terminal_status", False, "receipt-consistency")
    check_costs(audit, name, record)
