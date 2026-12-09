"""Fixed mathematical qualification models, with no neural or media imports."""

from fractions import Fraction as F
import itertools
import json
import math

from history_model import DENOMINATOR


def balanced_reference(count):
    quotient, remainder = divmod(DENOMINATOR, count)
    return [F(quotient + int(i < remainder), DENOMINATOR) for i in range(count)]


def action(name, cost, reference, terminal=None, successors=None):
    result = {"name": name, "cost": str(F(cost)), "reference": str(F(reference))}
    if terminal is not None:
        result["terminal"] = terminal
    else:
        result["transitions"] = [
            {"child": child, "probability": str(F(p))} for child, p in successors
        ]
    return result


def model(
    nodes,
    terminal_count,
    target,
    temperature,
    initial_cost=0,
    cost_coefficient=F(1, 10),
):
    labels = [f"joint-output-{index}" for index in range(terminal_count)]
    return (
        {
            "schema": "hepta.general-history-law.finite-model.v1",
            "root": nodes[0]["key"],
            "initial_cost": str(F(initial_cost)),
            "cost_coefficient": str(cost_coefficient),
            "temperature": str(temperature),
            "terminal_labels": labels,
            "nodes": sorted(nodes, key=lambda row: (row["depth"], row["key"])),
        },
        labels,
        tuple(F(x) for x in target),
    )


def feature_gram(labels, vectors, target, uncertainty=F(0)):
    features = [tuple(F(v) for v in row) for row in vectors] + [tuple(target)]
    pairs = []
    bound = F(1)
    for i in range(len(features)):
        for j in range(i, len(features)):
            value = sum(a * b for a, b in zip(features[i], features[j]))
            lower = max(F(0) if i == j else -bound, value - uncertainty)
            upper = min(bound, value + uncertainty)
            pairs.append((i, j, lower, upper))
    denominator = math.lcm(*(v.denominator for row in pairs for v in row[2:]))
    return {
        "schema": "hepta.general-history-law.mean-gram.v1",
        "labels": labels + ["target-mean"],
        "denominator": str(denominator),
        "pairs": [
            {
                "left": i,
                "right": j,
                "lower": str(int(lower * denominator)),
                "upper": str(int(upper * denominator)),
            }
            for i, j, lower, upper in pairs
        ],
        "feature_norm_squared_bound": "1",
        "psd_contract": {
            "kind": "finite_exact_features",
            "vectors": [[str(v) for v in row] for row in features],
        },
    }


def binary(uncertainty=F(0), target=(F(3, 4), F(1, 4))):
    nodes = [
        {
            "key": "root",
            "depth": 0,
            "actions": [
                action("left", 0, F(1, 2), terminal=0),
                action("right", 0, F(1, 2), terminal=1),
            ],
        }
    ]
    declared, labels, target = model(nodes, 2, target, F(1, 8), cost_coefficient=F(0))
    return declared, feature_gram(labels, ((1, 0), (0, 1)), target, uncertainty)


def chance_order():
    nodes = [
        {
            "key": "root",
            "depth": 0,
            "actions": [
                action("safe", 0, F(1, 2), terminal=2),
                action(
                    "chance",
                    0,
                    F(1, 2),
                    successors=(("left", F(1, 2)), ("right", F(1, 2))),
                ),
            ],
        },
        {"key": "left", "depth": 1, "actions": [action("stop", 0, 1, terminal=0)]},
        {"key": "right", "depth": 1, "actions": [action("stop", 0, 1, terminal=1)]},
    ]
    declared, labels, target = model(
        nodes, 3, (F(1, 2), F(1, 2)), F(1, 8), cost_coefficient=F(0)
    )
    return declared, feature_gram(labels, ((1, 0), (0, 1), (F(1, 2), F(1, 2))), target)


def four_state(temperature=F(1, 8), feedback_target=False):
    nodes = []
    for depth in range(3):
        states = (0,) if depth == 0 else range(4)
        for state in states:
            key = f"t{depth}-state{state}"
            if depth == 2:
                actions = [action("stop", 0, 1, terminal=state)]
            else:
                actions = [action("stop", 0, F(1, 4), terminal=state)]
                actions += [
                    action(
                        "x",
                        1,
                        F(1, 4),
                        successors=((f"t{depth + 1}-state{state ^ 2}", 1),),
                    ),
                    action(
                        "y",
                        1,
                        F(1, 4),
                        successors=((f"t{depth + 1}-state{state ^ 1}", 1),),
                    ),
                    action(
                        "joint",
                        1,
                        F(1, 4),
                        successors=(
                            (f"t{depth + 1}-state0", F(1, 4)),
                            (f"t{depth + 1}-state3", F(3, 4)),
                        ),
                    ),
                ]
            nodes.append({"key": key, "depth": depth, "actions": actions})
    q = (
        (F(1, 10), F(0), F(0), F(9, 10))
        if feedback_target
        else (F(3, 8), F(1, 8), F(1, 8), F(3, 8))
    )
    declared, labels, target = model(nodes, 4, q, temperature)
    vectors = tuple(tuple(int(i == j) for j in range(4)) for i in range(4))
    return declared, feature_gram(labels, vectors, target)


def zero_chance():
    nodes = [
        {
            "key": "root",
            "depth": 0,
            "actions": [
                action("stop", 0, F(1, 2), terminal=0),
                action(
                    "content",
                    1,
                    F(1, 2),
                    successors=(("impossible", 0), ("certain", 1)),
                ),
            ],
        },
        {"key": "certain", "depth": 1, "actions": [action("stop", 0, 1, terminal=1)]},
        {
            "key": "impossible",
            "depth": 1,
            "actions": [action("stop", 0, 1, terminal=0)],
        },
    ]
    declared, labels, target = model(nodes, 2, (F(1, 4), F(3, 4)), F(1, 8))
    return declared, feature_gram(labels, ((1, 0), (0, 1)), target)


def history_key(word):
    return json.dumps([list(item) for item in word], separators=(",", ":"))


def full_history():
    names = ("shared", "image", "audio", "video", "text")
    content_codes = {name: index for index, name in enumerate(names)}
    reference = balanced_reference(6)
    words, frontier = [()], [()]
    for _ in range(3):
        frontier = [
            prefix + ((name, bit),)
            for prefix in frontier
            for name in names
            for bit in (0, 1)
        ]
        words.extend(frontier)
    nodes = []
    for word in words:
        depth = len(word)
        summary = sum(
            (index + 1) * bit + content_codes[name]
            for index, (name, bit) in enumerate(word)
        )
        terminal = (summary + 2 * depth) % 4
        actions = []
        if depth < 3:
            for index, name in enumerate(names):
                # Fixed rational synthetic kernels. Some branches have exact zero
                # probability but remain in all structural tables and certificates.
                numerator = (summary + index + depth) % 5
                p = F(numerator, 4)
                actions.append(
                    action(
                        name,
                        40 if name == "shared" else 25,
                        reference[index],
                        successors=(
                            (history_key(word + ((name, 0),)), 1 - p),
                            (history_key(word + ((name, 1),)), p),
                        ),
                    )
                )
            actions.append(action("stop", 55, reference[-1], terminal=terminal))
        else:
            actions.append(action("stop", 55, 1, terminal=terminal))
        nodes.append({"key": history_key(word), "depth": depth, "actions": actions})
    declared, labels, target = model(
        nodes,
        4,
        (F(1, 10), F(1, 5), F(3, 10), F(2, 5)),
        F(1, 8),
        initial_cost=10,
        cost_coefficient=F(1, 10000),
    )
    vectors = tuple(tuple(int(i == j) for j in range(4)) for i in range(4))
    return declared, feature_gram(labels, vectors, target)


def fixed_cases():
    return [
        ("binary_tau_1_8", *binary()),
        ("chance_inside_tau_1_8", *chance_order()),
        ("four_state_tau_1_8", *four_state(F(1, 8))),
        ("four_state_tau_1_64", *four_state(F(1, 64))),
        ("zero_chance_tau_1_8", *zero_chance()),
        ("full_history_1111_tau_1_8", *full_history()),
    ]


def enumerate_paths(model, policy):
    """Independent path expansion; no forward occupancy recurrence is reused."""
    rows = []

    def walk(key, probability, cost, events):
        node = model.by_key[key]
        for index, current in enumerate(node.actions):
            mass = probability * policy[key][index]
            new_cost = cost + current.cost
            prefix = events + ((key, current.name),)
            if current.terminal is not None:
                rows.append(
                    {
                        "events": prefix,
                        "terminal": current.terminal,
                        "probability": mass,
                        "cost": new_cost,
                    }
                )
            else:
                for child, chance in current.transitions:
                    walk(child, mass * chance, new_cost, prefix)

    walk(model.root, F(1), model.initial_cost, ())
    weights = tuple(
        sum(row["probability"] for row in rows if row["terminal"] == index)
        for index in range(len(model.terminals))
    )
    cost = sum(row["probability"] * row["cost"] for row in rows)
    return weights, cost, rows


def deterministic_policies(model):
    for choices in itertools.product(
        *(range(len(node.actions)) for node in model.nodes)
    ):
        yield {
            node.key: tuple(
                F(int(index == chosen)) for index in range(len(node.actions))
            )
            for node, chosen in zip(model.nodes, choices)
        }
