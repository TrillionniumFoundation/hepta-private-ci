"""Research copy: explicit native-regression C0, original defaults preserved.

Original source is retained separately, never overwritten by this module.
Only the declared continuous leaf fixture is enabled. New initial/readout qualification fees are
explicit root inputs; no hard-quality or calibrated-tariff claim is made.

C0 fees and action/context CE follow the frozen weighted_objective contract.
No head/codec/physical operator is rerun here; the pinned C0 adapter is supplied.
"""
from dataclasses import dataclass, fields
from fractions import Fraction
import math
import sys
from hashlib import sha256
from pathlib import Path
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_terminal as terminal
from natural400_common import checked, owned, seal

ETA = 4.0
EMIT_UNITS, REFINE_UNITS = 9, 18
NAMES = ("boundary", "active", "age", "escape")
ACTUAL, PROPOSAL = "actual_hard", "proposal_only_smoothed_leaf_inputs"
FIXTURE = "qualification_only_independent_leaf_inputs"

ADAPTER_SHA256 = "c6d7769ad498bf93a2496cc4969e39bb9127c8235acea6cb76a060f412afc98d"


def _admit_adapter(adapter, *, allow_native=False):
    if type(allow_native) is not bool:
        raise TypeError("Explicit native-profile flag")
    if allow_native:
        from native_weighted_adapter import admit
        return admit(adapter, core.q)
    cls = type(adapter)
    module = sys.modules.get(cls.__module__)
    if module is None or cls is not getattr(module, "HcsnWeightedAdapter", None):
        raise TypeError("Exact original HcsnWeightedAdapter class required")
    source = getattr(module, "__file__", None)
    if not source:
        raise ValueError("Explicit original adapter source file required")
    path = Path(source)
    if path.stat().st_size != 6659 or sha256(path.read_bytes()).hexdigest() != ADAPTER_SHA256:
        raise ValueError("Frozen C0 adapter source differs")
    module._module(adapter.q, module.QVI_SHA256)
    module._module(adapter.driver, module.DRIVER_SHA256)
    if adapter.q is not core.q:
        raise ValueError("Exact core QVI module required")


def _retainer(retain_c0):
    if not callable(retain_c0):
        raise TypeError("Explicit request/return retention callback required")
    return retain_c0


def _paths(tree):
    return tuple(sorted(tree.nodes, key=lambda path: (len(path), path)))


def _binding(tree):
    return {"core_tree_identity": tree.identity,
            "owner_identity": tree.owner.identity, "input_identity": tree.input_tape.identity,
            "nodes": tuple((path, tree.nodes[path].identity) for path in _paths(tree))}


def _ce(log_mass, values):
    """Finite supported entries only: forced Emit never divides by zero."""
    if (log_mass.shape != values.shape or log_mass.ndim != 2
            or np.isnan(log_mass).any() or np.isposinf(log_mass).any()
            or not np.isfinite(values).all()):
        raise ValueError("Finite values and valid supported log masses")
    if not np.isfinite(log_mass).any(axis=1).all():
        raise ValueError("At least one supported action/context")
    terms = log_mass - ETA * values
    maximum = terms.max(axis=1, keepdims=True)
    shifted = np.exp(terms - maximum)
    denominator = shifted.sum(axis=1, keepdims=True)
    posterior = shifted / denominator
    value = -(maximum[:, 0] + np.log(denominator[:, 0])) / ETA
    if not np.isfinite(value).all() or not np.isfinite(posterior).all():
        raise FloatingPointError("Unrepresentable CE")
    if np.any(np.isfinite(log_mass) & (posterior <= 0)):
        raise FloatingPointError("Positive CE support underflowed")
    return owned(value), owned(posterior)


def _context(values):
    n = len(values)
    root, posterior = _ce(np.full((1, n), -np.log(n), dtype="<f8"), values[None, :])
    return float(root[0]), owned(posterior[0])


def _same_state_rows(left, right):
    n = left.arrays()[0].shape[0]
    same = np.ones(n, dtype=bool)
    for a, b in zip(left.arrays(), right.arrays()):
        same &= np.all(a.view(np.uint64).reshape(n, -1) ==
                       b.view(np.uint64).reshape(n, -1), axis=1)
    return same


def _step_record(step):
    return {"full_state_words": step.full_state_words, "features": step.features,
            "current_fees": step.current_fees, "values": step.values,
            "profile": step.profile, "layout": step.layout,
            "scalar_steps": tuple({f.name: getattr(s, f.name) for f in fields(s)}
                                  for s in step.steps)}


@dataclass(frozen=True)
class Objective:
    tree: object
    adapter: object
    scope: str
    binding: dict
    paths: tuple
    gross: dict
    moments: dict
    values: dict
    action_values: dict
    action_posteriors: dict
    implicit_steps: dict
    row_fixed_fees: np.ndarray
    context_values: np.ndarray
    context_posterior: np.ndarray
    external_path_posterior: np.ndarray
    physical_path_mass: np.ndarray
    recursive_ndu: float
    external_ce: float
    proposal_bars: dict
    metrics: dict
    identity: str = ""


def _identity(obj):
    arrays = [("row_fixed_fees", obj.row_fixed_fees),
              ("context_values", obj.context_values),
              ("context_posterior", obj.context_posterior),
              ("external_path_posterior", obj.external_path_posterior),
              ("physical_path_mass", obj.physical_path_mass),
              ("roots", np.array([obj.recursive_ndu, obj.external_ce], dtype="<f8"))]
    for label in ("gross", "moments", "values", "action_values", "action_posteriors"):
        arrays.extend((label + repr(path), getattr(obj, label)[path]) for path in obj.paths)
    for path in obj.paths:
        if obj.scope == PROPOSAL:
            for key in ("quality", "moment"):
                arrays.extend((key + repr(path) + str(m), a)
                              for m, a in enumerate(obj.proposal_bars[path][key]))
    scalar = tuple((key, _step_record(step)) for key, step in obj.implicit_steps.items())
    pair_ids = tuple((path, obj.proposal_bars[path]["pair_identities"]) for path in obj.paths
                     if obj.scope == PROPOSAL)
    metadata = (obj.binding, scalar, obj.metrics, pair_ids)
    return seal("natural400.objective.v1:" + obj.scope + repr(metadata), arrays)


def _admit_objective(tree, obj):
    if type(obj) is not Objective or obj.tree is not tree:
        raise ValueError("Objective must belong to this exact tree")
    tree.validate()
    _admit_adapter(obj.adapter, allow_native=obj.metrics.get("native_regression_profile", False))
    if obj.binding != _binding(tree) or obj.identity != _identity(obj):
        raise ValueError("Objective or its generating tree changed")
    return obj


def _evaluate(tree, adapter, gross, moments, scope, proposal_bars, *, retain_c0, native_profile=False):
    _retainer(retain_c0)
    tree.validate()
    if scope != FIXTURE or native_profile is not True:
        raise ValueError("Only declared continuous leaf qualification with native C0")
    _admit_adapter(adapter, allow_native=native_profile)
    if (core.CAP, core.INIT_UNITS, core.EMIT_UNITS, core.REFINE_UNITS, core.ETA) != (52, 7, 9, 18, 4.0):
        raise ValueError("Exact natural400 cap52 fee/time profile required")
    if core.PRICE != float(terminal.UNIT_PRICE) or adapter.q is not core.q:
        raise ValueError("Price or original QVI module identity differs")
    paths, n = _paths(tree), len(tree.packets)
    if set(gross) != set(paths) or set(moments) != set(paths):
        raise ValueError("Complete terminal scalar maps")
    for path in paths:
        checked(gross[path], (n,), "gross leaf inputs")
        checked(moments[path], (n,), "external conditional moments")
        if np.any(gross[path] < 0) or np.any(gross[path] > 1) or np.any(moments[path] <= 0):
            raise ValueError("Gross in [0,1] and positive moments")
    gross = {path: owned(gross[path]) for path in paths}
    moments = {path: owned(moments[path]) for path in paths}
    base_units = 6 if tree.static else 7
    mode = "static" if tree.static else "dynamic"
    root_fees = tuple(terminal.fees(packet, mode=mode) for packet in tree.packets)
    row_fixed = owned(np.array([float(base_units * terminal.UNIT_PRICE
                                      + item["setup_fee"] + item["copy_fee"])
                                for item in root_fees], dtype="<f8"))
    row_fixed=owned(row_fixed+tree.qualification_initial_fee)
    for path in paths:
        if core.reference_path_units(len(path), tree.static) != base_units + EMIT_UNITS + REFINE_UNITS * len(path):
            raise ValueError("Path fee decomposition differs")
    bounds = adapter.driver.ContinuationBox(-.35, 1.0)
    values, actions, posterior, steps = {}, {}, {}, {}
    collisions = 0
    for path in reversed(paths):
        node = tree.nodes[path]
        action_values = np.zeros((n, 3), dtype="<f8")
        action_values[:, 0] = gross[path] - EMIT_UNITS * core.PRICE
        if not tree.static and len(path) < 2:
            for action in (1, 2):
                minus, plus = path + ((action, -1),), path + ((action, 1),)
                children = np.stack((values[minus], values[plus]), axis=1)
                same = _same_state_rows(tree.nodes[minus].state, tree.nodes[plus].state)
                if np.any(same & (children[:, 0] != children[:, 1])):
                    raise ValueError("Identical public state has two continuation values")
                retain_c0({"operation": "c0_forward", "phase": "request",
                    "path": path, "action": action, "tree_identity": tree.identity,
                    "node_identity": node.identity, "children": owned(children),
                    "probability_plus": node.signals[action].probability_plus,
                    "bounds": (-.35, 1.0),
                    "current_fees": (REFINE_UNITS * core.PRICE,) * n})
                extra = {}
                if native_profile:
                    from native_c0_client import fword
                    extra["conditioning"] = {
                        "tree_identity": tree.identity, "owner_identity": tree.owner.identity,
                        "input_identity": tree.input_tape.identity, "node_identity": node.identity,
                        "kernel_source_id": tree.kernel.source_id, "path": path, "action": action,
                        "probability_words": tuple(fword(float(p)) for p in
                                                   node.signals[action].probability_plus)}
                step = adapter.forward(node.state, children.tolist(),
                    node.signals[action].probability_plus.tolist(), bounds=bounds,
                    current_fees=[REFINE_UNITS * core.PRICE] * n, **extra)
                retain_c0({"operation": "c0_forward", "phase": "returned",
                           "path": path, "action": action, "returned": _step_record(step)})
                steps[path, action] = step
                action_values[:, action] = step.values
                collisions += int(same.sum())
        value, tilted = _ce(node.log_policy, action_values)
        values[path], actions[path], posterior[path] = value, owned(action_values), tilted
    context_values = owned(values[()] - row_fixed)
    root, context_posterior = _context(context_values)
    log_mass = np.stack([tree.nodes[path].log_reach + tree.nodes[path].log_policy[:, 0]
                         for path in paths], axis=1)
    moment_matrix = np.stack([moments[path] for path in paths], axis=1)
    physical_context, physical_tilt = _ce(log_mass, -np.log(moment_matrix) / ETA)
    physical_context=owned(physical_context-tree.qualification_initial_fee)
    physical_root, physical_context_tilt = _context(physical_context)
    global_tilt = owned(physical_context_tilt[:, None] * physical_tilt)
    physical_mass = owned(np.exp(log_mass))
    scalar_steps = tuple(s for step in steps.values() for s in step.steps)
    units = np.array([core.reference_path_units(len(path), tree.static) for path in paths], dtype="<f8")
    metrics = {"scope": scope, "objective_sign": "utility_ascent",
               "root_recursive_ndu": root, "root_external_ce": physical_root,
               "context_count": n, "nodes_per_context": len(paths),
               "additional_exp_terms_from_retained_actual_scores":
                   n * len(paths) if scope == ACTUAL else 0,
               "proposal_antithetic_pairs": (sum(len(ids) for path in paths
                   for ids in proposal_bars[path]["pair_identities"]) if scope == PROPOSAL else 0),
               "c0_forward_batch_calls": len(steps), "c0_scalar_forward_calls": len(scalar_steps),
               "maximum_implicit_residual": max((abs(s.residual) for s in scalar_steps), default=0.0),
               "minimum_monotonicity_margin": min((s.monotonicity_margin for s in scalar_steps), default=None),
               "identical_sibling_rows": collisions,
               "mean_abstract_path_units": float(np.mean(physical_mass @ units)),
               "maximum_path_units": int(units.max()),
               "physical_probability_mass_f64": physical_mass.sum(axis=1).tolist(),
               "base_init_units": base_units, "emit_units": EMIT_UNITS,
               "refine_units": REFINE_UNITS,
               "c0_current_fee_f64_hex": (REFINE_UNITS * core.PRICE).hex(),
               "emit_fee_f64_hex": (EMIT_UNITS * core.PRICE).hex(),
               "row_fixed_fee_scope": "base_init_setup_copy_plus_declared_extra_initial_once_at_root",
               "qualification_initial_fee": tuple(map(float,tree.qualification_initial_fee)),
               "new_initial_hardware_cost_calibrated":False,
               "physical_reach_is_not_ndu_credit": True,
               "hard_codec_derivative_claimed": False,
               "outward_ieee_bound_claimed": False,
               "core_ledger_snapshot_not_complete_codec_or_optimization_work": dict(tree.ledger)}
    if native_profile:
        metrics.update(native_regression_profile=True,
            numeric_profile="hepta.hcsn.native-weighted-regression-c0.research.v1",
            native_binding=dict(adapter.native_binding),
            native_reference_duration_micros=1000000,
            native_clock_is_physical_QVI_or_wall=False,
            native_raw_law_f64_equals_original_closed_step_claimed=False,
            native_external_ce_gradient_supported=False,
            monotonicity_margin_scope="original real normalized two-atom box; not IEEE certificate")
    obj = Objective(tree, adapter, scope, _binding(tree), paths, gross, moments, values,
                    actions, posterior, steps, row_fixed, context_values, context_posterior,
                    global_tilt, physical_mass, root, physical_root, proposal_bars, metrics)
    object.__setattr__(obj, "identity", _identity(obj))
    return obj


def evaluate_independent_inputs(tree, gross, external_moments, adapter, *, retain_c0, native_profile=False):
    """Qualification-only continuous inputs, never a hard-media result.

    This permits FD of C0/actor/kernel/state with leaf G and net M held fixed.
    It performs no head/codec call and carries no Gaussian head cotangent.
    """
    return _evaluate(tree, adapter, gross, external_moments, FIXTURE, {}, retain_c0=retain_c0,
                     native_profile=native_profile)


def evaluate_actual(*args,**kwargs):
    raise ValueError("No hard-quality or deployment-cost certification in this profile")

def evaluate_proposal(*args,**kwargs):
    raise ValueError("No Gaussian or hardcodec-gradient profile here")


def _actor_bar(node, log_probability_bar, forced):
    if forced:
        return np.zeros_like(node.policy)
    if np.any(node.policy <= 0):
        raise ValueError("Positive floored policy required")
    quotient = log_probability_bar / node.policy
    centered = quotient - np.sum(node.soft_policy * quotient, axis=1, keepdims=True)
    return core.INTERIOR * node.soft_policy * centered


def cotangents(tree, obj, *, which, retain_c0):
    """Ascent bars for 'recursive_ndu' or 'external_ce', bound to the exact tree.

    Actual objects expose formal scalar/payoff sensitivities but materialize
    ZERO head bars. Only declared proposal objects use Gaussian head bars.
    """
    _retainer(retain_c0)
    _admit_objective(tree, obj)
    if which not in ("recursive_ndu", "external_ce"):
        raise ValueError("Explicit fixed objective")
    if obj.metrics.get("native_regression_profile", False) and which != "recursive_ndu":
        raise ValueError("Native research entry is recursive_ndu only; original CE branch unchanged")
    n, paths = len(tree.packets), obj.paths
    quality = {path: np.zeros(n, dtype="<f8") for path in paths}
    moment = {path: np.zeros(n, dtype="<f8") for path in paths}
    actor = {path: np.zeros((n, 3), dtype="<f8") for path in paths}
    signal = {path: ({} if tree.static or len(path) == 2 else
                     {a: np.zeros(n, dtype="<f8") for a in (1, 2)}) for path in paths}
    state = {path: {name: np.zeros_like(a) for name, a in zip(NAMES, tree.nodes[path].state.arrays())}
             for path in paths}
    emit_fee = {path: np.zeros(n, dtype="<f8") for path in paths}
    continue_fee = {path: {a: np.zeros(n, dtype="<f8") for a in signal[path]} for path in paths}
    reverse_records = {}
    if which == "recursive_ndu":
        credit = {path: np.zeros(n, dtype="<f8") for path in paths}
        credit[()] = obj.context_posterior.copy()
        root_fee = -obj.context_posterior
        for path in paths:
            node = tree.nodes[path]
            forced = tree.static or len(path) == 2
            action_credit = credit[path][:, None] * obj.action_posteriors[path]
            quality[path] = action_credit[:, 0].copy()
            emit_fee[path] = -quality[path]
            actor[path] = _actor_bar(node, -action_credit / ETA, forced)
            for action in signal[path]:
                retain_c0({"operation": "c0_reverse", "phase": "request",
                    "path": path, "action": action, "objective_identity": obj.identity,
                    "value_bars": owned(action_credit[:, action])})
                pulled = obj.adapter.pullback(obj.implicit_steps[path, action],
                                               action_credit[:, action].tolist())
                returned = {"children": pulled.children,
                    "probability_plus": pulled.probability_plus,
                    "full_state": pulled.full_state, "current_fee": pulled.current_fee,
                    "features": pulled.features, "profile": pulled.profile,
                    "layout": pulled.layout}
                retain_c0({"operation": "c0_reverse", "phase": "returned",
                           "path": path, "action": action, "returned": returned})
                child = np.array(pulled.children, dtype="<f8")
                prob = np.array(pulled.probability_plus, dtype="<f8")
                local = np.array(pulled.full_state, dtype="<f8")
                if (child.shape != (n, 2) or prob.shape != (n,) or local.shape != (n, 400)
                        or not all(np.isfinite(a).all() for a in (child, prob, local))):
                    raise ValueError("Complete finite positive-support C0 pullback")
                for column, sign in enumerate((-1, 1)):
                    credit[path + ((action, sign),)] += child[:, column]
                signal[path][action] += prob
                offset = 0
                for name, array in state[path].items():
                    width = array[0].size
                    array += local[:, offset:offset + width].reshape(array.shape)
                    offset += width
                continue_fee[path][action] = np.array(pulled.current_fee, dtype="<f8")
                reverse_records[path, action] = returned
    else:
        weighted = obj.external_path_posterior
        root_fee = -weighted.sum(axis=1)
        index = {path: j for j, path in enumerate(paths)}
        for path in paths:
            node = tree.nodes[path]
            forced = tree.static or len(path) == 2
            moment[path] = -weighted[:, index[path]] / (ETA * obj.moments[path])
            action_mass = np.zeros((n, 3), dtype="<f8")
            action_mass[:, 0] = weighted[:, index[path]]
            emit_fee[path] = -action_mass[:, 0]
            for action in signal[path]:
                branch_mass = {}
                for sign in (-1, 1):
                    prefix = path + ((action, sign),)
                    columns = [j for j, leaf in enumerate(paths) if leaf[:len(prefix)] == prefix]
                    branch_mass[sign] = weighted[:, columns].sum(axis=1)
                action_mass[:, action] = branch_mass[-1] + branch_mass[1]
                probability = node.signals[action].probability_plus
                if np.any(probability <= 0) or np.any(probability >= 1):
                    raise ValueError("Natural innovation has two positive supported outcomes")
                signal[path][action] = -(branch_mass[1] / probability -
                                          branch_mass[-1] / (1 - probability)) / ETA
                continue_fee[path][action] = -action_mass[:, action]
            actor[path] = _actor_bar(node, -action_mass / ETA, forced)
    head_bars = {}
    zero_heads = tuple(owned(np.zeros_like(a)) for a in tree.nodes[()].head_tape.outputs)
    for path in paths:
        if obj.scope != PROPOSAL:
            head_bars[path] = zero_heads
        else:
            qbars, mbars = obj.proposal_bars[path]["quality"], obj.proposal_bars[path]["moment"]
            combined = []
            for qb, mb in zip(qbars, mbars):
                shape = (n,) + (1,) * (qb.ndim - 1)
                value = quality[path].reshape(shape) * qb + moment[path].reshape(shape) * mb
                if not np.isfinite(value).all():
                    raise FloatingPointError("Nonfinite combined proposal head bar")
                combined.append(owned(value))
            head_bars[path] = tuple(combined)
    for path in paths:
        arrays = (quality[path], moment[path], actor[path],
                  *signal[path].values(), *state[path].values(), emit_fee[path],
                  *continue_fee[path].values())
        if not all(np.isfinite(a).all() for a in arrays):
            raise FloatingPointError("Nonfinite objective cotangent")
    return {"tree_binding": obj.binding, "objective_identity": obj.identity,
            "objective": which, "scope": obj.scope, "sign": "utility_ascent",
            "head_bars": head_bars, "actor_logit_bars": actor,
            "signal_probability_bars": signal, "state_bars": state,
            "terminal_quality_bars": quality, "terminal_external_moment_bars": moment,
            "fee_bars": {"root_base": root_fee.copy(), "row_setup": root_fee.copy(),
                         "row_copy": root_fee.copy(), "extra_initial": root_fee.copy(), "emit": emit_fee,
                         "continue": continue_fee},
            "c0_reverse_records": reverse_records,
            "c0_reverse_batch_calls": len(reverse_records),
            "c0_scalar_reverse_calls": n * len(reverse_records),
            "physical_reverse_performed": False,
            "hard_codec_total_gradient_claimed": False,
            "head_bar_scope": ("proposal_score_chain_only" if obj.scope == PROPOSAL else
                              "zero_head_bar_independent_leaf_fixture" if obj.scope == FIXTURE else
                              "zero_head_bar_no_derivative_at_hard_switches")}


def record(obj):
    """Explicit snapshot content, excluding unrecordable Python owner objects."""
    _admit_objective(obj.tree, obj)
    return {"scope": obj.scope, "identity": obj.identity, "tree_binding": obj.binding,
            "gross": obj.gross, "external_moments": obj.moments, "values": obj.values,
            "action_values": obj.action_values, "action_posteriors": obj.action_posteriors,
            "implicit_steps": {key: _step_record(step) for key, step in obj.implicit_steps.items()},
            "row_fixed_fees": obj.row_fixed_fees, "context_values": obj.context_values,
            "context_posterior": obj.context_posterior,
            "external_path_posterior": obj.external_path_posterior,
            "physical_path_mass": obj.physical_path_mass,
            "proposal_bars": obj.proposal_bars, "metrics": obj.metrics}
