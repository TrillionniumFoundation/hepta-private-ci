"""SOURCE_ONLY: bounded callable reference, without a top-level invocation."""
from fractions import Fraction
from composite_refinement import CompositePrefixTable, CompositeState, FixedMask
from composite_training import differentiate_context
from training_implicit_ndu import Trace


def fixed_policy(allocation=(Fraction(1, 2), Fraction(1, 2)), stop_immediately=False):
    if type(stop_immediately) is not bool:
        raise ValueError("explicit predeclared STOP reference")
    policy = {}
    for i in range(3):
        for j in range(3):
            for remaining in range(3):
                budget = 2 - i - j
                if budget < 0:
                    continue
                try:
                    state = CompositeState(i, j, budget, remaining)
                except ValueError:
                    continue
                if not state.forced_stop:
                    policy[(i, j, budget, remaining)] = (
                        "STOP" if stop_immediately else allocation
                    )
    return policy


def exact_source_call_bounds():
    """Algebraic upper counts, not observed work or runtime measurements."""
    return {
        "per_context_counterfactual_model_api_calls": 10,
        "per_context_counterfactual_encodes": 2,
        "per_context_counterfactual_advances": 4,
        "per_context_counterfactual_decodes": 4,
        "per_context_counterfactual_dense_macs": 940544,
        "per_context_recursive_gate_calls_max": 4,
        "per_context_recursive_backups_including_setup_max": 5,
        "per_context_signed_density_sqrt_audits_max": 4,
        "per_context_model_autograd_calls_max": 1,
        "per_live_episode_encodes": 2,
        "per_live_episode_advances_max": 2,
        "per_live_episode_decodes_max": 2,
        "per_live_episode_gate_calls_max": 2,
        "new_model_execution_in_source_delivery": 0,
    }


def conditional_train_gradient(loaded, predictors, fence, mean_image,
                               checkpoint_binding, gate, policy, costs,
                               retain_one_context, run_journal):
    """All 64 train contexts, each weight 1/64; no validation/test tuning.

    The private sink retains full per-context law/output/state rows and exact
    identities of each per-context gradient; the final aggregate gradient must
    be retained in full by the owner. Per-context gradient hashes do not permit
    an independent reconstruction of those unsaved vectors.
    Owner admission, source/input after-checks, and durable finally handling are
    mandatory outer responsibilities. This function does not adopt parameters.
    """
    if type(run_journal) is not dict or run_journal or not callable(retain_one_context):
        raise ValueError("fresh retained run journal and explicit private sink")
    run_journal.update(
        status="STARTED", contexts_started=0, contexts_completed=0,
        parameter_updates=0, current_context=None, current_table=None,
        current_trace=None, source_bounds=exact_source_call_bounds(),
    )
    gate_versions = tuple((id(p), p._version) for p in gate.parameters())
    accum, values = None, []
    try:
        fence.check(content=True)
        for ordinal in range(64):
            run_journal["contexts_started"] += 1
            run_journal["current_context"] = ordinal
            table = CompositePrefixTable(
                loaded, predictors, "train", ordinal, fence, mean_image,
                checkpoint_binding,
            )
            run_journal["current_table"] = table.journal
            trace = Trace(maximum_calls=32)
            run_journal["current_trace"] = trace.records
            table.prepare()
            value, gradient, graph = differentiate_context(
                table, gate, policy, trace, costs
            )
            if accum is None:
                accum = {name: tensor.clone() / 64 for name, tensor in gradient.items()}
            else:
                if set(accum) != set(gradient):
                    raise ValueError("complete parameter registry changed between contexts")
                for name, tensor in gradient.items():
                    accum[name].add_(tensor / 64)
            retain_one_context(ordinal, table, value, gradient, graph, trace.records)
            values.append(value)
            run_journal["contexts_completed"] += 1
            run_journal["current_table"] = None
            run_journal["current_trace"] = None
            del table, gradient, graph, trace
        fence.check(content=True)
        if tuple((id(p), p._version) for p in gate.parameters()) != gate_versions:
            raise ValueError("joint gate changed within the full 64-context gradient")
        mean_value = sum(values) / 64
        run_journal.update(
            status="COMPLETE", current_context=None,
            mean_of_conditional_values=True, task_mixture_NDU=False,
            validated_global_optimum=False,
        )
        return mean_value, accum
    except BaseException as error:
        run_journal.update(
            status="FAILED",
            primary_error={"type": type(error).__name__, "message": str(error)},
            uncompleted_or_unretained_work_not_assumed_zero=True,
        )
        raise


def deterministic_baseline_policy(name):
    if name not in ("STOP", "BOTH_NOW", "IMAGE_THEN_SPEECH", "SPEECH_THEN_IMAGE",
                    "IMAGE_TWICE", "SPEECH_TWICE"):
        raise ValueError("predeclared deterministic baselines")
    result = fixed_policy(stop_immediately=True)
    for key in result:
        state = CompositeState(*key)
        if name == "BOTH_NOW":
            result[key] = FixedMask(1, 1) if state.budget == 2 else "STOP"
        elif name == "IMAGE_THEN_SPEECH":
            result[key] = FixedMask(1, 0) if state.image_steps == 0 else FixedMask(0, 1)
        elif name == "SPEECH_THEN_IMAGE":
            result[key] = FixedMask(0, 1) if state.speech_steps == 0 else FixedMask(1, 0)
        elif name == "IMAGE_TWICE":
            result[key] = FixedMask(1, 0)
        elif name == "SPEECH_TWICE":
            result[key] = FixedMask(0, 1)
    return result
