"""Frozen integer actor plus the original paid, selected full400 branch.

The ELF supplies an action and completed-action budget quote. Python charges
the original physical operations before each attempt; quotes never debit a
second ledger. No target law or full tree is available to this entry point.
"""
from dataclasses import dataclass
import numpy as np
from root_dependencies import core, dep, runtime as original_runtime
from observable_policy import RuntimeModel, ObservablePolicy, observation_key
from floor_actor_contract import encode_input, consume_word
from native_binding import FrozenNativeActor

PROFILE = "hepta.qvi.hia-exact-floor.lazy-full400.v1.h1.eta4.cap40"
MODEL_ID = "d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9"
POLICY_ID = "cab6665c8753aa58e7739ee3c3a7782bb29d089f54e486156b927b0785136f74"


@dataclass
class Run:
    path: tuple
    state: object
    outputs: np.ndarray
    visits: tuple
    ledger: tuple
    work_units: int
    remaining_units: int
    consumed_actor_buckets: tuple
    visible_kernel_source_id: str
    model_id: str = MODEL_ID
    policy_id: str = POLICY_ID
    profile: str = PROFILE
    target_or_target_law_consumed: bool = False
    full_tree_computed_online: bool = False
    floating_physics_executed_in_hia: bool = False


def run(model, policy, observed, native, *, actor_buckets, result_uniforms, budget=40):
    if type(model) is not RuntimeModel or type(policy) is not ObservablePolicy:
        raise ValueError("The frozen original model and observable admission table are required")
    model.check()
    if model.model_id != MODEL_ID or policy.model_id != MODEL_ID or policy.policy_id != POLICY_ID:
        raise ValueError("Only the frozen selected model and exact constant floor table are admitted")
    if type(native) is not FrozenNativeActor or native.closed:
        raise ValueError("An actual open retained-ELF binding is required")
    if type(budget) is not int or budget != 40:
        raise ValueError("This distinct native policy profile requires cap40")
    if (type(actor_buckets) not in (tuple, list) or len(actor_buckets) != 2
            or any(type(x) is not int or not 0 <= x <= 15 for x in actor_buckets)):
        raise ValueError("Exactly two potential nonterminal u4 buckets are required")
    outcomes = original_runtime.uniforms(result_uniforms, 2)
    observed = np.asarray(observed, dtype=np.float64)
    if (observed.shape != (1, 64) or not np.isfinite(observed).all()
            or np.any(observed < 0) or np.any(observed > 1)
            or np.any(observed[:, core.MISSING] != 0)):
        raise ValueError("Exactly one original masked public context is required")
    ledger, visits, consumed, path, remaining = [], [], [], (), budget

    def charge(kind, units):
        nonlocal remaining
        if remaining < units:
            raise ValueError("The remaining physical budget is exhausted")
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
            node_budget, horizon = remaining, 2 - generation
            if node_budget != core.remaining(generation):
                raise AssertionError("The native actor and original physical clocks differ")
            event = charge("hia_actor_and_public_admission", 1)
            key = observation_key(observed, generation, node_budget, state)
            expected_probability = (1., 0., 0.) if generation == 2 else (14/16, 1/16, 1/16)
            if policy.lookup(key) != expected_probability:
                raise ValueError("The known observable state violates the frozen exact floor table")
            bucket = 0 if generation == 2 else actor_buckets[generation]
            if generation < 2:
                consumed.append(bucket)
            code = encode_input(bucket, horizon, node_budget)
            native_call = native.call(code)
            quote = consume_word(code, native_call["returned_word"])
            action = quote["action_code"]
            event["status"] = "completed"
            visit = {"public_key": key, "generation": generation,
                "remaining_before_controller": node_budget, "state_words": state.flat().copy(),
                "probability": expected_probability, "action": action,
                "bucket": bucket, "bucket_is_random_draw": generation < 2,
                "native_call": native_call, "quote": quote, "quote_reconciled": False}
            visits.append(visit)
            if action == 0:
                event = charge("two_terminal_heads", 2)
                outputs = dep.physical.readout(state) @ parameters["head_w"] + parameters["head_b"]
                if not np.isfinite(outputs).all():
                    raise FloatingPointError("Nonfinite actual token/image terminal head")
                event["status"] = "completed"
                if (not quote["done"] or quote["next_horizon"] != 0
                        or quote["remaining_budget"] != remaining):
                    raise AssertionError("The native Emit quote differs from completed physical work")
                visit["quote_reconciled"] = True
                work = sum(x["units"] for x in ledger)
                if work != core.work(generation) or work + remaining != budget:
                    raise AssertionError("The physical ledger does not reconcile")
                return Run(path, state, outputs, tuple(visits), tuple(ledger), work,
                           remaining, tuple(consumed), model.signal.source_id)
            if generation == 2 or remaining < 1 + 16 + 3:
                raise ValueError("Refinement would consume the final Emit reserve")
            event = charge("selected_innovation_kernel", 1)
            clock = np.array([[generation/2, node_budget/40]])
            features = np.concatenate((dep.physical.readout(state), encoded, clock), axis=1)
            plus = float(model.signal.evaluate(features, action).probability_plus[0])
            sign = -1 if original_runtime.sample([1-plus, plus], outcomes[generation]) == 0 else 1
            visit.update(actual_probability_plus=plus, sampled_sign_for_audit_only=sign)
            event["status"] = "completed"
            held = encoded + core.OFFSET*np.tanh(parameters["driver_raw"][action-1] + sign*core.DELTA)
            for _ in range(16):
                event = charge("qvi_tick", 1)
                state = dep.q.step(parameters["body"], state, held).state
                event["status"] = "completed"
            path += ((action, sign),)
            if (quote["done"] or quote["next_horizon"] != horizon - 1
                    or quote["remaining_budget"] != remaining):
                raise AssertionError("The native refinement quote differs from completed physical work")
            visit["quote_reconciled"] = True
        raise AssertionError("The finite native policy runtime failed to terminate")
    except (ValueError, FloatingPointError, AssertionError) as error:
        if ledger and ledger[-1]["status"] == "started":
            ledger[-1]["status"] = "failed_attempt"
        failure = original_runtime.ExecutionFailure(error, ledger, remaining)
        failure.model_id, failure.policy_id, failure.profile = MODEL_ID, POLICY_ID, PROFILE
        failure.visits = tuple(visits)
        failure.consumed_actor_buckets = tuple(consumed)
        raise failure from error
