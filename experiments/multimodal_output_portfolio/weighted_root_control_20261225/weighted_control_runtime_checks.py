"""Run every physical terminal route using the actual lazy q.step runtime."""
import copy
import math
import numpy as np
import weighted_control_core as core
import weighted_control_runtime as runtime
from weighted_control_dependencies import target_law
from weighted_control_objective import evaluate
from weighted_visible_kernel import FrozenVisibleKernel


def routes(parameters, observed, mean, signal, tree, arrays):
    records, maximum_error = [], 0.
    for context in range(len(observed)):
        for number, target in enumerate(tree.nodes):
            actors, results, prefix = [0., 0., 0.], [0., 0.], ()
            for depth, (action, sign) in enumerate(target):
                node = tree.nodes[prefix]
                policy = node.policy[context]
                actors[depth] = float(sum(policy[:action])+.5*policy[action])
                p = float(node.signals[action].probability_plus[context])
                results[depth] = (1-p)/2 if sign == -1 else (1-p)+p/2
                prefix += ((action, sign),)
            actors[len(target)] = float(tree.nodes[target].policy[context, 0]/2)
            result = runtime.run(parameters, observed[context:context+1], mean, signal,
                actor_uniforms=actors, result_uniforms=results)
            if result.path != target or result.work_units != 4+18*len(target):
                raise AssertionError("the forced physical route or executed tariff differs")
            if (result.remaining_units+result.work_units != 40 or result.visible_kernel_source_id != signal.source_id
                    or result.target_or_target_law_consumed
                    or result.actual_codec_executed or any(e["status"] != "completed" for e in result.ledger)):
                raise AssertionError("target-free completed execution contract failed")
            kinds = [e["kind"] for e in result.ledger]
            if (kinds.count("selected_innovation_kernel") != len(target)
                    or kinds.count("qvi_tick") != 16*len(target)
                    or kinds.count("controller") != len(target)+1):
                raise AssertionError("the lazy runtime computed an unselected branch")
            for stage, visit in enumerate(result.visited):
                expected = tree.nodes[target[:stage]].state.flat()[context:context+1]
                error = float(np.max(np.abs(visit["state_words"]-expected)))
                maximum_error = max(maximum_error, error)
                arrays[f"runtime_{context}_{number}_stage_{stage}_state"] = visit["state_words"]
                if visit["path"] != target[:stage] or error > 1e-12:
                    raise AssertionError("lazy/full-tree physical state disagreement")
            error = float(np.max(np.abs(result.outputs-tree.nodes[target].outputs[context:context+1])))
            maximum_error = max(maximum_error, error)
            if error > 1e-12:
                raise AssertionError("lazy/full-tree head disagreement")
            arrays[f"runtime_{context}_{number}_outputs"] = result.outputs
            records.append({"context": context, "path": target, "actor_uniforms": actors,
                "result_uniforms": results, "work_units": result.work_units,
                "visible_kernel_source_id": result.visible_kernel_source_id,
                "remaining_units": result.remaining_units, "ledger": result.ledger})
    if len(records) != 42:
        raise AssertionError("the predeclared 42 complete physical executions changed")
    return {"executions": len(records), "maximum_state_or_head_error": maximum_error,
            "actual_tick_examples": sum(16*len(row["path"]) for row in records), "records": records}


def admission(parameters, observed, mean, signal, provider, tree, objective):
    rejects = []
    def reject(name, function, classes=(ValueError, FloatingPointError)):
        try:
            function()
        except classes as error:
            rejects.append({"case": name, "exception": type(error).__name__, "reason": str(error)})
        else:
            raise AssertionError("invalid input was accepted: "+name)
    kwargs = {"actor_uniforms": [0., 0., 0.], "result_uniforms": [0., 0.]}
    for budget in (39, 38, 41, True, 40.):
        reject("wrong_budget_"+repr(budget), lambda b=budget: runtime.run(
            parameters, observed[:1], mean, signal, budget=b, **kwargs))
    reject("batch_two_before_encoding", lambda: runtime.run(parameters, observed, mean, signal, **kwargs))
    reject("ghost_law_optimizer_block", lambda: core.forward(
        {**parameters, "target_law": np.zeros(1)}, observed, mean, signal))
    changed = observed.copy()
    changed[0, core.VISIBLE] += .001
    reject("law_bound_to_other_input", lambda: evaluate(tree, provider.bind(changed)))
    wrong = copy.copy(tree)
    wrong.profile = "hepta.qvi.innovation.v1.cap38"
    reject("old_profile_reinterpretation", lambda: evaluate(wrong, objective.law))
    damaged = FrozenVisibleKernel(signal.weight, signal.bias)
    damaged.weight.flags.writeable = True
    damaged.weight[0, 0] += .001
    reject("changed_frozen_signal_law", lambda: core.forward(parameters, observed, mean, damaged))
    for index, value in enumerate((1., -1e-12, math.nan, math.inf, True)):
        reject("bad_uniform_"+str(index), lambda v=value: runtime.sample([.5, .5], v))
    for index, probability in enumerate(([0., 0.], [.4, .4], [-.1, 1.1], [math.nan, 1.])):
        reject("bad_categorical_"+str(index), lambda p=probability: runtime.sample(p, .2))
    boundaries = [(0., 1), (.25, 3), (math.nextafter(1., 0.), 3)]
    for draw, expected in boundaries:
        if runtime.sample([0., .25, 0., .75, 0.], draw) != expected:
            raise AssertionError("half-open categorical CDF selected a zero-mass event")
    return {"rejected_count": len(rejects), "rejections": rejects,
            "cdf_zero_mass_boundary_cases": len(boundaries)}


def billed_failures(parameters, observed, mean, signal, tree, arrays):
    records = []
    maximum = np.finfo(np.float64).max
    encoder = {key: value.copy() for key, value in parameters.items()}
    encoder["encoder_w"].fill(maximum)
    encoder_input, encoder_mean = np.zeros((1, 64)), np.zeros(64)
    encoder_input[:, core.VISIBLE] = 1.
    head = {key: value.copy() for key, value in parameters.items()}
    head["head_w"] = np.broadcast_to(np.sign(tree.nodes[()].readout[0])[:, None]*maximum, (8, 42)).copy()
    head["head_b"].fill(maximum)
    cases = (("finite_encoder_overflow", encoder, encoder_input, encoder_mean, 1, "encoder_and_initial_state"),
             ("finite_head_overflow", head, observed[:1], mean, 4, "two_terminal_heads"))
    for name, p, inputs, center, units, last in cases:
        for key, value in p.items():
            arrays[name+"_parameter_"+key] = value
        arrays[name+"_observed"], arrays[name+"_mean"] = inputs, center
        try:
            with np.errstate(over="raise", invalid="raise"):
                runtime.run(p, inputs, center, signal, actor_uniforms=[0., 0., 0.],
                            result_uniforms=[0., 0.])
        except runtime.ExecutionFailure as error:
            if (sum(e["units"] for e in error.ledger) != units or error.remaining != 40-units
                    or error.ledger[-1]["kind"] != last
                    or error.ledger[-1]["status"] != "failed_attempt"):
                raise AssertionError("a performed failed computation escaped the execution bill")
            records.append({"case": name, "exception": type(error.cause).__name__,
                "reason": str(error.cause), "ledger": error.ledger,
                "charged_units": units, "remaining_units": error.remaining})
        else:
            raise AssertionError("the deliberate finite overflow failed to execute: "+name)
    return records
