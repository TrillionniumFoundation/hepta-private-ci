"""Fixed common-objective MEM/GRU updates, without data generation or adoption.

Jacobi uses the old peer in both gradients. Gauss--Seidel uses the actual updated
MEM peer in the GRU gradient. Both train on the exact same released weighted rows.
"""

import hashlib
import json
from dataclasses import dataclass

import numpy as np
from learning_core import Ledger, digest_array, two_logit_loss_gradient
from penalty_model import PenalizedModel as Model
from penalty_model import squared_norm


@dataclass
class Pair:
    mem_weight: np.ndarray
    mem_bias: np.ndarray
    pred: Model


class CandidateFailure(RuntimeError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def initial_pair(seed, l2=0.0):
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("unsigned integer seed required")
    return Pair(np.zeros((11, 2)), np.zeros(2), Model("gru", 5, 1, 2, 6, seed, l2=l2))


def arrays(pair):
    result = {
        "mem_weight": np.array(pair.mem_weight, copy=True),
        "mem_bias": np.array(pair.mem_bias, copy=True),
        "pred_steps": np.array(pair.pred.steps, dtype=np.int64),
    }
    for group in ("params", "m", "v"):
        result.update(
            {
                "pred_" + group + "__" + key: value.copy()
                for key, value in getattr(pair.pred, group).items()
            }
        )
    return result


def restore(saved, configuration, l2=0.0):
    expected = {
        "kind": "gru",
        "input_dim": 5,
        "action_dim": 1,
        "output_dim": 2,
        "hidden_dim": 6,
        "seed": configuration.get("seed"),
    }
    if configuration != expected:
        raise ValueError("the declared small GRU configuration differs")
    result = initial_pair(expected["seed"], l2=l2)
    template = arrays(result)
    if set(saved) != set(template):
        raise ValueError("complete MEM, GRU, and Adam checkpoint required")
    for key, prototype in template.items():
        value = np.asarray(saved[key])
        if (
            value.dtype != prototype.dtype
            or value.shape != prototype.shape
            or not np.isfinite(value).all()
        ):
            raise ValueError("checkpoint array type, shape, or finite range differs")
    steps = int(saved["pred_steps"])
    if not 0 <= steps <= 2**31 - 1:
        raise ValueError("bounded nonnegative Adam step required")
    result.mem_weight = saved["mem_weight"].copy()
    result.mem_bias = saved["mem_bias"].copy()
    result.pred.steps = steps
    for group in ("params", "m", "v"):
        for key in getattr(result.pred, group):
            getattr(result.pred, group)[key] = saved[
                "pred_" + group + "__" + key
            ].copy()
    return result


def pair_identity(pair):
    return _digest(
        {
            "config": pair.pred.config,
            "arrays": {key: digest_array(value) for key, value in arrays(pair).items()},
        }
    )


def mem_identity(pair):
    return _digest([digest_array(pair.mem_weight), digest_array(pair.mem_bias)])


def pred_identity(pair):
    return _digest(
        {
            "config": pair.pred.config,
            "steps": pair.pred.steps,
            "arrays": {
                group + ":" + key: digest_array(value)
                for group in ("params", "m", "v")
                for key, value in getattr(pair.pred, group).items()
            },
        }
    )


def clone(pair):
    return restore(arrays(pair), dict(pair.pred.config), l2=pair.pred.l2)


def forward_cost(rows):
    # 6 frames, d=5, h=6, action=1, classes=2; all actually dense products.
    return {"mem": 22 * rows, "pred": 1242 * rows}


def neural_budget(rows, cycles, mode, l2=0.0):
    if mode not in ("parallel_joint", "coupled_joint"):
        raise ValueError("a declared joint-gradient update order is required")
    if any(type(v) is not int or v < 0 for v in (rows, cycles)):
        raise ValueError("nonnegative rows and cycles required")
    # Includes the GRU's weighted-loss dot and 278-value gradient norm.
    per_cycle = rows * (4496 if mode == "coupled_joint" else 4474) + 278
    return {
        "gradient_loss_rows": 2 * rows * cycles,
        "dense_mac": cycles * per_cycle
        + 1265 * rows
        + (302 * cycles if l2 else 0)
        + 302,
    }


def predict(pair, episodes, mem_features, ledger=None, scope="prediction"):
    n = len(episodes)
    m = np.asarray(mem_features) @ pair.mem_weight + pair.mem_bias
    if ledger is not None:
        ledger.record(scope + ":MEM", dense_mac=22 * n, mem_forward_rows=n)
    try:
        q = pair.pred.forward(episodes, np.zeros((n, 1)))
    except Exception:
        if ledger is not None:
            ledger.record(
                "incomplete_" + scope,
                incomplete_calls=1,
                incomplete_dense_mac_upper_bound=1242 * n,
            )
        raise
    if ledger is not None:
        ledger.record(scope + ":PRED", dense_mac=1242 * n, pred_forward_rows=n)
    if not np.isfinite(m).all() or not np.isfinite(q).all():
        raise FloatingPointError("composed prediction exceeds the finite range")
    return m + q


def fit_pair(
    parent, batch, cycles, mode, budget, *, mem_lr=0.1, pred_lr=0.01, clip=5.0
):
    if mode not in ("parallel_joint", "coupled_joint"):
        raise ValueError("a declared joint-gradient update order is required")
    if type(cycles) is not int or not 1 <= cycles <= 512:
        raise ValueError("bounded positive update cycles required")
    if (
        not np.isfinite([mem_lr, pred_lr, clip]).all()
        or min(mem_lr, pred_lr, clip) <= 0
    ):
        raise ValueError("finite positive optimizer constants required")
    source_id, ledger = pair_identity(parent), Ledger()
    candidate = clone(parent)
    if candidate.pred.parameter_count != 278:
        raise ValueError("pinned GRU parameter count differs from the cost contract")
    trace = []
    if not batch.rows:
        budget.require(0, 0)
        return candidate, {
            "status": "no_supervision",
            "source": source_id,
            "result": source_id,
            "iterations": [],
            "final": None,
            "costs": {},
            "events": [],
        }
    estimate = neural_budget(batch.rows, cycles, mode, parent.pred.l2)
    budget.require(estimate["gradient_loss_rows"], estimate["dense_mac"])
    x, y, features = batch.episodes, batch.labels, batch.mem_features
    n, q, actions = batch.rows, candidate.pred, np.zeros((batch.rows, 1))
    allowed = np.eye(2, dtype=bool)[y]
    try:
        for index in range(cycles):
            m_before, q_before = mem_identity(candidate), pred_identity(candidate)
            try:
                peer_q = q.forward(x, actions)
            except Exception:
                ledger.record(
                    "incomplete_MEM_peer_forward",
                    incomplete_calls=1,
                    incomplete_dense_mac_upper_bound=1242 * n,
                )
                raise
            ledger.record("MEM_peer_forward", dense_mac=1242 * n, pred_forward_rows=n)
            old_m = features @ candidate.mem_weight + candidate.mem_bias
            ledger.record("MEM_current_forward", dense_mac=22 * n, mem_forward_rows=n)
            mem_loss, derivative = two_logit_loss_gradient(
                old_m + peer_q, y, batch.weights
            )
            ledger.record("MEM_weighted_objective", dense_mac=n, gradient_loss_rows=n)
            grad_weight, grad_bias = features.T @ derivative, derivative.sum(axis=0)
            ledger.record("MEM_backward", dense_mac=22 * n)
            mem_penalty = 0.0
            if q.l2:
                mem_penalty = (
                    0.5
                    * q.l2
                    * squared_norm([candidate.mem_weight, candidate.mem_bias])
                )
                grad_weight = grad_weight + q.l2 * candidate.mem_weight
                grad_bias = grad_bias + q.l2 * candidate.mem_bias
                ledger.record(
                    "MEM_L2",
                    dense_mac=24,
                    penalty_gradient_multiplications=24,
                    penalty_gradient_additions=24,
                    penalty_scalar_multiplications=2,
                )
            candidate.mem_weight -= mem_lr * grad_weight
            candidate.mem_bias -= mem_lr * grad_bias
            ledger.record("MEM_SGD", mem_updates=1, mem_parameter_values_updated=24)
            if (
                not np.isfinite(candidate.mem_weight).all()
                or not np.isfinite(candidate.mem_bias).all()
            ):
                raise FloatingPointError("MEM candidate is nonfinite")
            m_after = mem_identity(candidate)
            if mode == "coupled_joint":
                offset = features @ candidate.mem_weight + candidate.mem_bias
                ledger.record(
                    "actual_updated_MEM_peer", dense_mac=22 * n, mem_forward_rows=n
                )
                peer_m = m_after
            else:
                offset, peer_m = old_m, m_before
            offset = np.array(offset, copy=True)
            offset.setflags(write=False)
            prior_steps = q.steps
            try:
                pred_loss = q.fit_step(
                    x,
                    actions,
                    allowed,
                    lr=pred_lr,
                    clip=clip,
                    sample_weights=batch.weights,
                    logit_offset=offset,
                )
            except Exception:
                # The existing operator has an internal finite check; do not turn
                # an unknown partial failure into a fictitious completed cost.
                ledger.record(
                    "incomplete_GRU_call",
                    incomplete_calls=1,
                    incomplete_dense_mac_upper_bound=3187 * n
                    + 278
                    + (278 if q.l2 else 0),
                )
                raise
            if q.l2:
                ledger.record(
                    "GRU_L2",
                    dense_mac=278,
                    penalty_gradient_multiplications=278,
                    penalty_gradient_additions=278,
                    penalty_scalar_multiplications=2,
                    penalty_loss_additions=1,
                )
            used_steps = q.steps - prior_steps
            if used_steps not in (0, 1):
                raise AssertionError("unexpected Adam clock movement")
            ledger.record(
                "GRU_weighted_gradient_and_Adam",
                dense_mac=3187 * n + 278,
                gradient_loss_rows=n,
                pred_gradient_calls=1,
                pred_forward_rows=n,
                pred_adam_updates=used_steps,
                pred_parameter_values_updated=278 * used_steps,
                gradient_norm_values=278,
            )
            if not all(
                np.isfinite(value).all()
                for group in (q.params, q.m, q.v)
                for value in group.values()
            ):
                raise FloatingPointError("GRU or Adam candidate is nonfinite")
            trace.append(
                {
                    "cycle": index,
                    "composed_loss_before": mem_loss,
                    "mem_block_penalty": mem_penalty,
                    "pred_block_penalty": q.last_penalty,
                    "pred_prediction_loss": q.last_prediction_loss,
                    "pred_objective_before_its_update": pred_loss,
                    "mem_before": m_before,
                    "mem_after": m_after,
                    "pred_before": q_before,
                    "pred_after": pred_identity(candidate),
                    "mem_peer_pred_identity": q_before,
                    "pred_peer_mem_identity": peer_m,
                    "pred_peer_logits_sha256": digest_array(offset),
                    "pred_adam_clock_before": prior_steps,
                    "pred_adam_clock_after": q.steps,
                    "resulting_pair": pair_identity(candidate),
                }
            )
        final_logits = predict(
            candidate, x, features, ledger, "terminal_composed_forward"
        )
        final_loss, _ = two_logit_loss_gradient(final_logits, y, batch.weights)
        ledger.record(
            "terminal_weighted_objective", dense_mac=n, diagnostic_loss_rows=n
        )
        parameter_norm2 = squared_norm(
            [candidate.mem_weight, candidate.mem_bias, *q.params.values()]
        )
        penalty = 0.5 * q.l2 * parameter_norm2
        final_objective = final_loss + penalty
        ledger.record(
            "terminal_parameter_norm",
            dense_mac=302,
            penalty_scalar_multiplications=2,
            penalty_loss_additions=1,
        )
        totals = ledger.totals()
        if (
            totals["dense_mac"] != estimate["dense_mac"]
            or totals["gradient_loss_rows"] != estimate["gradient_loss_rows"]
        ):
            raise AssertionError(
                "executed product or gradient-row counts differ from preflight"
            )
        if pair_identity(parent) != source_id:
            raise AssertionError("parent parameters or Adam state changed")
        return candidate, {
            "status": "completed",
            "source": source_id,
            "result": pair_identity(candidate),
            "data": batch.identity,
            "target_mass": batch.target_mass,
            "mode": mode,
            "mem_learning_rate": mem_lr,
            "pred_learning_rate": pred_lr,
            "gradient_clip": clip,
            "l2": q.l2,
            "iterations": trace,
            "final": {
                "prediction_loss": final_loss,
                "penalty": penalty,
                "objective": final_objective,
                "parameter_norm_squared": parameter_norm2,
            },
            "costs": totals,
            "events": ledger.events,
        }
    except Exception as error:
        raise CandidateFailure(
            str(error),
            {
                "status": "failed",
                "source": source_id,
                "parent_unchanged": pair_identity(parent) == source_id,
                "mode": mode,
                "l2": parent.pred.l2,
                "data": batch.identity,
                "completed_iterations": trace,
                "costs": ledger.totals(),
                "events": ledger.events,
            },
        ) from error
