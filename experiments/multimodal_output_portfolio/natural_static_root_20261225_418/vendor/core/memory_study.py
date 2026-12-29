"""One fixed paired memory/objective study on the previously used 8+8 bank."""
import hashlib
import json
import time
import torch
from memory_codec import reward_corruption_check
from memory_inputs import Bank
from memory_objective import actual_score, actual_panel, copy_only_score, soft_logmoment
from memory_parameters import anchor, snapshot, proposal, words
from memory_rollout import generate, ACTUAL, SOFT, tensor_bytes
from memory_selection import NAMES, select
from memory_store import Store, retain_tree
from pooled_objective import aggregate


def save_array_blocks(store, prefix, named):
    offset, parts, rows = 0, [], []
    for name, value in named:
        raw = words(value)
        rows.append({"name": name, "shape": list(value.shape), "dtype": str(value.dtype),
                     "offset": offset, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        parts.append(raw)
        offset += len(raw)
    stored = store.write(prefix+".words", b"".join(parts))
    store.json(prefix+".json", {"blocks": rows, **stored})


def panel(store, prefix, parameters, observations, targets, decoder):
    model, body, projection = parameters
    before = snapshot(*parameters)
    trees = []
    for observation in observations:
        store.check_time(prefix+" generation context "+str(observation.index))
        started = time.perf_counter()
        tree = generate(model, observation.embedding, observation.mask, body, projection,
                        observation.memories, representation=ACTUAL, decoder=decoder)
        generated = time.perf_counter()
        retain_tree(store, f"{prefix}/context_{observation.index:02d}", tree, model,
                    parameter_sha256=before[1]["sha256"])
        store.json(f"{prefix}/context_{observation.index:02d}/GENERATION_TIMING.json", {
            "model_seconds": generated-started, "persistence_seconds": time.perf_counter()-generated})
        trees.append(tree)
    trees = tuple(trees)
    # If targets is a callable, its first read happens after all eight trees.
    target_rows = targets() if callable(targets) else targets
    if len(trees) != 8 or len(target_rows) != 8:
        raise ValueError("Complete eight-context panel")
    records = []
    for observation, tree, target in zip(observations, trees, target_rows):
        store.check_time(prefix+" scoring context "+str(observation.index))
        started = time.perf_counter()
        reward_corruption_check(observation.memories, target)
        record = actual_score(tree, target)
        record["context_index"] = observation.index
        record["scoring_seconds"] = time.perf_counter()-started
        records.append(record)
        store.json(f"{prefix}/context_{observation.index:02d}/SCORE.json", record)
    result = actual_panel(records)
    store.json(prefix+"/PANEL.json", result)
    if snapshot(*parameters) != before:
        raise ValueError("Full model changed during read-only actual evaluation")
    return result, trees, target_rows


def soft_panel(parameters, observations, targets, store=None, prefix="gradients/soft_target_free"):
    model, body, projection = parameters
    trees = []
    for observation in observations:
        if store is not None:
            store.check_time("soft generation context "+str(observation.index))
        tree = generate(model, observation.embedding, observation.mask, body, projection,
                        observation.memories, representation=SOFT, decoder="memory")
        trees.append(tree)
        if store is not None:
            store.json(f"{prefix}/context_{observation.index:02d}.json", {
                "input_identity": tree.input_identity,
                "physical_f64_hex": [tensor_bytes(n.state.physical).hex() for n in tree.nodes],
                "policy_f64_hex": [tensor_bytes(n.policy).hex() for n in tree.nodes],
                "head_sha256": [o.head_sha256 for o in tree.outputs],
                "terminal_probability": [float(l.probability.detach()) for l in tree.leaves]})
    target_rows = targets() if callable(targets) else targets
    moments = tuple(soft_logmoment(t, target) for t, target in zip(trees, target_rows))
    result = aggregate(moments)
    values = {"pooled_ce": float(result.pooled_ce.detach()),
              "mean_conditional_ce": float(result.mean_conditional_ce.detach()),
              "context_ce": result.conditional_ce.detach().tolist(),
              "root_weights": result.weights.detach().tolist(),
              "log_moments": [float(v.detach()) for v in moments],
              "actual_codec_gradient_claimed": False}
    return result, values


def fixed_gradients(parameters, observations, targets, store):
    started = time.perf_counter()
    result, values = soft_panel(parameters, observations, targets, store)
    forward_seconds = time.perf_counter()-started
    active = parameters[0].named_optimizer_tensors(parameters[1], parameters[2])
    tensors = tuple(value for _, value in active)
    store.check_time("pooled full gradient")
    started = time.perf_counter()
    pooled = torch.autograd.grad(result.loss, tensors, retain_graph=True, allow_unused=True)
    pooled_backward_seconds = time.perf_counter()-started
    store.check_time("conditional full gradient")
    started = time.perf_counter()
    conditional = torch.autograd.grad(-result.mean_conditional_ce, tensors, allow_unused=True)
    conditional_backward_seconds = time.perf_counter()-started
    gradients = {}
    for label, found in (("pooled", pooled), ("conditional", conditional)):
        named = tuple((name, torch.zeros_like(value) if grad is None else grad.detach().clone())
                      for (name, value), grad in zip(active, found))
        if not all(bool(torch.isfinite(g).all()) for _, g in named):
            raise ValueError("Finite complete proposal gradient")
        gradients[label] = named
        save_array_blocks(store, "gradients/"+label, named)
    squared_difference = sum(float((a.to(torch.float64)-b.to(torch.float64)).square().sum())
                             for (_, a), (_, b) in zip(gradients["pooled"], gradients["conditional"]))
    values.update(gradient_squared_difference=squared_difference,
                  objectives_share_one_frozen_forward_graph=True,
                  updates_per_candidate=1, training_cases=8,
                  seconds={"soft_forward_and_reward": forward_seconds,
                           "pooled_backward": pooled_backward_seconds,
                           "conditional_backward": conditional_backward_seconds})
    store.json("gradients/OBJECTIVES.json", values)
    return gradients, values


def check_anchor_pair(legacy_trees, memory_trees):
    checked = 0
    for legacy, memory in zip(legacy_trees, memory_trees):
        if len(legacy.nodes) != len(memory.nodes) or len(legacy.outputs) != len(memory.outputs):
            raise AssertionError("Same-anchor complete-law counts differ")
        for a, b in zip(legacy.nodes, memory.nodes):
            if tensor_bytes(a.state.physical) != tensor_bytes(b.state.physical) or a.policy_words != b.policy_words:
                raise AssertionError("Zero feedback projection must preserve anchor physical/actor words")
            checked += 1
        if tuple(o.head_sha256 for o in legacy.outputs) != tuple(o.head_sha256 for o in memory.outputs):
            raise AssertionError("No-update comparison must use identical head words")
    return {"paired_nodes": checked, "physical_and_actor_words_equal": True,
            "all_head_words_equal": True, "payloads_may_differ_by_memory_composition": True}


def run(args, engine, admission):
    started = time.perf_counter()
    store = Store(args.output)
    store.json("ADMISSION.json", admission)
    bank = Bank(args.bank_root)
    parameters = anchor(args.head8, args.head8_layout, engine)
    original = snapshot(*parameters)
    store.write("checkpoints/anchor.words", original[0])
    store.json("checkpoints/anchor.json", original[1])
    if original[1]["sha256"] != "adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe":
        raise ValueError("Full 22-block stateful anchor differs from retained original before model")
    observations = bank.observations("train")
    training = {}
    legacy, legacy_trees, targets = panel(store, "train/legacy_anchor", parameters, observations,
        lambda: bank.reward_targets("train"), "legacy")
    memory, memory_trees, _ = panel(store, "train/memory_anchor", parameters, observations, targets, "memory")
    training["legacy_anchor"], training["memory_anchor"] = legacy, memory
    store.json("train/ANCHOR_PAIR.json", check_anchor_pair(legacy_trees, memory_trees))
    del legacy_trees, memory_trees
    gradients, soft_anchor = fixed_gradients(parameters, observations, targets, store)
    candidates = {NAMES[0]: (parameters, "legacy"), NAMES[1]: (parameters, "memory")}
    soft_training = {"memory_anchor": soft_anchor}
    for label, start in (("pooled", 2), ("conditional", 5)):
        for offset, step in enumerate((1/8, 1/32, 1/128)):
            name = NAMES[start+offset]
            proposed, update = proposal(*parameters, gradients[label], step)
            blob, layout = snapshot(*proposed)
            store.write(f"checkpoints/{name}.words", blob)
            store.json(f"checkpoints/{name}.json", {**layout, "update": update})
            candidates[name] = (proposed, "memory")
            result, trees, _ = panel(store, "train/"+name, proposed, observations, targets, "memory")
            training[name] = result
            del trees
            _, soft_training[name] = soft_panel(proposed, observations, targets)
    selection = select(training)
    if snapshot(*parameters) != original:
        raise ValueError("A rejected or accepted proposal changed the original anchor")
    selection["anchor_all22_unchanged"] = True
    selection["anchor_sha256"] = original[1]["sha256"]
    # This immutable on-disk seal precedes every development-eval observation.
    selection_receipt = store.json("TRAIN_SELECTION.json", selection)
    copy_train = actual_panel([copy_only_score(o.memories, t) for o, t in zip(observations, targets)])
    store.json("train/input_copy_only/PANEL.json", copy_train)
    for o in observations:
        for m in o.memories:
            store.write(f"train/input_copy_only/context_{o.index:02d}/mode_{m.mode}.bin", m.raw)
    evaluation_observations = bank.observations("eval")
    evaluation, soft_evaluation = {}, {}
    evaluation_targets, evaluation_legacy_trees = None, None
    for name in NAMES:
        model_parameters, decoder = candidates[name]
        target_source = (lambda: bank.reward_targets("eval")) if evaluation_targets is None else evaluation_targets
        record, trees, evaluation_targets = panel(store, "eval/"+name, model_parameters,
            evaluation_observations, target_source, decoder)
        evaluation[name] = record
        if name == "legacy_anchor":
            evaluation_legacy_trees = trees
        elif name == "memory_anchor":
            store.json("eval/ANCHOR_PAIR.json", check_anchor_pair(evaluation_legacy_trees, trees))
            del evaluation_legacy_trees
        if decoder == "memory":
            _, soft_evaluation[name] = soft_panel(model_parameters, evaluation_observations, evaluation_targets)
    copy_eval = actual_panel([copy_only_score(o.memories, t)
                             for o, t in zip(evaluation_observations, evaluation_targets)])
    store.json("eval/input_copy_only/PANEL.json", copy_eval)
    for o in evaluation_observations:
        for m in o.memories:
            store.write(f"eval/input_copy_only/context_{o.index:02d}/mode_{m.mode}.bin", m.raw)
    if hashlib.sha256((store.root/"TRAIN_SELECTION.json").read_bytes()).hexdigest() != selection_receipt["sha256"]:
        raise ValueError("Selection changed after evaluation access")
    if snapshot(*parameters) != original:
        raise ValueError("Complete anchor changed after evaluation")
    bank.postcheck()
    if torch.cuda.is_initialized():
        raise ValueError("Unexpected CUDA initialization in the CPU study")
    store.json("INPUT_ACCESS.json", {"reads": bank.reads, "both_splits_are_development": True})
    summary = {"schema": "natural-memory-pooled-study-v1", "completed": True,
        "selection": selection, "selection_file": selection_receipt,
        "actual_train": training, "actual_eval_report_only": evaluation,
        "soft_train": soft_training, "soft_eval_report_only": soft_evaluation,
        "actual_minus_soft_pooled_ce": {
            "train": {name: training[name]["pooled_ce"]-r["pooled_ce"] for name, r in soft_training.items()},
            "eval_report_only": {name: evaluation[name]["pooled_ce"]-r["pooled_ce"] for name, r in soft_evaluation.items()}},
        "copy_only": {"train": copy_train, "eval": copy_eval},
        "wall_seconds": time.perf_counter()-started,
        "new_encoder_forwards": 0, "unseen_holdout_claimed": False,
        "torch_cuda_build": torch.version.cuda, "cuda_initialized_after": False,
        "cuda_availability_probed": False, "all_tensor_devices": "cpu",
        "actual_discrete_codec_gradient_claimed": False,
        "original_anchor_preserved": True, "protocol_retuned_after_results": False}
    # Full per-context metrics already live in separate panel files; this
    # top-level summary retains their numerical aggregate and file identities.
    for group in (summary["actual_train"], summary["actual_eval_report_only"]):
        for record in group.values():
            record.pop("contexts")
    for record in summary["copy_only"].values():
        record.pop("contexts")
    store.json("SUMMARY.json", summary)
    store.seal()
    return summary
