"""Compile fixed-model policies using only public observable state keys."""
from observable_policy import ObservablePolicy


def merge(rows, key, probability):
    probability = tuple(probability)
    if key in rows and rows[key] != probability:
        raise ValueError("one public observation cannot have two policies from private histories")
    rows[key] = probability


def original(model):
    rows = {}
    for context in model["contexts"]:
        for key, node in context["nodes"].items():
            merge(rows, key, node["original_pi"])
    policy = ObservablePolicy(model["model_id"], rows)
    if policy.policy_id != model["original_policy_id"]:
        raise ValueError("original compiled policy identity differs")
    return policy


def vertices(model, context_words):
    if len(context_words) != len(model["contexts"]):
        raise ValueError("one complete visible-decision word per original context is required")
    rows = {}
    for context, word in zip(model["contexts"], context_words):
        if (len(word) != len(context["decision_keys"])
                or any(type(x) is not int or x not in (0, 1, 2) for x in word)):
            raise ValueError("each observable decision requires an integer floor vertex")
        choices = dict(zip(context["decision_keys"], word))
        for key, node in context["nodes"].items():
            probability = ((1., 0., 0.) if node["generation"] == 2 else
                tuple(14/16 if action == choices[key] else 1/16 for action in range(3)))
            merge(rows, key, probability)
    return ObservablePolicy(model["model_id"], rows)
