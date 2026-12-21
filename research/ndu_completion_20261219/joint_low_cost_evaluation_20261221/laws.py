"""Target-blind full terminal distributions with compact, exact image indexing."""
import numpy as np

from eval_common import PLAN, require


def static_tree(generator, inputs, reference):
    h = np.tanh(generator.mlp("encoder", np.asarray(inputs, dtype=np.float64)))
    tl, il = generator.linear("text_head", h), generator.linear("image_head", h)
    n = len(inputs)
    token0 = np.broadcast_to(np.arange(10), (n, 10))
    image0 = np.broadcast_to(reference.sigmoid(il)[:, None, :], (n, 10, 64))
    context = generator.context(h, token0, image0)
    return dict(p0=reference.softmax(tl), pt=reference.softmax(tl[:, None, :] + generator.mlp("text_refiner", context)),
                image0=image0, token0=token0, token1=np.broadcast_to(np.arange(10), (n, 10, 10)))


def complete_law(generator, actor, inputs, static, reference, linear):
    tree = static_tree(generator, inputs, reference) if static else generator.tree(inputs)
    n = len(inputs)
    packed = dict(image0=tree["image0"][:, 0, :].copy(), p0=tree["p0"], pt=tree["pt"])
    require(np.array_equal(tree["image0"], np.broadcast_to(packed["image0"][:, None, :], (n, 10, 64))),
            "Initial image factorization differs")
    coordinate = dict(max_probability_error=0.0, greedy_action_differences=0, nodes=0)
    if static:
        packed["mass_fixed"] = (tree["p0"][..., None] * tree["pt"]).reshape(n, 100)
        packed["route_macs"] = np.full(100, 8992, dtype=np.int64)
    else:
        features = linear.visible_features(tree, "confidence")
        actions = linear.action_probabilities(features, (actor["weight"], actor["bias"]))
        greedy = [np.eye(3)[p.argmax(-1)] for p in actions]
        for name, x, p, legal in zip(("a0", "at", "ai"), features, actions, ([1, 1, 1], [1, 0, 1], [1, 1, 0])):
            scores = ((x - actor["mean"]) / actor["scale"]) @ actor["standard_weight"] + actor["standard_bias"]
            require(np.isfinite(scores).all(), "Nonfinite standardized logits")
            scores[..., np.logical_not(legal)] = -np.inf
            standard = reference.softmax(scores)
            error = float(np.max(np.abs(standard - p)))
            require(error <= PLAN["probability_atol"], "Raw-coordinate probability conversion differs")
            coordinate["max_probability_error"] = max(coordinate["max_probability_error"], error)
            coordinate["greedy_action_differences"] += int(np.count_nonzero(standard.argmax(-1) != p.argmax(-1)))
            coordinate["nodes"] += int(np.prod(p.shape[:-1]))
            packed[name] = p
        packed.update(mass_stochastic=linear.terminal_mass(tree, actions), mass_greedy=linear.terminal_mass(tree, greedy),
                      image_i=tree["image_i"], image_ti=tree["image_ti"][:, 0, :, :].copy(), pit=tree["pit"],
                      route_macs=linear.route_macs(288).astype(np.int64))
        require(np.array_equal(tree["image_ti"], np.broadcast_to(packed["image_ti"][:, None, :, :], (n, 10, 10, 64))),
                "TI image factorization differs")
    for name, values in packed.items():
        require(np.isfinite(values).all(), "Nonfinite full-law output: " + name)
        if name.startswith("mass_"):
            require((values >= 0).all() and np.max(np.abs(values.sum(-1) - 1)) <= PLAN["mass_atol"],
                    "Full terminal law is not normalized")
        if name.startswith("image"):
            require(((values >= 0) & (values <= 1)).all(), "Generated image range differs")
    return packed, tree, coordinate
