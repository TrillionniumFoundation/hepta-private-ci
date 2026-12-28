"""Actual b983 semantic/temporal candidates plus an equivalent flat control.

These helpers adapt the prior population_closure artifact conventions. Upstream
sources are imported unchanged; the shared numeric encoder is not an LLM.
"""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np

from hepta_cells.bundle import Bundle, REQUIRED, OPTIONAL, validate_local_update
from hepta_cells.semantic import (CallableFeatureBackend, LocalHead, LocalObjective,
                                 SemanticBinding, SemanticBudget, SemanticCell,
                                 SharedSemanticPool)
from hepta_cells.semantic_component import SemanticComponent, semantic_bundle
from hepta_cells.temporal import TemporalConfig, TemporalKernel
from hepta_cells.temporal_component import TemporalComponent
from hepta_pred1.models import Model, softmax
from task import SETTINGS, array_digest, digest, write_json


def semantic(head=None, bundle=None):
    binding = SemanticBinding(*(digest(["complementarity-numeric-v1", field])
                                for field in ("base", "model", "encoder",
                                              "tokenizer", "numeric_profile")))
    pool = SharedSemanticPool()
    pool.register_backend(CallableFeatureBackend(
        binding, 4, lambda rows: np.asarray(rows, dtype=np.float64), lambda: binding.base))
    cell = SemanticCell("mem", binding, head or LocalHead.initialize(4, 2),
                        LocalObjective("cross_entropy", 2, "initial-goal-sign"),
                        SemanticBudget(max_items=4096, max_train_steps=1024,
                                       max_total_items=1000000))
    return SemanticComponent(pool, cell, bundle or semantic_bundle(cell, "artifact:mem:parent"))


def temporal(seed):
    config = TemporalConfig(4, 1, 2, hidden_dim=SETTINGS["hidden_dim"], seed=seed)
    kernel = TemporalKernel("pred", config)
    fields = {name: digest(["complementarity-temporal-v1", name]) for name in REQUIRED}
    fields.update({name: None for name in OPTIONAL})
    fields.update(base=kernel.kernel_sha256, heads=kernel.heads_sha256,
                  composition=config.sha256)
    return TemporalComponent(kernel, Bundle("artifact:pred:parent", 1, fields), "train:0")


def fit_temporal(parent, data, profile, tag, action_blind=False):
    actions = np.zeros_like(data["action"]) if action_blind else data["action"]
    kernel, receipt = parent.kernel.train_candidate(
        data["history"], actions, np.eye(2, dtype=bool)[data["outcome"]],
        updates=SETTINGS["pred_updates"], lr=SETTINGS["pred_lr"],
        clip=SETTINGS["pred_clip"])
    components = {**parent.bundle.components, "base": kernel.kernel_sha256,
                  "heads": kernel.heads_sha256}
    bundle = parent.bundle.successor("artifact:pred:" + tag, components,
        receipt["data_sha256"], digest(["adam", SETTINGS, action_blind]), profile)
    validate_local_update("stateful_temporal", parent.bundle, bundle, "kernel_and_heads")
    return TemporalComponent(kernel, bundle, "train:0"), receipt


def train(data, seed, profile):
    started, cpu = time.perf_counter(), time.process_time()
    mem, pred = semantic(), temporal(seed)
    original = (mem.identity.digest, pred.identity.digest, pred.kernel.optimizer_sha256)
    candidate_mem, mem_record = mem.propose(list(data["cue"]), data["goal"],
        artifact_id="artifact:mem:candidate", evaluation_profile=profile,
        steps=SETTINGS["mem_steps"], learning_rate=SETTINGS["mem_lr"])
    candidate_pred, pred_record = fit_temporal(pred, data, profile, "candidate")
    prior_record = mem._pool.train_candidate(mem._invocation_cell(),
        list(np.zeros_like(data["cue"])), data["goal"],
        steps=SETTINGS["mem_steps"], learning_rate=SETTINGS["mem_lr"])
    prior = semantic(prior_record.head)
    blind, blind_record = fit_temporal(pred, data, profile, "action-blind", True)

    # Independently execute the SAME objective, initialization and update rule,
    # bypassing Cell wrappers. This is a refactoring control, not a new learner.
    flat_started, flat_cpu = time.perf_counter(), time.process_time()
    flat_head = LocalHead.initialize(4, 2)
    objective = mem._cell.objective
    for _ in range(SETTINGS["mem_steps"]):
        _, gradient = objective.loss_and_gradient(flat_head.predict(data["cue"]), data["goal"])
        flat_head = flat_head.gradient_step(data["cue"], gradient, SETTINGS["mem_lr"])
    flat_pred = Model(**asdict(pred.kernel.config))
    for _ in range(SETTINGS["pred_updates"]):
        flat_pred.fit_step(data["history"], data["action"],
            np.eye(2, dtype=bool)[data["outcome"]], lr=SETTINGS["pred_lr"],
            clip=SETTINGS["pred_clip"])
        del flat_pred._cache
    differences = [np.max(np.abs(flat_head.first - candidate_mem._cell.head.first)),
                   np.max(np.abs(flat_head.bias - candidate_mem._cell.head.bias))]
    differences += [np.max(np.abs(flat_pred.params[k] - v))
                    for k, v in candidate_pred.kernel._model.params.items()]
    assert not np.shares_memory(flat_head.first, candidate_mem._cell.head.first)
    assert all(not np.shares_memory(flat_pred.params[k], v)
               for k, v in candidate_pred.kernel._model.params.items())
    assert original == (mem.identity.digest, pred.identity.digest, pred.kernel.optimizer_sha256)
    return dict(mem_parent=mem, pred_parent=pred, mem_candidate=candidate_mem,
                pred_candidate=candidate_pred, mem_prior=prior, pred_blind=blind,
                flat_head=flat_head, flat_pred=flat_pred), dict(
        mem=mem_record.training_receipt, pred=pred_record,
        mem_prior=prior_record.training_receipt, pred_action_blind=blind_record,
        flat_max_parameter_difference=float(max(differences)),
        flat_training_wall_seconds=time.perf_counter() - flat_started,
        flat_training_cpu_seconds=time.process_time() - flat_cpu,
        shared_parameter_arrays=False, parent_unchanged=True,
        source_data_sha256=array_digest(data),
        wall_seconds=time.perf_counter() - started,
        cpu_seconds=time.process_time() - cpu)


def save_models(path, models):
    path = Path(path)
    records = {}
    for name, component in models.items():
        file = path / (name + ".npz")
        if name == "flat_head":
            with file.open("xb") as stream:
                np.savez_compressed(stream, weights=component.first, bias=component.bias)
            records[name] = {}
        elif name == "flat_pred":
            component.save(file)
            records[name] = {}
        elif name.startswith("mem_"):
            with file.open("xb") as stream:
                np.savez_compressed(stream, weights=component._cell.head.first,
                                    bias=component._cell.head.bias)
            records[name] = dict(bundle=component.bundle.record(), identity=component.identity.digest)
        else:
            component.kernel.checkpoint(file, component.kernel.initial_state("artifact:reset"))
            records[name] = dict(bundle=component.bundle.record(), identity=component.identity.digest,
                                 config=asdict(component.kernel.config))
        records[name]["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
    write_json(path / "MODELS.json", records)
    return records


def load_models(path, episode_id="serve:0"):
    path = Path(path)
    records = json.loads((path / "MODELS.json").read_text())
    result = {}
    for name, record in records.items():
        file = path / (name + ".npz")
        if hashlib.sha256(file.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("model checkpoint changed: " + name)
        if name in ("flat_head",) or name.startswith("mem_"):
            with np.load(file, allow_pickle=False) as arrays:
                head = LocalHead(arrays["weights"], arrays["bias"])
            result[name] = (head if name == "flat_head" else
                            semantic(head, Bundle(**record["bundle"])))
        elif name == "flat_pred":
            result[name] = Model.load(file)
        else:
            kernel, _ = TemporalKernel.restore_checkpoint(file,
                expected_sha256=record["sha256"], cell_id="pred",
                config=TemporalConfig(**record["config"]))
            result[name] = TemporalComponent(kernel, Bundle(**record["bundle"]), episode_id)
        if "identity" in record and result[name].identity.digest != record["identity"]:
            raise ValueError("restored component identity changed")
    return result


def choose(goal_probabilities, outcome_probabilities, actions=(-1, 1)):
    goal_margin = goal_probabilities[:, 1] - goal_probabilities[:, 0]
    outcome_margin = outcome_probabilities[:, :, 1] - outcome_probabilities[:, :, 0]
    scores = 0.5 + 0.5 * goal_margin[:, None] * outcome_margin
    # Physical action identity resolves ties; row position never does.
    order = np.argsort(actions)
    return np.asarray(actions, dtype=np.int64)[order[np.argmax(scores[:, order], axis=1)]]


def structured_outcomes(history, actions=(-1, 1)):
    """Given-physics Bayesian comparator, not a learned or same-hypothesis model.

    Known sensor y=d*a+N(0,.03^2), fair initial d and deterministic visible flips.
    Only actual past observations enter this filter; no latent/future labels do.
    """
    values = np.asarray(history, dtype=np.float64)
    if (values.ndim != 3 or values.shape[2] != 4 or not np.isfinite(values).all()
        or not np.isin(values[:, :, 2:], [0.0, 1.0]).all()
        or tuple(sorted(actions)) != (-1, 1)):
        raise ValueError("invalid visible filter observations or physical actions")
    log_odds = np.zeros(len(values))
    for event in values.transpose(1, 0, 2):
        log_odds = ((1 - 2 * event[:, 3]) * log_odds
                    + event[:, 2] * 2 * event[:, 0] * event[:, 1] / 0.03**2)
    mean = np.tanh(log_odds / 2)
    positive = (1 + mean[:, None] * np.asarray(actions)[None]) / 2
    return np.stack([1-positive, positive], axis=2)


def evaluate(models, data):
    n = len(data["cue"])
    actions = np.broadcast_to(np.array([-1.0, 1.0])[None, :, None], (n, 2, 1))
    goal = softmax(models["mem_candidate"]._cell.head.predict(data["cue"]))
    goal_parent = softmax(models["mem_parent"]._cell.head.predict(data["cue"]))
    goal_prior = softmax(models["mem_prior"]._cell.head.predict(np.zeros_like(data["cue"])))
    unrelated_goal = softmax(models["mem_candidate"]._cell.head.predict(data["unrelated_cue"]))

    def outcomes(model, *, blind=False, reset=False):
        if reset:
            state = model.initial_state(n)
            return np.stack([softmax(model.predict_from_state(state, actions[:, j]))
                             for j in range(2)], axis=1)
        return np.stack([softmax(model.forward(data["history"],
            np.zeros_like(actions[:, j]) if blind else actions[:, j])) for j in range(2)], axis=1)

    pred = outcomes(models["pred_candidate"].kernel._model)
    parent = outcomes(models["pred_parent"].kernel._model)
    reset = outcomes(models["pred_candidate"].kernel._model, reset=True)
    blind = outcomes(models["pred_blind"].kernel._model, blind=True)
    flat_goal = softmax(models["flat_head"].predict(data["cue"]))
    flat_pred = outcomes(models["flat_pred"])
    filter_pred = structured_outcomes(data["history"])
    arms = {"joint": choose(goal, pred), "parent": choose(goal_parent, parent),
            "mem_only": choose(goal, parent), "pred_only": choose(goal_parent, pred),
            "mem_erased": choose(np.full_like(goal, 0.5), pred),
            "mem_unrelated": choose(unrelated_goal, pred),
            "mem_prior_refit": choose(goal_prior, pred),
            "pred_reset": choose(goal, reset), "pred_action_blind_refit": choose(goal, blind),
            "wrong_action_binding": choose(goal, pred[:, ::-1]),
            "flat_same_kernel": choose(flat_goal, flat_pred),
            "given_physics_filter": choose(goal, filter_pred)}
    results = {name: dict(correct=int(np.sum(action == data["optimal_action"])),
                         rows=n, accuracy=float(np.mean(action == data["optimal_action"])))
               for name, action in arms.items()}
    factual_indices = ((data["action"][:, 0] + 1) / 2).astype(int)
    observed_probability = pred[np.arange(n), factual_indices, data["outcome"]]
    results["diagnostics"] = dict(
        mem_nll=float(-np.mean(np.log(np.maximum(goal[np.arange(n), data["goal"]], 1e-300)))),
        pred_factual_nll=float(-np.mean(np.log(np.maximum(observed_probability, 1e-300)))),
        filter_factual_nll=float(-np.mean(np.log(np.maximum(
            filter_pred[np.arange(n), factual_indices, data["outcome"]], 1e-300)))),
        action_response=float(np.mean(np.abs(pred[:, 0, 1] - pred[:, 1, 1]))),
        flat_prediction_max_difference=float(max(np.max(np.abs(goal-flat_goal)),
                                                  np.max(np.abs(pred-flat_pred)))),
        flat_action_mismatches=int(np.sum(arms["joint"] != arms["flat_same_kernel"])),
        candidate_order_mismatches=int(np.sum(arms["joint"] != choose(goal, pred[:, ::-1], (1, -1)))))
    raw = {**{"action_" + key: value for key, value in arms.items()},
           "mem_probabilities": goal, "pred_probabilities": pred,
           "filter_probabilities": filter_pred}
    return results, raw


def stateful_readback(models, data, rows=8):
    """Check real bound-state APIs against batched kernels on a fixed prefix."""
    checks = []
    mem, pred = models["mem_candidate"], models["pred_candidate"].kernel
    for i in range(min(rows, len(data["cue"]))):
        episode = "stateful:" + str(i)
        outputs, _ = mem._pool.predict_batch([(mem._cell, [data["cue"][i]])])
        retained = dict(goal_logits=outputs[0][0].tolist(), episode=episode, cursor=0)
        state = pred.initial_state(episode)
        for cursor, observation in enumerate(data["history"][i]):
            state = pred.observe(state, observation, episode_id=episode, cursor=cursor)
            retained = {**retained, "cursor": cursor + 1}
            # JSON round-trip models typed payloads, not durable owner I/O.
            state, retained = json.loads(json.dumps(state)), json.loads(json.dumps(retained))
        before = json.dumps(state, sort_keys=True)
        predicted = np.stack([pred.predict(state, [a], episode_id=episode) for a in (-1, 1)])
        batch = np.stack([pred._model.forward(data["history"][i:i+1], np.array([[a]]))[0]
                          for a in (-1, 1)])
        checks.append(dict(episode=episode, cursor=state["cursor"],
            max_logit_difference=float(np.max(np.abs(predicted-batch))),
            prediction_preserved_state=(before == json.dumps(state, sort_keys=True)),
            retained_goal_equal=np.array_equal(retained["goal_logits"], outputs[0][0])))
    return checks
