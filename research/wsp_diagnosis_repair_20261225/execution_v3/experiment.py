"""Finite three-checkpoint comparison; selection is completed before test access."""
import hashlib
import json
import os
import time
from pathlib import Path

from binding import atomic_json, sha
from numerical_qualification import qualify_thread_modes


def byte_identity(state):
    digest = hashlib.sha256()
    for name in sorted(state):
        tensor = state[name].detach().cpu().contiguous()
        digest.update(name.encode() + b"\0")
        digest.update(str(tensor.dtype).encode() + b"\0")
        digest.update(json.dumps(list(tensor.shape)).encode() + b"\0")
        digest.update(tensor.numpy().tobytes())
    return digest.hexdigest()


def save_tensor(path, value, torch):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".partial")
    with temp.open("wb") as stream:
        torch.save(value, stream); stream.flush(); os.fsync(stream.fileno())
    os.replace(temp, path)
    return sha(path.read_bytes())


def clone(state):
    return {k: v.detach().clone() for k, v in state.items()}


def features(model, images, torch):
    with torch.no_grad():
        return torch.cat([model.features(batch) for batch in images.split(256)])


def full_logits(model, images, torch):
    with torch.no_grad():
        return torch.cat([model(batch) for batch in images.split(256)])


def batched_head(H, W, b, torch):
    with torch.no_grad():
        return torch.cat([torch.nn.functional.linear(h, W, b) for h in H.split(256)])


def paired(pred, source, labels):
    good = pred == labels; old = source == labels
    return {"newly_correct": int((good & ~old).sum()),
            "previously_correct_lost": int((~good & old).sum())}


def qualify(torch, np, rank_pass):
    H = torch.tensor([[.2, -.3], [.5, .7], [-.8, .1], [.3, .2]], dtype=torch.float64)
    W = (torch.arange(20, dtype=torch.float64).reshape(10, 2) / 100).requires_grad_()
    y = torch.tensor([0, 1, 2, 9]); b = torch.zeros(10, dtype=torch.float64)
    loss = torch.nn.functional.cross_entropy(torch.nn.functional.linear(H, W, b), y)
    gradient = torch.autograd.grad(loss, W)[0].detach().numpy()
    logits = H.numpy() @ W.detach().numpy().T
    p = np.exp(logits - logits.max(axis=1, keepdims=True)); p /= p.sum(axis=1, keepdims=True)
    p[np.arange(4), y.numpy()] -= 1
    reference = p.T @ H.numpy() / 4
    error = float(np.max(np.abs(reference - gradient)))
    assert error < 1e-12, "CE_GRADIENT_QUALIFICATION"
    optimizer = torch.optim.Adam([W], lr=.001)
    group = optimizer.param_groups[0]
    assert group["betas"] == (.9, .999) and group["eps"] == 1e-8
    assert group["weight_decay"] == 0 and group["amsgrad"] is False
    source = np.ones(10) * .8
    changed = source.copy(); changed[0] -= .02; changed[1] += .03
    assert rank_pass(source, changed) and not rank_pass(source, source)
    changed[0] -= .000001
    assert not rank_pass(source, changed), "RETENTION_GATE_QUALIFICATION"
    return {"CE_gradient_max_absolute_error": error,
            "Adam_defaults_checked": ["betas", "eps", "weight_decay", "amsgrad"],
            "gate_cases": 3, "synthetic_optimizer_steps": 0, "real_model_updates": 0}


def select_case(case, state, repair, validation, cfg, output, activity, persist_activity,
                MLP32, m, rank_pass, torch, np):
    identifier = case["id"]; folder = output / identifier
    folder.mkdir(parents=True, exist_ok=False)
    assert set(state) == {"features.1.weight", "features.1.bias", "classifier.weight", "classifier.bias"}
    assert all(v.dtype == torch.float32 and v.device.type == "cpu" and bool(v.isfinite().all()) for v in state.values())
    original_identity = byte_identity(state)
    model = MLP32().cpu().eval(); model.load_state_dict(state, strict=True)
    x, y = repair; vx, vy = validation
    H = features(model, x, torch); V = features(model, vx, torch)
    W = state[m.WEIGHT]; b = state[m.BIAS]
    row, logits, before_repair = m.diagnose(H, y, state)
    source_prediction = logits.argmax(1)
    source_validation_prediction = torch.nn.functional.linear(V, W, b).argmax(1)
    source_validation = m.metric(source_validation_prediction, vy)
    # Identical batches bind cached arithmetic to the actual full model.
    for images, hidden in [(x, H), (vx, V)]:
        actual = full_logits(model, images, torch)
        expected = batched_head(hidden, W, b, torch)
        assert m.byte_equal(actual, expected), "FULL_MODEL_CACHE_NOOP"
        assert torch.equal(actual.argmax(1), torch.nn.functional.linear(hidden, W, b).argmax(1)), "CACHED_BATCH_DECISION_MISMATCH"
    source_file = folder / "source.pt"
    save_tensor(source_file, state, torch)
    reloaded = torch.load(source_file, map_location="cpu", weights_only=True)
    assert byte_identity(reloaded) == original_identity, "SOURCE_SERIALIZATION"
    case_result = {"id": identifier, "source_sha256": case["sha256"],
        "source_tensor_identity": original_identity, "diagnosed_row": row,
        "diagnosis_uses_only_repair_labels": True, "source_repair": before_repair,
        "source_validation": source_validation, "qualification": {"full_model_cache_noop": True,
        "source_serialization": True, "feature_dtype": str(H.dtype)}, "candidates": [],
        "choices": {}, "costs": {}, "completed_Adam_updates": 0}
    atomic_json(folder / "selection_in_progress.json", case_result)
    candidates = {}; menus = {}

    def evaluate(tag, proposal, editable_row=None):
        weight = proposal.weight; details = dict(proposal.metadata)
        item = {"id": tag, "metadata": details, "editable_row": editable_row,
                "valid": False, "weight_file": None}
        if weight is not None:
            item["valid"] = bool(m.valid_weight(state, weight, editable_row))
            if "constraints_valid" in details:
                item["valid"] = item["valid"] and bool(details["constraints_valid"])
            file = folder / "weights" / (tag + ".pt")
            item["weight_file"] = str(file.relative_to(output))
            item["weight_file_sha256"] = save_tensor(file, weight.detach().cpu(), torch)
            loaded = torch.load(file, map_location="cpu", weights_only=True)
            assert m.byte_equal(loaded, weight), "CANDIDATE_SERIALIZATION"
            item["weight_byte_sha256"] = sha(loaded.contiguous().numpy().tobytes())
            item["update_Frobenius"] = float((loaded.double() - W.double()).norm())
            if bool(loaded.isfinite().all()) and loaded.shape == W.shape:
                with torch.no_grad():
                    rp = torch.nn.functional.linear(H, loaded, b).argmax(1)
                    vp = torch.nn.functional.linear(V, loaded, b).argmax(1)
                item["repair"] = m.metric(rp, y); item["validation"] = m.metric(vp, vy)
                item["repair_paired"] = paired(rp, source_prediction, y)
                item["validation_paired"] = paired(vp, source_validation_prediction, vy)
                item["validation_admissible"] = bool(item["valid"] and rank_pass(
                    np.asarray(source_validation["recall"]), np.asarray(item["validation"]["recall"])))
        candidates[tag] = item; case_result["candidates"].append(item)
        atomic_json(folder / "candidates" / (tag + ".json"), item)
        atomic_json(folder / "selection_in_progress.json", case_result)
        return tag

    arithmetic = qualify_thread_modes(state, x, y, row, cfg["historical_analytical"], m, torch,
                                        folder / "ARITHMETIC_THREAD_QUALIFICATION.json")
    case_result["costs"]["arithmetic_environment_qualification"] = {
        "CPU_seconds": arithmetic["CPU_seconds"], "wall_seconds": arithmetic["wall_seconds"],
        "extra_original_direction_invocations": arithmetic["extra_original_direction_invocations"]}
    atomic_json(folder / "selection_in_progress.json", case_result)
    # Match the unchanged original baseline's explicit arithmetic thread setting.
    torch.set_num_threads(2)
    wall = time.perf_counter(); cpu = time.process_time()
    directions, ridge = m.directions(state, x, y, row, cfg["historical_analytical"])
    # The original comparison function sets two Torch threads. Affinity remains one CPU.
    original_thread_count = torch.get_num_threads(); torch.set_num_threads(1)
    case_result["costs"]["analytical_directions_and_original_equality_check"] = {
        "CPU_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
        "ridge": ridge, "original_baseline_Torch_threads": original_thread_count}
    for mode, editable in [("all", None), ("row", row)]:
        selected = directions["all" if mode == "all" else "localized"]
        menu = []
        for proposal in m.analytical_grid(state, selected, cfg["settings"]["strengths"],
                                          cfg["settings"]["direction_order"], editable):
            menu.append(evaluate("analytical_" + mode + "_" + proposal.id, proposal, editable))
        menus["analytical_" + mode + "_damped"] = menu
        menus["analytical_" + mode + "_full"] = [key for key in menu if candidates[key]["metadata"]["alpha"] == 1.]
    wall = time.perf_counter(); cpu = time.process_time()
    proposals, audit, _ = m.constrained_grid(state, H, y, logits, row,
        cfg["historical_analytical"]["margin"], cfg["settings"]["constraint"], cfg["settings"]["strengths"])
    case_result["costs"]["QP"] = {"CPU_seconds": time.process_time() - cpu,
                                      "wall_seconds": time.perf_counter() - wall}
    case_result["QP_audit"] = audit
    atomic_json(folder / "QP_audit.json", audit)
    menu = [evaluate(proposal.id, proposal, row) for proposal in proposals]
    menus["qp_damped"] = menu
    menus["qp_full"] = [key for key in menu if candidates[key]["metadata"]["alpha"] == 1.]
    adam_config = cfg["settings"]["adam"]
    assert adam_config["epochs"] == 1000 and len(y) == 200 and adam_config["batch_size"] == 50
    for mode, editable in [("all", None), ("row", row)]:
        generator = m.adam(state, H, y, editable, adam_config)
        menu = []; used_cpu = used_wall = 0.
        for epoch in range(1, 1001):
            activity["inflight"] = {"case": identifier, "method": "adam_" + mode, "epoch": epoch,
                                    "possible_unrecorded_updates_if_interrupted": [0, 4]}
            persist_activity()
            wall = time.perf_counter(); cpu = time.process_time()
            proposal = next(generator)
            used_cpu += time.process_time() - cpu; used_wall += time.perf_counter() - wall
            assert proposal.metadata["epoch"] == epoch
            activity["completed_Adam_updates"] += 4; case_result["completed_Adam_updates"] += 4
            activity["inflight"] = None; persist_activity()
            if epoch in adam_config["candidate_epochs"]:
                menu.append(evaluate("adam_" + mode + "_" + proposal.id, proposal, editable))
        try:
            next(generator)
        except StopIteration:
            pass
        else:
            raise AssertionError("ADAM_HORIZON_EXCEEDED")
        case_result["costs"]["adam_" + mode] = {"CPU_seconds": used_cpu, "wall_seconds": used_wall,
                                                    "epochs": 1000, "actual_updates": 4000}
        menus["adam_" + mode + "_capped"] = menu
    assert byte_identity(state) == original_identity, "SOURCE_MUTATED"
    ordered = ["analytical_all_full", "analytical_row_full", "analytical_all_damped", "analytical_row_damped",
               "adam_all_capped", "adam_row_capped", "qp_full", "qp_damped"]
    expected_budgets = [3, 3, 9, 9, 10, 10, 2, 5]
    for family, budget in zip(ordered, expected_budgets):
        menu = menus[family]; assert 1 + len(menu) == budget
        eligible = [(round(float(candidates[key]["validation"]["balanced_accuracy"]), 14),
                     -candidates[key]["update_Frobenius"], -index, key)
                    for index, key in enumerate(menu) if candidates[key].get("validation_admissible")]
        chosen = max(eligible)[3] if eligible else "source"
        deployed = clone(state)
        if chosen != "source":
            deployed[m.WEIGHT] = torch.load(output / candidates[chosen]["weight_file"], weights_only=True, map_location="cpu")
        assert all(m.byte_equal(state[k], deployed[k]) for k in state if k != m.WEIGHT), "IMMUTABLE_TENSOR_CHANGED"
        identity = byte_identity(deployed); selected_file = folder / "selected" / (identity + ".pt")
        if not selected_file.exists():
            save_tensor(selected_file, deployed, torch)
        check = torch.load(selected_file, weights_only=True, map_location="cpu")
        assert byte_identity(check) == identity
        model.load_state_dict(check, strict=True)
        actual = full_logits(model, vx, torch); expected = batched_head(V, check[m.WEIGHT], b, torch)
        assert m.byte_equal(actual, expected), "SELECTED_FULL_MODEL_CACHE_MISMATCH"
        assert torch.equal(actual.argmax(1), torch.nn.functional.linear(V, check[m.WEIGHT], b).argmax(1)), "SELECTED_BATCH_DECISION_MISMATCH"
        case_result["choices"][family] = {"selected": chosen, "accepted": chosen != "source",
            "logical_validation_budget_including_source": budget,
            "valid_changed_candidates": sum(bool(candidates[key]["valid"]) for key in menu),
            "selected_file": str(selected_file.relative_to(output)), "selected_file_sha256": sha(selected_file.read_bytes()),
            "selected_tensor_identity": identity, "actual_full_model_validation_verified": True}
    assert case_result["completed_Adam_updates"] == 8000
    case_result["unique_changed_candidates_evaluated"] = len(candidates)
    case_result["source_tensor_identity_after"] = byte_identity(state)
    case_result["science_selection_complete"] = True
    atomic_json(folder / "SELECTION.json", case_result)
    return case_result


def score_case(case, state, selection, test, output, MLP32, m, rank_pass, torch, np):
    x, y = test; model = MLP32().cpu().eval(); model.load_state_dict(state, strict=True)
    H = features(model, x, torch); original = full_logits(model, x, torch)
    assert m.byte_equal(original, batched_head(H, state[m.WEIGHT], state[m.BIAS], torch))
    original_prediction = original.argmax(1); source = m.metric(original_prediction, y)
    outcomes = {}; tested = {}
    for family, choice in selection["choices"].items():
        key = choice["selected_tensor_identity"]
        if key not in tested:
            path = output / choice["selected_file"]
            assert sha(path.read_bytes()) == choice["selected_file_sha256"]
            changed = torch.load(path, weights_only=True, map_location="cpu")
            assert byte_identity(changed) == key
            assert all(m.byte_equal(state[k], changed[k]) for k in state if k != m.WEIGHT)
            if key == selection["source_tensor_identity"]:
                actual = original
            else:
                model.load_state_dict(changed, strict=True); actual = full_logits(model, x, torch)
                assert m.byte_equal(actual, batched_head(H, changed[m.WEIGHT], changed[m.BIAS], torch)), "TEST_FULL_MODEL_CACHE_MISMATCH"
            prediction = actual.argmax(1)
            tested[key] = {"test": m.metric(prediction, y), "paired": paired(prediction, original_prediction, y),
                           "prediction_sha256": sha(prediction.numpy().tobytes())}
        result = tested[key]; deployed = result["test"]
        outcomes[family] = {**choice, "source_test": source, "deployed_test": deployed,
            "test_gain_pp": 100 * (deployed["balanced_accuracy"] - source["balanced_accuracy"]),
            "worst_class_recall_loss_pp": 100 * max(a - b for a, b in zip(source["recall"], deployed["recall"])),
            "heldout_success": bool(choice["accepted"] and rank_pass(np.asarray(source["recall"]), np.asarray(deployed["recall"]))),
            "test_paired": result["paired"], "prediction_sha256": result["prediction_sha256"]}
    record = {"id": case["id"], "source_sha256": case["sha256"], "choices_were_sealed_before_test": True,
              "test_rows": len(y), "unique_selected_parameter_states": len(tested), "methods": outcomes}
    atomic_json(output / case["id"] / "TEST_RESULT.json", record)
    return record
