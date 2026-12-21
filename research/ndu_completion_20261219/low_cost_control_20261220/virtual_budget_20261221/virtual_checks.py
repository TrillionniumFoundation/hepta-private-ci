"""Observe real single-path calls through a proxy, without modifying frozen modules."""
from collections import Counter

import numpy as np

from virtual_control import DYNAMIC, FEATURE_BUDGET, FEATURE_UNIT, actor_cost
from virtual_single_path import rollout
from frozen_generator import sigmoid
from path_checks import leaf_index, random_seed, serializable


class ObservedGenerator:
    """Read-only generator proxy recording actual calls and current image logits."""

    def __init__(self, generator):
        self.generator, self.weights = generator, generator.weights
        self.calls, self.image_logits = [], None

    def linear(self, name, value):
        output = self.generator.linear(name, value)
        weight = self.weights[name + ".weight"]
        self.calls.append(dict(layer=name, input_shape=list(value.shape), weight_shape=list(weight.shape),
                               weight_layout="out_in", output_shape=list(output.shape), macs=int(weight.size)))
        if name == "image_head":
            self.image_logits = output.copy()
        elif name == "image_refiner.2":
            self.image_logits = self.image_logits + output
        return output


def common_scientific_fields(out):
    """Remove only declared physical-budget and new annotation fields for 18k comparison."""
    result = serializable(out)
    for name in ("budget", "feature_budget", "additional_dispatch_linear_macs"):
        result.pop(name, None)
    for step in result["trace"]:
        step.pop("physical_remaining_units", None)
    return result


def checked_rollout(generator, inputs, parameters, policy, budget, sample_seed):
    if policy not in DYNAMIC:
        raise ValueError("New actual execution is restricted to dynamic policies")
    arm = "original" if policy == "original" else policy.split("_", 1)[1]
    observed, draws = ObservedGenerator(generator), []
    rng = np.random.default_rng(sample_seed)

    class TrackedRNG:
        def choice(self, count, *, p):
            chosen = int(rng.choice(count, p=p))
            draws.append(dict(selected=chosen, probability=float(p[chosen])))
            return chosen

    out = rollout(observed, inputs, parameters, arm, TrackedRNG(), budget=budget)
    if [call for call in out["linear_calls"] if call["layer"] != "linear_actor"] != observed.calls:
        raise AssertionError("Reported layer calls differ from actual observations")
    expected = Counter({"encoder.0": 1, "encoder.2": 1, "text_head": 1, "image_head": 1})
    for letter, name in (("T", "text_refiner"), ("I", "image_refiner")):
        if letter in out["route"]:
            expected.update({name + ".0": 1, name + ".2": 1})
    decisions = len(out["trace"])
    if decisions != (1 if not out["route"] else 2):
        raise AssertionError("A complete learned path omitted a decision/STOP liability")
    if policy == "original":
        expected.update({"actor.0": decisions, "actor.2": decisions})
    else:
        expected["linear_actor"] = decisions
    if Counter(call["layer"] for call in out["linear_calls"]) != expected:
        raise AssertionError("Selected operator inventory differs from actual work")
    expected_cost = 5792 + 3200 * ("T" in out["route"]) + 4928 * ("I" in out["route"]) + actor_cost(policy) * decisions
    if not (expected_cost == out["macs"] == out["measured_macs"] == out["spent"] <= budget):
        raise AssertionError("Actual integer MAC ledger exceeds or differs from the physical contract")
    if len(draws) != 1 + ("T" in out["route"]) or draws != [
            {key: sample[key] for key in ("selected", "probability")} for sample in out["samples"]]:
        raise AssertionError("Greedy control changed the shared text RNG contract")
    if out["token"] != draws[-1]["selected"] or not np.array_equal(out["image"], sigmoid(observed.image_logits)[0]):
        raise AssertionError("Termination changed the current token/image payload")
    spent, used = 5792, [False, False]
    for step in out["trace"]:
        fee = actor_cost(policy)
        if (step["spent_before"] != spent or step["used_before"] != used or step["actor_macs"] != fee
                or step["remaining_units"] != (18000 - spent) / 18000
                or step["physical_remaining_units"] != (budget - spent) / 18000):
            raise AssertionError("Virtual feature/physical ledger before-state mismatch")
        spent += fee
        menu = [True, not used[0] and spent + 3200 + (0 if used[1] else fee) <= budget,
                not used[1] and spent + 4928 + (0 if used[0] else fee) <= budget]
        if (step["spent_after_decision"] != spent or step["legal"] != menu
                or not menu[step["action"]] or int(np.argmax(step["probabilities"])) != step["action"]):
            raise AssertionError("Physical mask, argmax or final-decision liability mismatch")
        action = step["action"]
        if action:
            if used[action - 1]:
                raise AssertionError("Repeated refiner")
            used[action - 1] = True
            spent += (0, 3200, 4928)[action]
        elif step is not out["trace"][-1]:
            raise AssertionError("Work continued after STOP")
    if (spent != out["spent"] or out["forced_stop"] != all(used) or out["feature_budget"] != FEATURE_BUDGET
            or FEATURE_UNIT != 18000 or out["additional_dispatch_linear_macs"] != 0):
        raise AssertionError("Terminal ledger or declared virtual feature contract differs")
    return out
