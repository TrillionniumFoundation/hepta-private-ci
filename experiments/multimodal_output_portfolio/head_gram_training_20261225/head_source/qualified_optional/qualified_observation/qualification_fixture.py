"""One fixed synthetic two-context fixture; no datasets or fitted weights."""
import numpy as np
from observation_contracts import FrozenChannel, FrozenPrior, MISSING, ScoreSupport, SHAPES


def fixture():
    body = .1*np.sin(np.arange(76, dtype=float))
    body[:20] = 1.1*np.sin(np.arange(20)*.73+.2)
    body[28:44] = .2+.1*np.sin(np.arange(16))
    body[44:52] = .25*np.cos(np.arange(8))
    body[52:68] = .35*np.sin(np.arange(16)*.7)
    body[68:76] = np.linspace(-.7, .5, 8)
    p = {"body": body, "adapter": .09*np.sin(np.arange(48).reshape(8, 6)*.41),
         "encoder_w": .17*np.sin(np.arange(320).reshape(64, 5)*.17),
         "encoder_b": np.linspace(-.12, .15, 5), "driver_raw": .15*np.cos(np.arange(5)*.51),
         "belief_driver": np.array([[.55, -.25, .45, -.30, .20],
                                   [-.35, .50, -.20, .35, -.45], [.15, -.40, .30, .60, -.25]]),
         "head_w": .4*np.sin(np.arange(336).reshape(8, 42)*.37),
         "head_b": .1*np.cos(np.arange(42)*.13)}
    observed = .5+.16*np.sin(np.arange(128).reshape(2, 64)*.23)
    mean = np.full(64, .48)
    observed[:, MISSING], mean[MISSING] = 0., 0.
    prior_weight = .08*np.sin(np.arange(192).reshape(64, 3)*.29)
    prior_weight[MISSING] = 0
    prior = FrozenPrior(prior_weight, np.array([-.2, .1, .3]))
    channel_weight = .3*np.sin(np.arange(45).reshape(15, 3)*.41+.2)
    channel = FrozenChannel(channel_weight, np.array([-.45, .2, .65]))
    support = ScoreSupport((1, 4, 7), .5+.23*np.cos(np.arange(96).reshape(3, 32)*.19))
    return p, observed, mean, prior, channel, support


def directions(p, observed):
    """Eight disjoint parameter directions and one legal visible-input direction."""
    result = []
    for index, (name, shape) in enumerate(SHAPES.items()):
        vector = np.cos(np.arange(np.prod(shape)).reshape(shape)*.37+.13*index)
        vector /= np.linalg.norm(vector)
        result.append((name, {key: vector.copy() if key == name else np.zeros_like(value)
                              for key, value in p.items()}, np.zeros_like(observed)))
    visible = np.cos(np.arange(observed.size).reshape(observed.shape)*.31+.2)
    visible[:, MISSING] = 0
    visible /= np.linalg.norm(visible)
    result.append(("observed", {key: np.zeros_like(value) for key, value in p.items()}, visible))
    return result


def pairing(gradient, observed_gradient, direction):
    _, parameter_direction, input_direction = direction
    return float(sum(np.sum(gradient[key]*parameter_direction[key]) for key in gradient)
                 +np.sum(observed_gradient*input_direction))
