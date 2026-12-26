"""Actual lookup paths, original heads, global risk, and paid rejection checks."""
import copy
import math
import sys
import numpy as np
import root_dependencies as upstream
from root_dependencies import core, dep, qualification
from observable_policy import RuntimeModel, ObservablePolicy
import policy_compiler
import lazy_runtime
from export_model import context_graph


def paths(context):
    def visit(key, path):
        yield path, key
        node = context["nodes"][key]
        if node["generation"] < 2:
            for action in (1, 2):
                branch = node["refinements"][str(action)]
                for sign, side in ((-1, "minus"), (1, "plus")):
                    yield from visit(branch[side], path+((action, sign),))
    return tuple(visit(context["root_key"], ()))


def draws(context, policy, path):
    actors, outcomes, key = [0., 0., 0.], [0., 0.], context["root_key"]
    for depth, (action, sign) in enumerate(path):
        probability = policy.lookup(key)
        actors[depth] = math.fsum(probability[:action]) + probability[action]/2
        branch = context["nodes"][key]["refinements"][str(action)]
        plus = branch["p_plus"]
        outcomes[depth] = (1-plus)/2 if sign == -1 else (1-plus)+plus/2
        key = branch["minus" if sign == -1 else "plus"]
    actors[len(path)] = policy.lookup(key)[0]/2
    return actors, outcomes


def integrate(records):
    for context in (0, 1):
        rows = [r for r in records if r["context"] == context]
        if len(rows) != 21 or abs(math.fsum(r["mass"] for r in rows)-1) > 2e-13:
            raise AssertionError("the complete two-context executed path law is required")
    moment = math.fsum(r["mass"]*math.exp(-4*r["external_net_terminal_ce"]) for r in records)/2
    gross = math.fsum(r["mass"]*math.exp(-4*r["original_terminal_ce"]) for r in records)/2
    return {"moment": moment, "external_net_ce": -math.log(moment)/4,
        "gross_terminal_ce": -math.log(gross)/4,
        "mean_work": math.fsum(r["mass"]*r["work_units"] for r in records)/2,
        "maximum_work": max(r["work_units"] for r in records)}


def profiler(counts):
    original = qualification.profiler(counts)
    code = ObservablePolicy.lookup.__code__
    def record(frame, event, value):
        original(frame, event, value)
        if frame.f_code is code:
            if event == "call":
                key = "observable_policy.lookup.calls"
            elif event == "return":
                key = "observable_policy.lookup." + ("completed" if value is not None else "failed")
            else:
                return
            counts[key] = counts.get(key, 0)+1
    return record


def replay(model, metadata, policy, observed, provider, arrays, counts):
    records, original_records, maximum_error = [], [], 0.
    for context in metadata["contexts"]:
        index = context["index"]
        law = provider.bind(observed[index:index+1])
        for number, (path, key) in enumerate(paths(context)):
            actors, outcomes = draws(context, policy, path)
            before, previous = dict(counts), sys.getprofile()
            sys.setprofile(profiler(counts))
            try:
                run = lazy_runtime.run(model, policy, observed[index:index+1],
                    actor_uniforms=actors, result_uniforms=outcomes)
            finally:
                sys.setprofile(previous)
            changes = {k: v-before.get(k, 0) for k, v in counts.items() if v != before.get(k, 0)}
            for name, expected in (("observable_policy.lookup.calls", len(path)+1),
                    ("visible_kernel.evaluate.calls", len(path)), ("qvi.step.calls", 16*len(path)),
                    ("qvi.initial_state.calls", 1), ("original_prepare.calls", 1)):
                if changes.get(name, 0) != expected:
                    raise AssertionError("actual lookup computation differs from its path tariff")
            for name in ("full_tree.forward", "actor", "qvi.rollout", "original_target_map.bind",
                         "original_joint_terminal.terminal", "weighted_implicit.solve"):
                if changes.get(name+".calls", 0):
                    raise AssertionError("offline evaluation was used during deployment")
            if (run.path != path or run.work_units != core.work(len(path))
                    or run.remaining_units != 40-run.work_units or run.model_id != model.model_id
                    or run.policy_id != policy.policy_id or run.target_or_target_law_consumed
                    or run.full_tree_computed_online or run.visible_kernel_source_id != model.signal.source_id
                    or any(e["status"] != "completed" for e in run.ledger)):
                raise AssertionError("actual visible-state execution contract failed")
            actual_key, log_mass, old_log_mass = context["root_key"], 0., 0.
            for depth, visit in enumerate(run.visits):
                node = context["nodes"][actual_key]
                expected = np.array([node["state"]], dtype=np.float64)
                error = float(np.max(np.abs(visit["state_words"]-expected)))
                maximum_error = max(maximum_error, error)
                action = path[depth][0] if depth < len(path) else 0
                if visit["public_key"] != actual_key or error != 0 or visit["action"] != action:
                    raise AssertionError("exact visible-state lookup differs from the admitted N1 export")
                log_mass += math.log(visit["probability"][action])
                old_log_mass += math.log(node["original_pi"][action])
                if depth < len(path):
                    branch = node["refinements"][str(action)]
                    plus = visit["actual_probability_plus"]
                    sign = path[depth][1]
                    if plus != branch["p_plus"] or sign != visit["sampled_sign_for_audit_only"]:
                        raise AssertionError("the executed selected innovation differs")
                    term = math.log(plus if sign == 1 else 1-plus)
                    log_mass, old_log_mass = log_mass+term, old_log_mass+term
                    actual_key = branch["minus" if sign == -1 else "plus"]
                arrays[f'{metadata["name"]}_{index}_{number}_{depth}_state'] = visit["state_words"].copy()
            terminal = dep.terminal.terminal(run.outputs, observed[index:index+1], law)
            gross = float(terminal.value[0])
            if abs(gross-context["nodes"][key]["terminal_ce"]) > 2e-13:
                raise AssertionError("the actual head's terminal CE differs from the exported value")
            arrays[f'{metadata["name"]}_{index}_{number}_outputs'] = run.outputs.copy()
            row = {"context": index, "path": path, "log_mass": log_mass, "mass": math.exp(log_mass),
                "work_units": run.work_units, "original_terminal_ce": gross,
                "external_net_terminal_ce": gross-core.PRICE*run.work_units,
                "actor_uniforms": actors, "result_uniforms": outcomes, "ledger": run.ledger,
                "actual_function_calls": changes, "remaining_units": run.remaining_units,
                "actual_visits": [{k: v for k, v in visit.items() if k != "state_words"}
                                  for visit in run.visits]}
            records.append(row)
            original_records.append({**row, "log_mass": old_log_mass, "mass": math.exp(old_log_mass)})
    return {"model": metadata["name"], "policy_id": policy.policy_id, "executions": len(records),
        "maximum_exact_state_error": maximum_error, "actual_paths": records,
        "original_policy_on_same_actual_paths": original_records,
        "metrics": integrate(records), "original_policy_metrics": integrate(original_records)}


def rejection_checks(models, metadata, policy, observed):
    selected = next(m for m in models.values() if m.model_id == policy.model_id)
    other = next(m for m in models.values() if m.model_id != policy.model_id)
    kwargs = {"actor_uniforms": [0., 0., 0.], "result_uniforms": [0., 0.]}
    rejected, failures = [], []
    cases = [
        ("cross_model", lambda: lazy_runtime.run(other, policy, observed[:1], **kwargs)),
        ("old_cap38", lambda: lazy_runtime.run(selected, policy, observed[:1], budget=38, **kwargs)),
        ("batch_two", lambda: lazy_runtime.run(selected, policy, observed, **kwargs)),
        ("missing_context_word", lambda: policy_compiler.vertices(metadata, [(0,)*5])),
        ("invalid_action", lambda: policy_compiler.vertices(metadata, [(3,)*5, (0,)*5])),
        ("boolean_action", lambda: policy_compiler.vertices(metadata, [(True,)*5, (0,)*5]))]
    for name, call in cases:
        try:
            call()
        except ValueError as error:
            rejected.append({"case": name, "reason": str(error)})
        else:
            raise AssertionError("bad preflight was accepted: " + name)
    context = metadata["contexts"][0]
    changed = observed[:1].copy()
    changed[0, int(np.flatnonzero(core.VISIBLE)[0])] += 1e-6
    child = context["nodes"][context["root_key"]]["refinements"]["1"]["minus"]
    removed = ObservablePolicy(policy.model_id, {k: v for k, v in policy.rows.items() if k != child})
    actors, outcomes = draws(context, policy, ((1, -1),))
    illegal = ObservablePolicy(policy.model_id, {**dict(policy.rows), context["root_key"]: (1., 0., 0.)})
    paid = [("unknown_public_input", policy, changed, kwargs, 2),
        ("unknown_after_paid_refinement", removed, observed[:1],
         {"actor_uniforms": actors, "result_uniforms": outcomes}, 20),
        ("forced_emit_at_nonterminal", illegal, observed[:1], kwargs, 2)]
    for name, table, data, random, units in paid:
        try:
            lazy_runtime.run(selected, table, data, **random)
        except upstream.runtime.ExecutionFailure as error:
            if (sum(e["units"] for e in error.ledger) != units or error.remaining != 40-units
                    or error.ledger[-1]["status"] != "failed_attempt"
                    or error.ledger[-1]["kind"] != "observable_policy_lookup"):
                raise AssertionError("failed paid lookup lost already spent work")
            failures.append({"case": name, "units": units, "remaining": error.remaining,
                             "ledger": error.ledger, "reason": str(error)})
        else:
            raise AssertionError("bad paid lookup was accepted: " + name)
    return {"preflight_rejections": rejected, "paid_failures": failures}


def alias_probe(anchor, observed, provider, export, parse_export, arrays):
    parameters = {k: v.copy() for k, v in anchor.parameters.items()}
    parameters["driver_raw"].fill(1000.)
    arrays["alias_probe_driver_raw"] = parameters["driver_raw"].copy()
    model = RuntimeModel(parameters, anchor.mean, anchor.signal)
    context = context_graph(model, observed[:1], provider, 0)
    if context["raw_physical_path_nodes"] != 21 or context["unique_observable_nodes"] != 3:
        raise AssertionError("the declared saturated-state alias fixture did not occur")
    metadata = {"model_id": model.model_id, "contexts": [context]}
    policy = policy_compiler.vertices(metadata, [(0, 1)])
    records, public_keys = [], []
    for action in (1, 2):
        for sign in (-1, 1):
            path = ((action, sign),)
            actors, outcomes = draws(context, policy, path)
            run = lazy_runtime.run(model, policy, observed[:1],
                                  actor_uniforms=actors, result_uniforms=outcomes)
            if run.path != path or run.work_units != 22 or len(run.visits) != 2:
                raise AssertionError("the alias physical route was not actually executed")
            visit = run.visits[1]
            public_keys.append((visit["public_key"], tuple(visit["probability"]), visit["action"]))
            arrays[f"alias_{action}_{sign}_state"] = visit["state_words"].copy()
            records.append({"private_path_for_audit_only": path, "public_key": visit["public_key"],
                "probability": visit["probability"], "action": visit["action"],
                "work_units": run.work_units, "ledger": run.ledger})
    if len(set(public_keys)) != 1:
        raise AssertionError("identical public states acquired private-history-dependent policies")
    duplicate = copy.deepcopy(context)
    duplicate["index"] = 1
    conflict_rejected, strict_rejected = False, False
    try:
        policy_compiler.vertices({"model_id": model.model_id, "contexts": [context, duplicate]},
                                 [(0, 1), (0, 2)])
    except ValueError:
        conflict_rejected = True
    candidate = copy.deepcopy(export)
    candidate["models"][0]["contexts"][0] = context
    try:
        parse_export(candidate)
    except ValueError as error:
        strict_rejected, strict_reason = True, str(error)
    if not conflict_rejected or not strict_rejected:
        raise AssertionError("private policy conflict or unsupported shared-state DAG was admitted")
    return {"independent_interface_probe_not_a_scientific_candidate": True,
        "only_parameter_override": {"driver_raw": [[1000.]*5]*2},
        "raw_path_nodes": 21, "unique_public_nodes": 3,
        "actual_four_distinct_physical_routes": records,
        "private_history_conflict_rejected": conflict_rejected,
        "strict_tree_solver_rejected_alias_DAG": strict_rejected,
        "strict_tree_reason": strict_reason, "full_alias_graph": context}
