"""Seven fixed checkpoints, one paid full-metric pass each, no training or selection."""
import numpy as np
import torch
from model import JointLowCost, BUDGET, FEE
from train import parameter_identity
from training_shape import fixed_training_model
from same_mu_support import full_score
from rescore_arrays import need, decode, pin, data_gate, table_gate, compare

ORDER = ("initial_baseline", "mean600", "full_root600", "raw_selected600",
         "cv_n1_600", "cv_n2_600", "same_mu600")


def prepare(raw, plan, record):
    need(tuple(c["name"] for c in plan["columns"]) == ORDER
         and plan["common"]["seed"] == 1103 and plan["common"]["eta"] == 5
         and plan["common"]["fee"] == FEE == 5e-6 and BUDGET == 18000,
         "fixed_seven_column_design")
    decoded = {name: decode(value, name, record["decode"]) for name, value in raw.items()}
    data, cohort = decoded["train"], decoded["cohort"]
    indices = data_gate(data, cohort, plan)
    old_initial = decoded["old_initial_full"]
    table_gate(old_initial, data["id"], True)
    table_gate(decoded["old_initial_legacy"], data["id"], False)
    base = decoded["old_context_baseline"]
    need(set(base) == {"id", "metrics", "train_ids"} and base["metrics"].dtype == np.dtype("<f8")
         and base["metrics"].shape == (512, 4)
         and base["id"].dtype == base["train_ids"].dtype == np.dtype("<i8")
         and base["id"].tobytes() == cohort["id"].tobytes()
         and base["train_ids"].tobytes() == data["id"].tobytes()
         and base["metrics"].tobytes() == old_initial["metrics"][indices].tobytes(),
         "old_C512_baseline_is_exact_copy_of_old_initial")
    models, old_tables, buffers = {}, {}, None
    for column in plan["columns"]:
        name = column["name"]
        generator, actor = decoded[column["generator"]], decoded[column["actor"]]
        need(all(v.dtype.kind == "f" and np.isfinite(v).all()
                 for v in (*generator.values(), *actor.values())), "finite_retained_weight_arrays")
        model = JointLowCost(generator, actor)
        model.set_arm("joint")
        layout = fixed_training_model(model)
        need(layout == {"parameters": 18, "buffers": 3, "modules": 2}, "original_complete_model_layout")
        need(all(not m._forward_hooks and not m._forward_pre_hooks and not m._backward_hooks
                 for m in model.modules()), "no_added_model_hooks")
        actual = parameter_identity(model)
        need(actual == column["parameter_after"], "exact_fixed_endpoint_18_parameters:" + name)
        if name == "initial_baseline":
            need(actual == plan["common"]["original_initial"]["parameter_before"],
                 "original_1103_initial_18_not_STEP600")
        observed_buffers = {key: pin(value.detach().numpy()) for key, value in model.named_buffers()}
        if buffers is None:
            buffers = observed_buffers
        need(observed_buffers == buffers, "same_retained_coordinate_and_cost_buffers")
        old = decoded[column["old"]]
        table_gate(old, data["id"], column["old_full"])
        models[name], old_tables[name] = model, old
        record["endpoints"][name] = dict(parameter_before=actual, parameter_after=None,
            buffers_before=observed_buffers, buffers_after=None, model_layout=layout,
            score_completed=False, summary=None, old_comparison=None)
    record["data_join"] = dict(P_ids=pin(data["id"]), C_ids=pin(cohort["id"]),
        C_row_indices=indices.tolist(), old_baseline=pin(base["metrics"]),
        original_initial_parameters=plan["common"]["original_initial"]["parameter_before"])
    return data, cohort, indices, models, old_tables, decoded["old_initial_legacy"]


def score(prepared, plan, deadline, record, artifacts):
    data, cohort, indices, models, old_tables, legacy = prepared
    work = record["score_work"]
    for name in ORDER:
        record["attempted"].append(name)
        values, summary = full_score(models[name], data, deadline, name, work)
        table_gate(values, data["id"], True)
        artifacts[name + ".P1078.npz"] = values
        artifacts[name + ".C512.npz"] = {k: value[indices].copy(order="C") for k, value in values.items()}
        need(artifacts[name + ".C512.npz"]["id"].tobytes() == cohort["id"].tobytes(), "new_C_order")
        row = record["endpoints"][name]
        row["parameter_after"] = parameter_identity(models[name])
        row["buffers_after"] = {k: pin(v.detach().numpy()) for k, v in models[name].named_buffers()}
        need(row["parameter_after"] == row["parameter_before"]
             and row["buffers_after"] == row["buffers_before"]
             and all(p.grad is None for p in models[name].parameters()), "no_parameter_update_or_reverse")
        differences, report = compare(old_tables[name], values, name, record["comparison"])
        artifacts[name + ".old_field_words.npz"] = differences
        if name == "initial_baseline":
            extra, old_report = compare(legacy, values, "initial_legacy", record["comparison"])
            artifacts["initial_baseline.legacy_field_words.npz"] = extra
            row["old_legacy_comparison"] = old_report
        row.update(score_completed=True, summary=summary, old_comparison=report)
        record["completed"].append(name)
    totals = fold_work(work)
    expected = plan["work"]
    need(len(work["full_score_calls"]) == expected["batches"]
         and work["full_summary_contexts"] == expected["contexts"]
         and totals["linear_attempted_mac"] == totals["linear_returned_mac"] == expected["linear_MAC"]
         and totals["moment_exp_attempted_elements"] == totals["moment_exp_returned_elements"] == expected["leaf_exp"]
         and totals["metric_scalar_attempted"] == totals["metric_scalar_returned"] == expected["metric_scalar"]
         and all(row["returned"] and row["work"]["completed"] and row["work"]["first_error"] is None
                 for row in work["full_score_calls"]), "complete_seven_paid_score_ledger")
    record["complete_cost"] = totals


def fold_work(work):
    keys = ("linear_attempted_mac", "linear_returned_mac", "moment_exp_attempted_elements",
            "moment_exp_returned_elements", "metric_scalar_attempted", "metric_scalar_returned")
    return {key: sum(row["work"][key] for row in work["full_score_calls"]) for key in keys}


def new_record():
    return dict(attempted=[], completed=[], endpoints={}, data_join=None, complete_cost=None,
        score_work=dict(phase="not_started", full_score_calls=[], full_summary_contexts=0),
        decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        comparison=dict(compared_elements=0, comparisons={}),
        training_updates=0, reverse_calls=0, random_draws=0, root_log_calls=0,
        hard_constraint_evaluation="not_evaluated; complete current-epoch P/C tables are saved",
        physical_qplus="not_run", external_domain="not_run", mixture_dispatch="not_run")
