"""Paid exact-state lookup, then only the selected physical branch."""
from dataclasses import dataclass
import numpy as np
from root_dependencies import core, dep, runtime as original_runtime
from observable_policy import PROFILE, RuntimeModel, ObservablePolicy, observation_key


@dataclass
class Run:
    model_id: str
    policy_id: str
    visible_kernel_source_id: str
    path: tuple
    state: object
    outputs: np.ndarray
    visits: tuple
    ledger: tuple
    work_units: int
    remaining_units: int
    profile: str = PROFILE
    target_or_target_law_consumed: bool = False
    full_tree_computed_online: bool = False


def run(model, policy, observed, *, actor_uniforms, result_uniforms, budget=40):
    if type(model) is not RuntimeModel or type(policy) is not ObservablePolicy:
        raise ValueError("a frozen model and immutable observable policy are required")
    model.check()
    if policy.model_id != model.model_id:
        raise ValueError("the policy belongs to a different physical model")
    if type(budget) is not int or budget != 40:
        raise ValueError("the independent lookup profile requires cap40")
    observed = np.asarray(observed, dtype=np.float64)
    if (observed.shape != (1, 64) or not np.isfinite(observed).all()
            or np.any(observed < 0) or np.any(observed > 1)
            or np.any(observed[:, core.MISSING] != 0)):
        raise ValueError("exactly one masked public input is required")
    actors = original_runtime.uniforms(actor_uniforms, 3)
    outcomes = original_runtime.uniforms(result_uniforms, 2)
    ledger, visits, path, remaining = [], [], (), budget

    def charge(kind, units):
        nonlocal remaining
        if remaining < units:
            raise ValueError("the remaining budget is exhausted")
        remaining -= units
        event = {"kind": kind, "units": units, "status": "started"}
        ledger.append(event)
        return event

    try:
        event = charge("encoder_and_initial_state", 1)
        prepared = dep.physical.prepare(model.parameters, observed, model.mean)
        parameters, encoded = prepared.parameters, prepared.encoded
        state = dep.q.initial_state(parameters["body"], encoded, parameters["adapter"])
        event["status"] = "completed"
        for generation in range(3):
            node_budget = remaining
            if node_budget != core.remaining(generation):
                raise AssertionError("lookup and original physical clocks differ")
            event = charge("observable_policy_lookup", 1)
            key = observation_key(observed, generation, node_budget, state)
            probability = policy.lookup(key)
            if ((generation == 2 and probability != (1., 0., 0.))
                    or (generation < 2 and min(probability) < 1/16)):
                raise ValueError("the table violates the forced-Emit or floor contract")
            action = original_runtime.sample(probability, actors[generation])
            event["status"] = "completed"
            visit = {"public_key": key, "generation": generation, "remaining_before_controller": node_budget,
                     "state_words": state.flat().copy(), "probability": probability, "action": action}
            visits.append(visit)
            if action == 0:
                event = charge("two_terminal_heads", 2)
                outputs = dep.physical.readout(state) @ parameters["head_w"] + parameters["head_b"]
                if not np.isfinite(outputs).all():
                    raise FloatingPointError("nonfinite actual token/image head")
                event["status"] = "completed"
                work = sum(e["units"] for e in ledger)
                if work != core.work(generation) or work+remaining != budget:
                    raise AssertionError("the executed lookup ledger does not reconcile")
                return Run(model.model_id, policy.policy_id, model.signal.source_id, path,
                           state, outputs, tuple(visits), tuple(ledger), work, remaining)
            if generation == 2 or remaining < 1+16+3:
                raise ValueError("refinement would consume the final Emit reserve")
            event = charge("selected_innovation_kernel", 1)
            clock = np.array([[generation/2, node_budget/40]])
            features = np.concatenate((dep.physical.readout(state), encoded, clock), axis=1)
            plus = float(model.signal.evaluate(features, action).probability_plus[0])
            sign = -1 if original_runtime.sample([1-plus, plus], outcomes[generation]) == 0 else 1
            visit.update(actual_probability_plus=plus, sampled_sign_for_audit_only=sign)
            event["status"] = "completed"
            held = encoded+core.OFFSET*np.tanh(parameters["driver_raw"][action-1]+sign*core.DELTA)
            for _ in range(16):
                event = charge("qvi_tick", 1)
                state = dep.q.step(parameters["body"], state, held).state
                event["status"] = "completed"
            path += ((action, sign),)
        raise AssertionError("the finite lookup runtime failed to terminate")
    except (ValueError, FloatingPointError, AssertionError) as error:
        if ledger and ledger[-1]["status"] == "started":
            ledger[-1]["status"] = "failed_attempt"
        failure = original_runtime.ExecutionFailure(error, ledger, remaining)
        failure.model_id, failure.policy_id, failure.profile = model.model_id, policy.policy_id, PROFILE
        raise failure from error
