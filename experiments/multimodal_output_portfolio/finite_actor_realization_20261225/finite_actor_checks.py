"""Separate offline floor reference and actual original neural runtime replay."""
from dataclasses import replace
import math
import sys
import numpy as np
from finite_actor_dependencies import core, objective, runtime, dep, qualification


def floor_reference(tree, law):
    nodes = {}
    for path, node in tree.nodes.items():
        policy = np.broadcast_to([14/16, 1/16, 1/16], node.policy.shape).copy()
        if len(path) == 2:
            policy[:] = [1., 0., 0.]
        logs = np.full_like(policy, -np.inf)
        np.log(policy, out=logs, where=policy > 0)
        if not path:
            reach = np.zeros(len(tree.observed))
        else:
            previous, (action, sign) = path[:-1], path[-1]
            parent = nodes[previous]
            plus = parent.signals[action].probability_plus
            reach = parent.log_reach + parent.log_policy[:, action] + np.log(plus if sign == 1 else 1-plus)
        nodes[path] = replace(node, policy=policy, log_policy=logs, log_reach=reach)
    reference = replace(tree, nodes=nodes)
    return reference, objective.evaluate(reference, law)


def integrate(records):
    groups = [[r for r in records if r["context"] == i] for i in (0, 1)]
    if any(len(rows) != 21 or abs(math.fsum(r["mass"] for r in rows)-1) > 2e-13 for rows in groups):
        raise AssertionError("the complete two-context 21-path law is required")
    moment = math.fsum(r["mass"] * math.exp(-4*r["external_net_terminal_ce"]) for r in records)/2
    gross_moment = math.fsum(r["mass"] * math.exp(-4*r["original_terminal_ce"]) for r in records)/2
    return {"external_moment": moment, "external_net_ce": -math.log(moment)/4,
            "gross_terminal_ce": -math.log(gross_moment)/4,
            "mean_work": math.fsum(r["mass"]*r["work_units"] for r in records)/2,
            "maximum_work": max(r["work_units"] for r in records)}


def forced_uniforms(tree, context, path):
    actors, outcomes, prefix = [0., 0., 0.], [0., 0.], ()
    for depth, (action, sign) in enumerate(path):
        node = tree.nodes[prefix]
        pi = node.policy[context]
        actors[depth] = float(math.fsum(pi[:action]) + pi[action]/2)
        plus = float(node.signals[action].probability_plus[context])
        outcomes[depth] = (1-plus)/2 if sign == -1 else (1-plus)+plus/2
        prefix += ((action, sign),)
    actors[len(path)] = float(tree.nodes[path].policy[context, 0]/2)
    return actors, outcomes


def replay(parameters, observed, mean, signal, provider, tree, objective_value, arrays, counts):
    records, maximum_error = [], 0.
    for context in range(2):
        law = provider.bind(observed[context:context+1])
        for index, path in enumerate(tree.nodes):
            actors, outcomes = forced_uniforms(tree, context, path)
            captured = []
            profiler = qualification.profiler(counts)
            signal_code = type(signal).evaluate.__code__
            def record(frame, event, result):
                profiler(frame, event, result)
                if frame.f_code is signal_code and event == "return" and result is not None:
                    captured.append((result.action, float(result.probability_plus[0])))
            before = dict(counts)
            previous = sys.getprofile()
            sys.setprofile(record)
            try:
                run = runtime.run(parameters, observed[context:context+1], mean, signal,
                    actor_uniforms=actors, result_uniforms=outcomes)
            finally:
                sys.setprofile(previous)
            changes = {k: v-before.get(k, 0) for k, v in counts.items() if v != before.get(k, 0)}
            expected = {"actor.calls": len(path)+1, "visible_kernel.evaluate.calls": len(path),
                        "qvi.step.calls": 16*len(path), "qvi.initial_state.calls": 1,
                        "original_prepare.calls": 1}
            if any(changes.get(k, 0) != value for k, value in expected.items()):
                raise AssertionError("the original lazy runtime executed unexpected work")
            forbidden = ("full_tree.forward", "qvi.rollout", "original_joint_terminal.terminal",
                         "original_target_map.bind", "weighted_implicit.solve")
            if any(changes.get(k+".calls", 0) for k in forbidden):
                raise AssertionError("online execution used an offline oracle or target law")
            if (run.path != path or run.work_units != core.work(len(path))
                    or run.remaining_units != 40-run.work_units or run.target_or_target_law_consumed
                    or run.actual_codec_executed or run.visible_kernel_source_id != signal.source_id
                    or any(event["status"] != "completed" for event in run.ledger)):
                raise AssertionError("the actual neural execution contract failed")
            log_mass = 0.
            for depth, visit in enumerate(run.visited):
                expected_node = tree.nodes[path[:depth]]
                error = float(np.max(np.abs(visit["state_words"]-expected_node.state.flat()[context:context+1])))
                maximum_error = max(maximum_error, error)
                action = path[depth][0] if depth < len(path) else 0
                if visit["path"] != path[:depth] or visit["action"] != action or error > 1e-12:
                    raise AssertionError("actual state/action differs from full-root forward")
                log_mass += math.log(float(visit["policy"][0, action]))
                if depth < len(path):
                    actual_action, plus = captured[depth]
                    if actual_action != action:
                        raise AssertionError("a different action's innovation kernel ran")
                    sign = path[depth][1]
                    log_mass += math.log(plus if sign == 1 else 1-plus)
                arrays[f"runtime_{context}_{index}_stage_{depth}_state"] = visit["state_words"].copy()
            error = float(np.max(np.abs(run.outputs-tree.nodes[path].outputs[context:context+1])))
            maximum_error = max(maximum_error, error)
            terminal = dep.terminal.terminal(run.outputs, observed[context:context+1], law)
            terminal_error = abs(float(terminal.value[0])-float(objective_value.leaves[path].value[context]))
            if error > 1e-12 or terminal_error > 2e-13:
                raise AssertionError("actual output or offline terminal integration changed")
            arrays[f"runtime_{context}_{index}_outputs"] = run.outputs.copy()
            gross, units = float(terminal.value[0]), run.work_units
            records.append({"context": context, "path": path, "depth": len(path),
                "actor_uniforms": actors, "result_uniforms": outcomes,
                "actual_selected_kernel_probabilities": captured, "log_mass": log_mass,
                "mass": math.exp(log_mass), "work_units": units, "cost": units*core.PRICE,
                "original_terminal_ce": gross, "external_net_terminal_ce": gross-units*core.PRICE,
                "remaining_units": run.remaining_units, "ledger": run.ledger,
                "observed_function_calls": changes, "target_law_consumed_online": False})
    return {"executions": len(records), "maximum_state_or_head_error": maximum_error,
            "actual_tick_examples": sum(16*len(row["path"]) for row in records),
            "metrics": integrate(records), "records": records}
