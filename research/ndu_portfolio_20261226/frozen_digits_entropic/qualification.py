"""Independent scalar checks against the original target-blind rollout."""

import math
import time

import numpy as np

import canonical_generator as canonical


class ForcedTokens:
    def __init__(self, tokens):
        self.tokens = list(tokens)
        self.probabilities = []

    def choice(self, count, p):
        if count != 10 or len(self.probabilities) >= len(self.tokens):
            raise AssertionError("Unexpected generator sampling call")
        self.probabilities.append(np.asarray(p).copy())
        return self.tokens[len(self.probabilities) - 1]


def realized_quality(output, target, label):
    if output["token"] != int(label):
        return 0.0
    weights = [1.0 + 3.0 * float(value) for value in target]
    error = math.fsum(weight * (float(pixel) - float(truth)) ** 2
                      for weight, pixel, truth in zip(weights, output["image"], target))
    return 1.0 - error / math.fsum(weights)


def check_path(tree, output, forced, initial, final, dynamic_width=None):
    route = output["route"]
    expected_image = (tree["image0"][0] if "I" not in route else
                      tree["image_i"][0, final if route == "TI" else initial])
    if not np.array_equal(expected_image, output["image"]):
        raise AssertionError("Actual pixel output differs from finite law")
    if output["token"] != (final if "T" in route else initial):
        raise AssertionError("Actual token output differs from finite law")
    if not np.array_equal(forced.probabilities[0], tree["p0"][0]):
        raise AssertionError("Initial sampling PMF differs")
    if "T" in route:
        expected_p = tree["p_it" if route == "IT" else "p_t"][0, initial]
        if len(forced.probabilities) != 2 or not np.array_equal(expected_p, forced.probabilities[1]):
            raise AssertionError("Refined sampling PMF differs")
    elif len(forced.probabilities) != 1:
        raise AssertionError("Unexpected refined sample")
    cost = canonical.BASE + canonical.TEXT * ("T" in route) + canonical.IMAGE * ("I" in route)
    if dynamic_width is not None:
        cost += 2 * dynamic_width + dynamic_width * bool(route)
    if output["macs"] != cost or cost > 18000:
        raise AssertionError("Actual billed MACs differ from finite law")


def qualify_static(model, weights, x, target, label):
    tree = canonical.build_tree(model, weights, np.asarray(x)[None])
    rewards = model.quality(tree, np.asarray(target)[None], np.asarray([label]))
    count, macs, maximum_error = 0, 0, 0.0
    for route in canonical.ROUTES:
        terms, masses = [], []
        for initial in range(10):
            for final in range(10) if "T" in route else (initial,):
                forced = ForcedTokens([initial, final])
                output = model.rollout(weights, x, {}, forced, static_route=route)
                if output["route"] != route:
                    raise AssertionError("Static schedule execution differs")
                check_path(tree, output, forced, initial, final)
                probability = float(forced.probabilities[0][initial])
                if "T" in route:
                    probability *= float(forced.probabilities[1][final])
                quality = realized_quality(output, target, label)
                terms.append(probability * math.exp(-canonical.ETA * (quality - canonical.FEE * output["macs"])))
                masses.append(probability)
                count += 1
                macs += output["macs"]
        reference = float(canonical.score(tree, rewards, route=route)["moment"][0])
        error = abs(math.fsum(terms) - reference)
        if error > 1e-12 or abs(math.fsum(masses) - 1.0) > 1e-12:
            raise AssertionError("Independent static-law moment disagrees")
        maximum_error = max(maximum_error, error)
    return {"forced_rollouts": count, "executed_model_macs": macs,
            "max_moment_absolute_difference": maximum_error,
            "pixel_and_sampling_pmf_equality": "bitwise exact"}


def qualify_policy(model, weights, x, target, label, policy):
    tree = canonical.build_tree(model, weights, np.asarray(x)[None])
    rewards = model.quality(tree, np.asarray(target)[None], np.asarray([label]))
    terms, masses, count, macs = [], [], 0, 0
    for initial in range(10):
        for final in range(10):
            forced = ForcedTokens([initial, final])
            output = model.rollout(weights, x, policy, forced)
            check_path(tree, output, forced, initial, final, policy["width"])
            probability = float(forced.probabilities[0][initial])
            if len(forced.probabilities) == 2:
                probability *= float(forced.probabilities[1][final])
            quality = realized_quality(output, target, label)
            terms.append(probability * math.exp(-canonical.ETA * (quality - canonical.FEE * output["macs"])))
            masses.append(probability)
            count += 1
            macs += output["macs"]
            if len(forced.probabilities) == 1:
                break
    reference = float(canonical.score(tree, rewards, policy=policy)["moment"][0])
    error = abs(math.fsum(terms) - reference)
    if error > 1e-12 or abs(math.fsum(masses) - 1.0) > 1e-12:
        raise AssertionError("Actual target-blind policy disagrees with finite law")
    return {"forced_rollouts": count, "executed_model_macs": macs,
            "max_moment_absolute_difference": error,
            "pixel_and_sampling_pmf_equality": "bitwise exact"}


def selected_training_rows(train):
    return np.argsort(train["id"])[[0, 539, 1077]]


def qualify_rows(model, weights, train, policy=None):
    started = time.monotonic()
    records = []
    for index in selected_training_rows(train):
        args = (model, weights, train["x"][index], train["target"][index], train["label"][index])
        record = qualify_static(*args) if policy is None else qualify_policy(*args, policy)
        records.append({"original_train_id": int(train["id"][index]), **record})
    return {"rows": records, "wall_seconds": time.monotonic() - started}
