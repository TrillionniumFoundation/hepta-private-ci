"""A bounded MEM -> PRED proposal optimizing composed rather than separate CE."""

import copy
import time

import numpy as np

from .bundle import validate_local_update
from .component_types import digest
from .joint_continual_support import costs
from .semantic import SemanticCell
from .semantic_component import SemanticComponent, semantic_components
from .temporal import TemporalKernel, TrainingAttemptError, _digest_arrays
from .temporal_component import TemporalComponent


def update_rules(p):
    return {
        name: digest(
            [
                "hepta.coupled-logit-ce.v1",
                "mem_then_pred",
                name,
                p[name + "_steps"],
                p[name + "_learning_rate"],
                None if name == "mem" else p["gradient_clip"],
            ]
        )
        for name in ("mem", "pred")
    }


def propose_coupled(pair, data, p, tag, meter):
    """Copy parents, bind the actual updated peer, and retain failed work costs.

    This research route uses the frozen feature provider and real GRU BPTT.
    It is neither native HIA training nor a guarantee of descent/generalization.
    """
    wall, cpu = time.perf_counter(), time.process_time()
    mem, pred = pair
    parent = [mem.identity.digest, pred.identity.digest, pred.kernel.optimizer_sha256]
    receipt = {
        "schema": "hepta.coupled-logit-proposal.v1",
        "status": "started",
        "order": "mem_then_pred",
        "parent": parent,
        "completed_mem_steps": 0,
        "requested_pred_steps": p["pred_steps"],
        "completed_pred_steps": 0,
        "reserved_dense_mac": 0,
        "completed_dense_mac": None,
        "failed_cost_scope": "reserved upper bound; partially executed work is unknown",
        "loss_scope": "training composed CE; no descent guarantee",
    }
    try:
        if (
            type(mem) is not SemanticComponent
            or type(pred) is not TemporalComponent
            or pred.kernel.config.kind != "gru"
            or mem._cell.head.second is not None
            or mem._cell.objective.kind != "cross_entropy"
            or mem._cell.head.first.shape != (11, 2)
            or mem._cell.objective.output_dim != 2
            or (
                pred.kernel.config.input_dim,
                pred.kernel.config.action_dim,
                pred.kernel.config.output_dim,
                pred.kernel.config.hidden_dim,
            )
            != (5, 1, 2, p["hidden_dim"])
            or type(p["episode_length"]) is not int
            or not 2 <= p["episode_length"] <= 128
            or data["role"] != "train"
            or data["labels"] is None
            or data["clock"] < data["batch"] + p["feedback_delay_batches"]
            or any(
                type(p[n + "_steps"]) is not int or not 1 <= p[n + "_steps"] <= 128
                for n in ("mem", "pred")
            )
            or not all(
                np.isfinite(p[k]) and p[k] > 0
                for k in ("mem_learning_rate", "pred_learning_rate", "gradient_clip")
            )
        ):
            raise ValueError("released, bounded affine-MEM/GRU training is required")
        local = mem._invocation_cell()
        backend, domain, inputs, _, _ = mem._pool._prepare(
            local, list(data["features"]), p["mem_steps"]
        )
        features = backend.encode(inputs)
        if domain is not None:
            raise ValueError("this study fixes the identity feature projection")
        target = local.objective.targets(data["labels"], len(features))
        episodes = np.asarray(data["episodes"], dtype=np.float64)
        if (
            episodes.shape != (len(features), p["episode_length"], 5)
            or len(features) * p["episode_length"] > 8192
        ):
            raise ValueError("unexpected complete-episode shape")
        actions = np.zeros((len(features), 1))
        allowed = np.eye(2, dtype=bool)[target]
        c, rules = costs(p, len(features)), update_rules(p)

        def charge(amount):
            meter["training_reserved_dense_mac"] += amount
            receipt["reserved_dense_mac"] += amount

        charge(c["pred_forward"])
        peer0 = pred.kernel._model.forward(episodes, actions)
        peer0.setflags(write=False)
        head = local.head
        charge(c["mem_forward"])
        receipt["loss_before"] = local.objective.loss_and_gradient(
            head.predict(features) + peer0, target
        )[0]
        for _ in range(p["mem_steps"]):
            charge(2 * c["mem_forward"])
            _, gradient = local.objective.loss_and_gradient(
                head.predict(features) + peer0, target
            )
            head = head.gradient_step(features, gradient, p["mem_learning_rate"])
            receipt["completed_mem_steps"] += 1
        charge(c["mem_forward"])
        peer1 = head.predict(features)
        peer1.setflags(write=False)
        receipt["loss_after_mem"] = local.objective.loss_and_gradient(
            peer1 + peer0, target
        )[0]
        receipt["mem_peer"] = {
            "identity": pred.identity.digest,
            "logits_sha256": _digest_arrays({"offset": peer0}),
        }
        trained = SemanticCell(
            local.cell_id, local.binding, head, local.objective, local.budget
        )
        train_digest = _digest_arrays(
            {"features": features, "episodes": episodes, "labels": target}
        )
        mb = mem.bundle.successor(
            tag + ":mem",
            semantic_components(trained),
            digest([train_digest, receipt["mem_peer"]]),
            rules["mem"],
            digest(p),
        )
        validate_local_update("shared_semantic", mem.bundle, mb)
        m1 = SemanticComponent(mem._pool, trained, mb)
        receipt["pred_peer"] = {
            "identity": m1.identity.digest,
            "logits_sha256": _digest_arrays({"offset": peer1}),
            "cache_origin": "the charged final MEM forward, before any PRED update",
        }
        kernel = TemporalKernel(pred.kernel.cell_id, pred.kernel.config)
        for group in ("params", "m", "v"):
            setattr(
                kernel._model, group, copy.deepcopy(getattr(pred.kernel._model, group))
            )
        kernel._model.steps = pred.kernel._model.steps
        receipt["pred_losses"] = []
        for _ in range(p["pred_steps"]):
            charge(c["pred_step"])
            value = kernel._model.fit_step(
                episodes,
                actions,
                allowed,
                lr=p["pred_learning_rate"],
                clip=p["gradient_clip"],
                logit_offset=peer1,
            )
            del kernel._model._cache
            if not all(
                np.isfinite(v).all()
                for group in ("params", "m", "v")
                for v in getattr(kernel._model, group).values()
            ):
                raise FloatingPointError("nonfinite candidate optimizer or parameters")
            receipt["pred_losses"].append(value)
            receipt["completed_pred_steps"] = (
                kernel._model.steps - pred.kernel._model.steps
            )
        fields = dict(
            pred.bundle.components, base=kernel.kernel_sha256, heads=kernel.heads_sha256
        )
        pb = pred.bundle.successor(
            tag + ":pred",
            fields,
            digest([train_digest, receipt["pred_peer"]]),
            rules["pred"],
            digest(p),
        )
        validate_local_update("stateful_temporal", pred.bundle, pb, "kernel_and_heads")
        q1 = TemporalComponent(kernel, pb, pred.episode_id)
        receipt.update(
            status="completed_candidate_only",
            training_data=train_digest,
            candidate=[m1.identity.digest, q1.identity.digest],
            candidate_optimizer=kernel.optimizer_sha256,
            completed_dense_mac=receipt["reserved_dense_mac"],
        )
        meter["training_dense_mac"] += receipt["completed_dense_mac"]
        meter["training_examples_per_cell"] += len(features)
        meter["mem_steps"] += receipt["completed_mem_steps"]
        meter["pred_steps"] += receipt["completed_pred_steps"]
        if parent != [
            mem.identity.digest,
            pred.identity.digest,
            pred.kernel.optimizer_sha256,
        ]:
            raise RuntimeError("a proposal changed its parent")
        return (m1, q1), receipt
    except Exception as error:
        receipt.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise TrainingAttemptError(str(error), receipt) from error
    finally:
        receipt.update(
            wall_seconds=time.perf_counter() - wall,
            cpu_seconds=time.process_time() - cpu,
        )
