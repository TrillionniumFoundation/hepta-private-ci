"""v2 full-physical-path hard-moment CE and its actor-only 72-word derivative.

Reuse the published actor and CE helpers, without C0 primal/handle reuse. This
does not compute recursive NDU or a decoder derivative and commits no update.
"""
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_objective_adaptive_actor_native as objective
from natural400_common import owned
from actor72_hard_cache import HardCache, bind_actor_owner, actor_values, ACTOR_SHAPES, PATHS, ACTIVE
from actor72_support import PROFILE, array, digest, same_words, Trace


def _raw_bar(soft, policy, beta):
    for name, value in (("soft", soft), ("policy", policy), ("beta", beta)):
        array(value, (2, 3), name)
    if np.any(policy <= 0):
        raise ValueError("Active floored policy must have positive support")
    ratio = beta / policy
    result = core.INTERIOR * soft * (ratio - (soft * ratio).sum(axis=1, keepdims=True))
    return owned(array(result, (2, 3), "finite raw-logit bar"))


def _merge_bars(cache_nodes, raw_bars):
    result = {name: np.zeros(shape, dtype="<f8") for name, shape in ACTOR_SHAPES.items()}
    per_node = {}
    for path in ACTIVE:
        r = raw_bars[path]
        f, u = cache_nodes[path]["actor_features"], cache_nodes[path]["mass"]
        value = {"actor_w": f.T @ r, "actor_b": r.sum(axis=0), "actor_mass": u.T @ r}
        per_node[path] = {k: owned(array(v, ACTOR_SHAPES[k], k)) for k, v in value.items()}
        for k in result:
            result[k] += value[k]
    return {"blocks": {k: owned(array(v, ACTOR_SHAPES[k], k)) for k, v in result.items()},
            "per_active_node": per_node}


def evaluate_actor72(cache, owner, *, retain):
    """Evaluate one admitted actor. All twenty nonactor blocks are checked.

    The returned gradient is the analytic real-arithmetic derivative of the
    stated fixed hard-moment routing expression at the returned F64 operands.
    It is not a bitwise derivative or a machine-outward proof. The external CE
    route deliberately calls no recursive driver, physical reverse or decoder.
    """
    if type(cache) is not HardCache:
        raise TypeError("Complete externally admitted hard cache")
    bind_actor_owner(cache, owner)
    words = cache.records
    trace = Trace(retain)
    actors, reach = {}, {(): np.zeros(2, dtype="<f8")}
    same_actor = owner.identity == words["source_owner_identity"]
    for path in PATHS:
        old = words["nodes"][path]
        if path in ACTIVE:
            result = trace.call("actor72_actor", core.actor, owner, old["boundary"], old["mass"],
                                words["encoded"], len(path), False)
            if type(result) is not tuple or len(result) != 5:
                raise ValueError("Published five-component actual actor return")
            f, logits, soft, policy, logs = result
            same_words(f, old["actor_features"], "Fixed source visible actor features")
            for name, a in (("logits", logits), ("soft", soft), ("policy", policy), ("logs", logs)):
                array(a, (2, 3), "new " + name)
                if same_actor:
                    same_words(a, old["saved_" + name], "Same-owner actor " + name)
            if np.any(policy < core.FLOOR) or np.any(policy > core.FLOOR + core.INTERIOR):
                raise ValueError("Original actor floor domain")
            actors[path] = {"features": f, "logits": logits, "soft": soft, "policy": policy, "logs": logs}
            for action in (1, 2):
                for sign in (-1, 1):
                    child = path + ((action, sign),)
                    reach[child] = owned(reach[path] + logs[:, action] + words["branch_logs"][path, action, sign])
        else:
            # Forced depth-two Emit: old forward did call actor there, but this
            # cached routing evaluation consumes no logit and owes zero bar.
            actors[path] = {"features": old["actor_features"], "logits": old["saved_logits"],
                            "soft": old["saved_soft"], "policy": old["saved_policy"], "logs": old["saved_logs"]}
            if (not np.array_equal(actors[path]["policy"], np.broadcast_to([1.0, 0.0, 0.0], (2, 3)))
                    or not np.array_equal(actors[path]["logs"][:, 0], np.zeros(2))):
                raise ValueError("Original forced terminal action")
        if same_actor:
            same_words(reach[path], old["saved_reach"], "Same-owner physical path reach")
    logs = owned(np.stack([reach[p] + actors[p]["logs"][:, 0] for p in PATHS], axis=1))
    moments = owned(np.stack([words["moments"][p] for p in PATHS], axis=1))
    log_m = trace.call("actor72_moment_log", np.log, moments)
    array(log_m, (2, 21), "all actual hard moments log")
    row_ce, path_tilt = trace.call("actor72_path_ce", objective._ce, logs, -log_m / 4.0)
    context_values = owned(row_ce - words["extra_fee"])
    root, context_tilt = trace.call("actor72_context_ce", objective._context, context_values)
    if type(root) is not float or not np.isfinite(root):
        raise FloatingPointError("Finite full physical hard CE root")
    array(context_tilt, (2,), "global context tilt")
    global_tilt = owned(context_tilt[:, None] * path_tilt)
    masses = trace.call("actor72_path_mass", np.exp, logs)
    array(masses, (2, 21), "actual full path masses")
    if not np.allclose(masses.sum(axis=1), 1.0, rtol=0.0, atol=3e-14):
        raise FloatingPointError("Same original path-mass numerical admission")
    if np.any(global_tilt <= 0) or not np.isfinite(global_tilt).all():
        raise FloatingPointError("All complete terminal credits must remain positive")
    beta, raw_bars = {}, {}
    index = {p: j for j, p in enumerate(PATHS)}
    for path in PATHS:
        if path not in ACTIVE:
            beta[path] = owned(np.zeros((2, 3), dtype="<f8"))
            raw_bars[path] = owned(np.zeros((2, 3), dtype="<f8"))
            continue
        action_mass = np.zeros((2, 3), dtype="<f8")
        action_mass[:, 0] = global_tilt[:, index[path]]
        for action in (1, 2):
            for sign in (-1, 1):
                prefix = path + ((action, sign),)
                columns = [j for j, p in enumerate(PATHS) if p[:len(prefix)] == prefix]
                action_mass[:, action] += global_tilt[:, columns].sum(axis=1)
        beta[path] = owned(-action_mass / 4.0)
        raw_bars[path] = trace.call("actor72_floor_pullback", _raw_bar,
                                   actors[path]["soft"], actors[path]["policy"], beta[path])
    merged = trace.call("actor72_merge_parameter_bars", _merge_bars, words["nodes"], raw_bars)
    result = {"schema": PROFILE + ":evaluation", "cache_identity": cache.identity,
        "source_owner_identity": words["source_owner_identity"], "actor_owner_identity": owner.identity,
        "actor_words": actor_values(owner), "same_as_producer_actor": same_actor,
        "external_ce": root, "physical_context_ce_before_extra": row_ce,
        "extra_root_fee": words["extra_fee"], "context_values": context_values,
        "context_posterior": context_tilt, "path_posterior": path_tilt,
        "global_physical_moment_posterior": global_tilt, "physical_path_mass": owned(masses),
        "physical_path_mass_residual": owned(masses.sum(axis=1) - 1.0),
        "path_log_mass": logs, "moment_matrix": moments, "moment_log": owned(log_m),
        "actors": actors, "log_reach": reach, "log_policy_bars": beta, "raw_logit_bars": raw_bars,
        "parameter_bars": merged["blocks"], "per_active_node_parameter_bars": merged["per_active_node"],
        "extra_fee_bars": owned(-global_tilt.sum(axis=1)), "trace_counts": trace.counts,
        "parameter_words": 72, "forced_rows_have_zero_bar": True,
        "new_actor_batch_calls": 5, "new_actor_example_calls": 10,
        "new_physical_encoder_C0_native_head_codec_target_calls": 0,
        "parameter_updates": 0, "new_model_VJP_or_FD": 0,
        "recursive_NDU_computed": False, "hard_codec_derivative_claimed": False,
        "actual_F64_outward_error_proved": False, "automatic_adoption": False}
    result["identity"] = digest(result)
    retain({"operation": "evaluate_actor72", "phase": "returned", "value": result})
    cache.validate(); bind_actor_owner(cache, owner)
    return result
