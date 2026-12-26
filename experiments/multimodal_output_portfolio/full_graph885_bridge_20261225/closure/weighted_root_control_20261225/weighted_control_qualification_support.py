"""Public synthetic fixture and independently assembled executed-path law."""
import math
import numpy as np
import weighted_control_core as core
from weighted_control_dependencies import target_law
from weighted_visible_kernel import FrozenVisibleKernel


def fixture():
    p = {name: np.zeros(shape) for name, shape in core.SHAPES.items()}
    body = .1*np.sin(np.arange(76))
    body[:20] = 1.1*np.sin(np.arange(20)*.73+.2)
    body[28:44] = .2+.1*np.sin(np.arange(16))
    body[44:52] = .25*np.cos(np.arange(8))
    body[52:68] = .35*np.sin(np.arange(16)*.7)
    body[68:76] = np.linspace(-.7, .5, 8)
    p["body"] = body
    p["adapter"] = .09*np.sin(np.arange(48).reshape(8, 6)*.41)
    p["encoder_w"] = .17*np.sin(np.arange(320).reshape(64, 5)*.17)
    p["encoder_b"] = np.linspace(-.12, .15, 5)
    p["driver_raw"] = .15*np.cos(np.arange(10).reshape(2, 5)*.51)
    p["actor_w"] = .32*np.cos(np.arange(45).reshape(15, 3)*.31-.4)
    p["actor_b"] = np.array([.1, -.1, .2])
    p["head_w"] = .4*np.sin(np.arange(336).reshape(8, 42)*.37)
    p["head_b"] = .1*np.cos(np.arange(42)*.13)
    observed = .5+.16*np.sin(np.arange(128).reshape(2, 64)*.23)
    mean = np.full(64, .48)
    observed[:, core.MISSING], mean[core.MISSING] = 0., 0.
    weight = .08*np.sin(np.arange(192).reshape(64, 3)*.29)
    weight[core.MISSING] = 0.
    provider = target_law.FrozenAffineLawMap(weight, np.array([-.2, .1, .3]),
        np.array([1, 4, 7]), .5+.23*np.cos(np.arange(96).reshape(3, 32)*.19))
    signal = FrozenVisibleKernel(.27*np.sin(np.arange(30).reshape(15, 2)*.23),
                                 np.array([-.18, .24]))
    return p, observed, mean, signal, provider


def path_law(tree, objective):
    records = []
    for context in range(len(tree.observed)):
        for path, node in tree.nodes.items():
            log_mass = float(node.log_reach[context]+node.log_policy[context, 0])
            gross = float(objective.leaves[path].value[context])
            units = core.work(len(path))
            records.append({"context": context, "path": path, "depth": len(path),
                "log_mass": log_mass, "mass": math.exp(log_mass), "work_units": units,
                "cost": core.PRICE*units, "original_terminal_ce": gross,
                "external_net_terminal_ce": gross-core.PRICE*units})
    return records


def external_net_ce(records):
    """Independent stdlib path integral, never uses a recursive adjoint credit."""
    contexts = sorted({row["context"] for row in records})
    if contexts != list(range(len(contexts))) or not contexts:
        raise ValueError("a nonempty complete fixed context cohort is required")
    for context in contexts:
        rows = [row for row in records if row["context"] == context]
        if len(rows) != 21 or abs(math.fsum(row["mass"] for row in rows)-1) > 2e-13:
            raise ValueError("the actual 21-path law is incomplete")
        if any(row["work_units"] != 4+18*row["depth"]
               or row["cost"] != .0005*row["work_units"] for row in rows):
            raise ValueError("executed-path costs differ from the cap40 contract")
    scores = [row["log_mass"]-4*row["external_net_terminal_ce"] for row in records]
    maximum = max(scores)
    return -(maximum+math.log(math.fsum(math.exp(s-maximum) for s in scores)/len(contexts)))/4


def retain_model(arrays, prefix, parameters, tree, objective):
    for name, value in parameters.items():
        arrays[prefix+"_parameter_"+name] = value.copy()
    for index, (path, node) in enumerate(tree.nodes.items()):
        name = prefix+"_node_"+str(index)
        for key, value in (("state", node.state.flat()), ("outputs", node.outputs),
                ("policy", node.policy), ("log_reach", node.log_reach),
                ("terminal_ce", objective.leaves[path].value),
                ("recursive_value", objective.values[path]),
                ("action_values", objective.action_values[path])):
            arrays[name+"_"+key] = value.copy()
