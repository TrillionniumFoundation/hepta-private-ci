"""Original finite NDU histories with separate fixed-policy and max-value folds."""
from dataclasses import dataclass
from fractions import Fraction as F

import interval_math as im
import joint_interval_primitives as jp
import joint_global_bounds as gb

COST = {"text": 1, "image": 2}
DURATION = {"text": .3, "image": .5}


def need(condition, label):
    if not condition:
        raise ValueError(label)


def history_id(history):
    return "/".join(a + ("+" if sign == 1 else "-") for a, sign in history) or "ROOT"


@dataclass(frozen=True)
class Candidate:
    identifier: str
    modality: str
    quality: object
    sign: int
    created_spent: int


class PointAlgebra:
    kind = "point_interval_with_seven_derivatives"

    def __init__(self):
        self.events = []

    constant = staticmethod(jp.Jet.constant)
    variable = staticmethod(jp.Jet.variable)
    tanh = staticmethod(jp.tanh)
    sigmoid = staticmethod(jp.sigmoid)

    def event(self, positive, negative, probability, h, model, budget, identifier):
        result, evidence = jp.event(positive, negative, probability, h, *model, budget)
        self.events.append({"history": identifier, **evidence})
        return result


class DomainAlgebra:
    kind = "common_domain_full_seven_coordinate_norm_bounds"

    def __init__(self, radius):
        self.radius = gb.exact(radius)
        need(self.radius > 0, "positive_domain_radius")
        self.events = []

    constant = staticmethod(gb.constant)

    def variable(self, value, index):
        need(type(index) is int and 0 <= index < 7, "original_parameter_index")
        return gb.variable(value, self.radius)

    @staticmethod
    def tanh(value):
        return value.tanh()

    @staticmethod
    def sigmoid(value):
        return value.sigmoid()

    def event(self, positive, negative, probability, h, model, budget, identifier):
        result = gb.implicit_lift(positive, negative, probability, *model, h)
        self.events.append({"history": identifier, "remaining_budget": budget})
        return result


def physical_best(candidates):
    positives = [c for c in candidates if c.modality == "text" and c.sign == 1]
    text = min(positives, key=lambda c: c.created_spent) if positives else candidates[0]
    need(text.modality == "text", "structural_text_branch")
    images = [c for c in candidates if c.modality == "image"]
    need(len(images) <= 1, "original_budget_allows_one_image")
    return text, images[0] if images else None


def build(theta, algebra, initial_budget=3):
    need(type(initial_budget) is int and 0 <= initial_budget <= 3, "original_budget_domain")
    need(len(theta) == 7, "original_seven_parameters")
    C = algebra.constant
    parameters = tuple(algebra.variable(value, i) for i, value in enumerate(theta))
    x = algebra.tanh(parameters[0])
    model = (C(.2) + C(.1) * algebra.tanh(parameters[4]),
             C(.12) * algebra.tanh(parameters[5]), C(.03) * algebra.tanh(parameters[6]))
    seed = Candidate("seed_text", "text", C(.22) + C(.05) * x, 0, 0)
    nodes = []

    def visit(history, budget, candidates):
        spent = initial_budget - budget
        stops = {(candidate.identifier,): candidate.quality - C(.1) * C(spent)
                 for candidate in candidates}
        texts = [candidate for candidate in candidates if candidate.modality == "text"]
        images = [candidate for candidate in candidates if candidate.modality == "image"]
        for text in texts:
            for image in images:
                gap = text.quality - image.quality
                stops[(text.identifier, image.identifier)] = (
                    C(.5) * (text.quality + image.quality) + C(.18)
                    - C(.05) * gap * gap - C(.1) * C(spent))
        text, image = physical_best(candidates)
        gap = text.quality - (image.quality if image is not None else C(0))
        node = {"id": history_id(history), "history": history, "budget": budget,
                "candidates": candidates, "stops": stops, "edges": {},
                "physical_best": (text.identifier, image.identifier if image else None)}
        nodes.append(node)
        for action in COST:
            if COST[action] > budget:
                continue
            index = 1 if action == "text" else 2
            enc, depth = (.7, -.1) if action == "text" else (-.2, .05)
            logit = parameters[index] + C(enc) * x + parameters[3] * gap + C(depth) * C(spent)
            probability = C(.15) + (C(1) - C(2) * C(.15)) * algebra.sigmoid(logit)
            children = []
            for sign in (1, -1):
                if action == "text":
                    base, adjustment, coefficient = (.62, -.01, .10) if sign == 1 else (.12, .02, .10)
                else:
                    base, adjustment, coefficient = (1.04, -.015, .12) if sign == 1 else (.31, .015, .12)
                following = history + ((action, sign),)
                candidate = Candidate(history_id(following), action,
                    C(base) + C(adjustment) * C(spent) + C(coefficient) * x, sign, spent)
                children.append(visit(following, budget - COST[action], candidates + (candidate,)))
            node["edges"][action] = {"children": tuple(children), "p": probability,
                                      "h": DURATION[action], "logit": logit}
        return node

    root = visit((), initial_budget, (seed,))
    need(len({node["id"] for node in nodes}) == len(nodes), "unique_history_nodes")
    if initial_budget == 3:
        need(len(nodes) == 25 and sum(len(n["edges"]) for n in nodes) == 12, "complete_budget3_history_tree")
    return {"root": root, "nodes": nodes, "model": model, "algebra": algebra,
            "parameters": parameters, "initial_budget": initial_budget}


def original_policy(solution):
    result = {}
    for node in solution["nodes"]:
        identifier = history_id(node["state"].history)
        need(identifier not in result, "unique_original_history")
        result[identifier] = {"action": node["selected"], "delivery": tuple(node["stops"][0]["ids"])}
    return result


def validate_policy(graph, policy):
    need(set(policy) == {node["id"] for node in graph["nodes"]}, "same_complete_policy_domain")
    for node in graph["nodes"]:
        item = policy[node["id"]]
        need(set(item) == {"action", "delivery"} and tuple(item["delivery"]) in node["stops"], "valid_fixed_delivery")
        need(item["action"] == "stop" or item["action"] in node["edges"], "valid_fixed_action")


def match_original_physics(graph, solution):
    original = {history_id(node["state"].history): node for node in solution["nodes"]}
    need(set(original) == {node["id"] for node in graph["nodes"]}, "same_original_physical_histories")
    for node in graph["nodes"]:
        state = original[node["id"]]["state"]
        texts = [candidate for candidate in state.candidates if candidate.modality == "text"]
        images = [candidate for candidate in state.candidates if candidate.modality == "image"]
        text = max(texts, key=lambda candidate: candidate.quality)
        image = max(images, key=lambda candidate: candidate.quality) if images else None
        expected = (text.identifier, image.identifier if image else None)
        need(node["physical_best"] == expected and node["budget"] == state.budget,
             "same_actual_physical_selection")
        need(tuple(c.identifier for c in node["candidates"]) == tuple(c.identifier for c in state.candidates),
             "same_available_candidate_order")
    return len(original)


def fixed_value(graph, policy):
    validate_policy(graph, policy)
    visited = []

    def visit(node):
        item = policy[node["id"]]
        visited.append(node["id"])
        if item["action"] == "stop":
            return node["stops"][tuple(item["delivery"])]
        edge = node["edges"][item["action"]]
        positive, negative = (visit(child) for child in edge["children"])
        return graph["algebra"].event(positive, negative, edge["p"], edge["h"],
                                     graph["model"], node["budget"], node["id"])

    return visit(graph["root"]), tuple(visited)


def event_value(positive, negative, probability, h_value, model, budget):
    """Value enclosure only: no derivative of a max or selected branch is returned."""
    h = jp.point(h_value)
    alpha, beta, c = model
    fields = ((h, F(29, 100), F(51, 100), "h"),
              (probability, F(7, 50), F(43, 50), "p"),
              (alpha, -F(31, 100), F(31, 100), "alpha"),
              (beta, -F(13, 100), F(13, 100), "beta"),
              (c, -F(1, 25), F(1, 25), "c"),
              (positive, -F(5, 4), F(9, 4), "positive_child"),
              (negative, -F(5, 4), F(9, 4), "negative_child"))
    for value, lo, hi, name in fields:
        jp.within(value, lo, hi, "optimal_value_" + name)
    mean = probability * positive + (im.ONE - probability) * negative
    noise = jp.sqrt_interval(probability * (im.ONE - probability) / h) * (positive - negative)
    return jp.root_enclosure(mean, noise, h, alpha, beta, c, jp.TARGET_BITS_BY_BUDGET[budget])


def optimal_value(graph):
    need(isinstance(graph["algebra"], PointAlgebra), "optimal_envelope_requires_point_intervals")
    model = tuple(value.value for value in graph["model"])
    records = []

    def visit(node):
        values = [stop.value for stop in node["stops"].values()]
        for action, edge in node["edges"].items():
            positive, negative = (visit(child) for child in edge["children"])
            value, iterations = event_value(positive, negative, edge["p"].value,
                                            edge["h"], model, node["budget"])
            records.append({"history": node["id"], "action": action, "iterations": iterations,
                            "value": value.record()})
            values.append(value)
        return im.Interval(max(value.lo for value in values), max(value.hi for value in values))

    return visit(graph["root"]), records
