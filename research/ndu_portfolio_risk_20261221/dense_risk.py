"""Full-tree comparator with the same sequential categorical draw order."""

import copy
import math

import torch

from torch_objective import log_mass


def draw(probability, generator):
    return torch.multinomial(probability.detach(), 1, replacement=True, generator=generator).squeeze(-1)


def dense_leaf(tree, actions, generator):
    root, after_text, after_image = actions
    rows = torch.arange(len(root))
    initial = draw(tree["p0"], generator)
    first = draw(root[rows, initial], generator)
    refined = initial.clone()
    text_rows = rows[first == 1]
    if len(text_rows):
        refined[text_rows] = draw(tree["pt"][text_rows, initial[text_rows]], generator)
    second = torch.full_like(first, -1)
    active = rows[first != 0]
    if len(active):
        choices = torch.where((first[active] == 1)[:, None],
                              after_text[active, initial[active], refined[active]],
                              after_image[active, initial[active]])
        second[active] = draw(choices, generator)
    late_text = rows[(first == 2) & (second == 1)]
    if len(late_text):
        refined[late_text] = draw(tree["pit"][late_text, initial[late_text]], generator)
    route = torch.zeros_like(first)
    route[first == 1] = 1
    route[(first == 1) & (second == 2)] = 2
    route[first == 2] = 3
    route[late_text] = 4
    offsets = torch.tensor((0, 10, 110, 210, 220), dtype=torch.int64)
    has_text = (route == 1) | (route == 2) | (route == 4)
    leaf = offsets[route] + torch.where(has_text, initial * 10 + refined, initial)
    return leaf, route


def dense_batch(model, inputs, target, label, samples, generator):
    if type(samples) is not int or samples < 1:
        raise ValueError("Positive integer sample count required")
    calls = []
    original = model.linear

    def counted_linear(name, value):
        rows = math.prod(value.shape[:-1])
        weight = model.theta[(name + ".weight").replace(".", "__")]
        output = original(name, value)
        calls.append(dict(layer=name, rows=rows, input_width=value.shape[-1],
                          output_width=weight.shape[0], macs=rows * value.shape[-1] * weight.shape[0]))
        return output

    instrumented = copy.copy(model)
    instrumented.linear = counted_linear
    tree = instrumented.tree(inputs)
    actions = model.action_probabilities(tree)
    for probability in (tree["p0"], tree["pt"], tree["pit"]):
        if (not bool(torch.isfinite(probability).all()) or not bool((probability > 0).all())
                or not bool(((probability.sum(-1) - 1).abs() <= 2e-13).all())):
            raise ValueError("Invalid dense text probability or legal softmax underflow")
    for probability, allowed in zip(actions, ((0, 1, 2), (0, 2), (0, 1))):
        if (not bool(torch.isfinite(probability).all()) or not bool((probability[..., list(allowed)] > 0).all())
                or not bool(((probability.sum(-1) - 1).abs() <= 2e-13).all())):
            raise ValueError("Invalid dense actor probability or legal softmax underflow")
    for name in ("x0", "xt", "xi"):
        rows = math.prod(tree[name].shape[:-1])
        calls.append(dict(layer="linear_actor_" + name, rows=rows,
                          input_width=96, output_width=3, macs=rows * 96 * 3))
    mass = model.terminal_mass(tree, actions)
    if not bool((mass > 0).all()) or not bool(torch.isfinite(mass).all()):
        raise ValueError("Invalid dense full-path probability or underflow")
    reward = model.flat_rewards(tree, target, label) - 5e-6 * model.costs
    samples_and_routes = [dense_leaf(tree, actions, generator) for _ in range(samples)]
    leaves = torch.stack([item[0] for item in samples_and_routes], -1)
    return dict(reward=reward.gather(-1, leaves), log_probability=log_mass(mass).gather(-1, leaves),
                leaf=leaves, route=torch.stack([item[1] for item in samples_and_routes], -1),
                inference_macs=model.costs.to(torch.int64)[leaves],
                forward_macs=sum(call["macs"] for call in calls), calls=calls, full_tree_calls=1)
