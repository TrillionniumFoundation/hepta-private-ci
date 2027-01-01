"""Fixed proposal/selection adapter; calls only pinned original computation nodes."""
from __future__ import annotations
import math

EPOCHS = (1, 2, 5, 10, 20, 50, 100, 300, 1000)
STRENGTHS = (0.25, 0.5, 0.75, 1.0)
ORDER = ("ridge", "pinv")
ADAM = {"epochs": 1000, "learning_rate": 0.001, "batch_seed": 20261118,
        "batch_size": 50, "seed": 42, "cpu_threads": 4}
WEIGHT = "classifier.weight"
BIAS = "classifier.bias"

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def tensor_bytes(t):
    return t.detach().cpu().contiguous().numpy().tobytes()

def changed_words(a, b):
    x, y = tensor_bytes(a), tensor_bytes(b)
    need(len(x) == len(y) and len(x) % 4 == 0, "F32 word extent")
    return sum(x[i:i+4] != y[i:i+4] for i in range(0, len(x), 4))

def validate_source(torch, state):
    expected = {"features.1.weight": (32, 784), "features.1.bias": (32,),
                WEIGHT: (10, 32), BIAS: (10,)}
    need(isinstance(state, dict) and set(state) == set(expected), "MLP32 parameter namespace")
    for k, shape in expected.items():
        t = state[k]
        need(isinstance(t, torch.Tensor) and tuple(t.shape) == shape
             and t.dtype == torch.float32 and t.device.type == "cpu"
             and not t.requires_grad and bool(t.isfinite().all()), "source tensor " + k)
    need(sum(t.numel() for t in state.values()) == 25450, "source parameter count")

def head_candidate(torch, nodes, state, tag, weight, bias, group, row, metadata, writer):
    need(tuple(weight.shape) == (10, 32) and tuple(bias.shape) == (10,), "candidate shape")
    need(weight.dtype == bias.dtype == torch.float32 and weight.device.type == bias.device.type == "cpu",
         "candidate F32 CPU type")
    need(bool(weight.isfinite().all()) and bool(bias.isfinite().all()), "finite head")
    weight = weight.detach().clone()
    bias = bias.detach().clone()
    wc, bc = changed_words(state[WEIGHT], weight), changed_words(state[BIAS], bias)
    if group == "source":
        need(wc == bc == 0, "source changed")
    elif group == "bias_outlier":
        need(wc == 0 and bc <= 1, "bias-only write set")
    else:
        need(bc == 0 and nodes.methods.valid_weight(state, weight, row), "weight-only permission")
        need(wc <= (320 if row is None else 32), "weight coordinate cap")
    # New transparent selection adapter uses F64 Frobenius update norm.
    # The missing historical panel's norm arithmetic is not asserted.
    wd = (weight.double() - state[WEIGHT].double()).reshape(-1)
    bd = (bias.double() - state[BIAS].double()).reshape(-1)
    norm = float(torch.linalg.vector_norm(torch.cat((wd, bd))))
    need(math.isfinite(norm), "finite update norm")
    meta = dict(metadata)
    meta.update({"tag": tag, "group": group, "diagnosed_row": row,
                 "weight_words_changed": wc, "bias_words_changed": bc,
                 "update_l2_F64": norm, "hidden_tensors_changed": 0})
    descriptor = writer(tag, weight, bias, meta)
    return {"tag": tag, "weight": weight, "bias": bias, "metadata": meta,
            "artifact": descriptor, "metrics": {}}

def build_case(torch, nodes, state, repair, writer, event, counts):
    validate_source(torch, state)
    original = {k: tensor_bytes(v) for k, v in state.items()}
    torch.manual_seed(42)
    counts["case_manual_seed_calls"] += 1
    torch.set_num_threads(2)
    x, y = repair
    need(len(y) == 200, "fixed repair count")
    counts["activation_attempts"] += 1
    H = nodes.methods.activation(state, x)
    counts["activation_returns"] += 1
    counts["diagnose_attempts"] += 1
    row, _, source_repair = nodes.methods.diagnose(H, y, state)
    counts["diagnose_returns"] += 1
    need(type(row) is int and 0 <= row < 10, "repair-only diagnosed row")
    counts["directions_attempts"] += 1
    directions, ridge = nodes.methods.directions(
        state, x, y, row, {"margin": 3.0, "ridge_factor": 1.0, "pinv_rtol": 1e-5})
    counts["directions_returns"] += 1
    # Source provenance: every completed original directions call performed
    # its own solve/pinv and the original baseline parity solve/pinv.
    counts["linear_solve_returns_source_inferred"] += 2
    counts["pinv_returns_source_inferred"] += 2
    proposals = []
    def add(tag, weight, bias, group, permitted_row, extra):
        counts["candidate_persist_attempts"] += 1
        p = head_candidate(torch, nodes, state, tag, weight, bias, group, permitted_row, extra, writer)
        counts["candidate_persist_returns"] += 1
        proposals.append(p)
    add("source", state[WEIGHT], state[BIAS], "source", None, {})
    counts["bias_outlier_attempts"] += 1
    biased, bm = nodes.baselines.bias_outlier(state)
    counts["bias_outlier_returns"] += 1
    need(set(biased) == set(state), "bias return namespace")
    need(all(tensor_bytes(biased[k]) == original[k] for k in state if k != BIAS), "bias modified nonbias input")
    add("bias_outlier", biased[WEIGHT], biased[BIAS], "bias_outlier", None, bm)
    for mode in ("all", "localized"):
        allowed_row = None if mode == "all" else row
        group = "analytic_" + mode
        counts["analytical_grid_attempts"] += 1
        n = 0
        for p in nodes.methods.analytical_grid(state, directions[mode], STRENGTHS, ORDER, row=allowed_row):
            add(group + "/" + p.id, p.weight, state[BIAS], group, allowed_row, p.metadata)
            n += 1
        need(n == 8, "fixed analytic grid incomplete")
        counts["analytical_grid_returns"] += 1
        counts["analytic_proposals"] += n
    for mode in ("all", "localized"):
        torch.set_num_threads(4)
        allowed_row = None if mode == "all" else row
        group = "adam_" + mode
        counts["adam_generator_attempts"] += 1
        seen = 0
        kept = 0
        event({"event": "adam_trajectory_intent", "mode": mode, "epochs": 1000,
               "learning_rate": 0.001, "batch_seed": 20261118}, sync=True)
        for p in nodes.methods.adam(state, H, y, allowed_row, dict(ADAM)):
            e = p.metadata["epoch"]
            need(type(e) is int and e == seen + 1 and p.id == "epoch_" + format(e, "04d"), "epoch order")
            seen = e
            counts["adam_epoch_yields"] += 1
            counts["training_head_forwards_source_inferred_completed"] += 4
            counts["backwards_source_inferred_completed"] += 4
            counts["optimizer_steps_source_inferred_completed"] += 4
            counts["randperm_calls_source_inferred_completed"] += 1
            event({"event": "adam_epoch_return", "mode": mode, "epoch": e,
                   "four_batch_returns_source_inferred": True}, sync=False)
            if e in EPOCHS:
                add(group + "/" + p.id, p.weight, state[BIAS], group, allowed_row, p.metadata)
                kept += 1
                counts["adam_snapshots_persisted"] += 1
                event({"event": "fixed_snapshot_durable", "mode": mode, "epoch": e,
                       "artifact": proposals[-1]["artifact"]}, sync=True)
        need(seen == 1000 and kept == 9, "fixed Adam trajectory incomplete")
        counts["adam_generator_returns"] += 1
        event({"event": "adam_trajectory_return", "mode": mode, "epoch_yields": seen,
               "fixed_snapshots": kept, "early_stopping": False}, sync=True)
    need(len(proposals) == 36 and len({p["tag"] for p in proposals}) == 36, "fixed 36 slot menu")
    need(all(tensor_bytes(state[k]) == original[k] for k in state), "source state mutated")
    torch.set_num_threads(4)
    return {"diagnosed_row": row, "original_repair_diagnosis_metric": source_repair,
            "ridge_regularizer": ridge, "proposals": proposals,
            "source_parameter_identity_preserved": True}

def retained(source, candidate):
    need(len(source["recall"]) == len(candidate["recall"]) == 10, "recall vector")
    return all(a - b <= 0.02 for a, b in zip(source["recall"], candidate["recall"]))

def select_from_saved_validation(proposals):
    """New transparent fixed-menu selector, never reads test metrics."""
    need(len(proposals) == 36, "proposal count before selection")
    by = {p["tag"]: p for p in proposals}
    source = by["source"]
    before = source["metrics"]["validation"]
    records = {}
    for group in ("analytic_all", "analytic_localized", "adam_all", "adam_localized"):
        menu = [source] + [p for p in proposals if p["metadata"]["group"] == group]
        expected = 9 if group.startswith("analytic") else 10
        need(len(menu) == expected, "validation menu budget")
        eligible = [(i, p) for i, p in enumerate(menu)
                    if retained(before, p["metrics"]["validation"])]
        eligible.sort(key=lambda z: (-z[1]["metrics"]["validation"]["balanced_accuracy"],
                                     z[1]["metadata"]["update_l2_F64"], z[0]))
        winner = eligible[0][1]
        if winner["metrics"]["validation"]["balanced_accuracy"] <= before["balanced_accuracy"]:
            winner = source
        records[group] = {
            "selected_tag": winner["tag"], "logical_validation_budget": expected,
            "strict_improvement": winner["tag"] != "source",
            "rule": "max retained BA; min F64 update L2; earlier menu order; strict positive gain",
            "test_metrics_read": False,
        }
    baseline = [source, by["analytic_all/ridge_1.00"], by["analytic_all/pinv_1.00"]]
    winner = source
    best = before["balanced_accuracy"]
    for p in baseline[1:]:
        current = p["metrics"]["validation"]
        if retained(before, current) and current["balanced_accuracy"] > best:
            winner, best = p, current["balanced_accuracy"]
    records["source_ridge_pinv"] = {
        "selected_tag": winner["tag"], "logical_validation_budget": 3,
        "physical_original_validation_choice_calls": 0,
        "existing_metrics_reused": True, "test_metrics_read": False,
        "rule": "source/ridge/pinv original strict-improvement order",
    }
    # The original data-free bias rule is reported raw, not changed by a new optimizer.
    records["bias_outlier_raw"] = {
        "selected_tag": "bias_outlier", "generated_without_examples": True,
        "validation_retention_pass": retained(before, by["bias_outlier"]["metrics"]["validation"]),
        "test_metrics_read": False, "production_adoption": False,
    }
    return records

def state_with_head(source, proposal):
    result = dict(source)
    result[WEIGHT] = proposal["weight"]
    result[BIAS] = proposal["bias"]
    return result
