"""Independent observed-layer, RNG and terminal-payload checks for one path."""
from collections import Counter
import copy

import numpy as np

from budget_control import actor_cost, static_route, STATIC, FEATURE_UNIT
from budget_single_path import rollout
from frozen_generator import sigmoid


def random_seed(seed, input_id):
    return int(np.random.SeedSequence([20261220, seed, int(input_id)]).generate_state(1, dtype=np.uint64)[0])


def checked_rollout(generator, inputs, parameters, policy, budget, sample_seed):
    """Observe actual generator calls without enumerating potential outcomes."""
    arm = "original" if policy == "original" else (
        "confidence" if policy in STATIC else policy.split("_", 1)[1])
    route = static_route(policy) if policy in STATIC else None
    actor = None if policy in STATIC or policy == "original" else parameters
    observed, draws, current = [], [], {}
    original = generator.linear
    rng = np.random.default_rng(sample_seed)

    class TrackedRNG:
        def choice(self, count, *, p):
            chosen = int(rng.choice(count, p=p))
            draws.append(dict(selected=chosen, probability=float(p[chosen])))
            return chosen

    def observed_linear(name, value):
        output = original(name, value)
        weight = generator.weights[name + ".weight"]
        observed.append(dict(layer=name, input_shape=list(value.shape),
                             weight_shape=list(weight.shape), weight_layout="out_in",
                             output_shape=list(output.shape), macs=int(weight.size)))
        if name == "image_head":
            current["image_logits"] = output.copy()
        elif name == "image_refiner.2":
            current["image_logits"] = current["image_logits"] + output
        return output

    generator.linear = observed_linear
    try:
        out = rollout(generator, inputs, actor, arm, TrackedRNG(), static_route=route, budget=budget)
    finally:
        generator.linear = original
    neural = [call for call in out["linear_calls"] if call["layer"] != "linear_actor"]
    if neural != observed:
        raise AssertionError("Reported neural layer calls differ from observations")
    expected = Counter({"encoder.0": 1, "encoder.2": 1, "text_head": 1, "image_head": 1})
    for letter, name in (("T", "text_refiner"), ("I", "image_refiner")):
        if letter in out["route"]:
            expected.update({name + ".0": 1, name + ".2": 1})
    decisions = 0 if policy in STATIC else len(out["trace"])
    if policy not in STATIC and decisions != (1 if not out["route"] else 2):
        raise AssertionError("A complete learned route omitted a decision or STOP")
    if policy == "original":
        expected.update({"actor.0": decisions, "actor.2": decisions})
    elif policy not in STATIC:
        expected["linear_actor"] = decisions
    if Counter(call["layer"] for call in out["linear_calls"]) != expected:
        raise AssertionError("An unselected neural operator was executed or a selected one is missing")
    expected_cost = 5792 + 3200 * ("T" in out["route"]) + 4928 * ("I" in out["route"])
    expected_cost += actor_cost(policy) * decisions
    if not (expected_cost == out["measured_macs"] == out["spent"] <= budget):
        raise AssertionError("Actual dense Linear ledger or complete-path budget differs")
    if len(draws) != 1 + ("T" in out["route"]) or draws != [
            {key: item[key] for key in ("selected", "probability")} for item in out["samples"]]:
        raise AssertionError("A greedy controller consumed randomness or a text draw is missing")
    if out["token"] != draws[-1]["selected"] or not np.array_equal(
            out["image"], sigmoid(current["image_logits"])[0]):
        raise AssertionError("STOP/forced termination did not preserve the current payload")
    spent, used = 5792, [False, False]
    for step in out["trace"]:
        a = actor_cost(policy)
        if step["spent_before"] != spent or step["used_before"] != used or step["actor_macs"] != a:
            raise AssertionError("Trace before-state does not match independent replay")
        spent += a
        if step["spent_after_decision"] != spent:
            raise AssertionError("Controller work is missing from the trace")
        if policy not in STATIC:
            menu = [True, not used[0] and spent + 3200 + (0 if used[1] else a) <= budget,
                    not used[1] and spent + 4928 + (0 if used[0] else a) <= budget]
            if step["legal"] != menu or not menu[step["action"]]:
                raise AssertionError("Legal menu omitted a final decision liability")
            if step["remaining_units"] != (budget - step["spent_before"]) / FEATURE_UNIT:
                raise AssertionError("Remaining-budget feature changed coordinate units")
        action = step["action"]
        if action:
            if used[action - 1]:
                raise AssertionError("Refiner executed twice")
            used[action - 1] = True
            spent += (0, 3200, 4928)[action]
        elif step is not out["trace"][-1]:
            raise AssertionError("Execution continued after STOP")
    if spent != out["spent"] or out["forced_stop"] != all(used):
        raise AssertionError("Terminal state differs from trace replay")
    return out


def serializable(out):
    return {key: value.tolist() if isinstance(value, np.ndarray) else copy.deepcopy(value)
            for key, value in out.items()}


def leaf_index(out):
    initial = out["samples"][0]["selected"]
    refined = out["samples"][-1]["selected"]
    return {"": initial, "T": 10 + initial * 10 + refined,
            "TI": 110 + initial * 10 + refined, "I": 210 + initial,
            "IT": 220 + initial * 10 + refined}[out["route"]]
