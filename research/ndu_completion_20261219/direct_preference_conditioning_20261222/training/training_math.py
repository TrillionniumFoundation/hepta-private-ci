"""Fixed finite-grid objective and explicit Adam; import only after admission."""
import hashlib
import math
import numpy as np
from qualification_records import CASES


SEEDS = (1103, 2207, 3301)
ARMS = ("preference_blind", "direct_preference")
PLAN = dict(seeds=list(SEEDS), arms=list(ARMS), steps=200, train_points=9, development_points=15,
            optimizer="explicit Adam", learning_rate=.002, beta1=.9, beta2=.999, epsilon=1e-8,
            weight_decay=0., gradient_clipping=False, early_stopping=False,
            objective="negative mean original affine internal J", delta=.12,
            formation_price=.04, fits=6, updates=1200, forward=11088, reverse=10800, body_steps=33264,
            order=["AB", "BA", "AB"], prior_model_reruns=0, whole_internal_seconds=1800)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(array):
    require(array.dtype == np.float64 and np.isfinite(array).all(), "finite binary64 digest")
    return dict(dtype=array.dtype.str, shape=list(array.shape), sha256=hashlib.sha256(array.tobytes()).hexdigest())


def initialize(model, seed):
    parameters = model.default_parameters()
    coordinate = 0
    for name in sorted(parameters):
        if name == "actor.preference":
            parameters[name][:] = 0.0
            continue
        for index in np.ndindex(parameters[name].shape):
            parameters[name][index] += .001*math.sin(seed*.001+coordinate+1)
            coordinate += 1
    require(coordinate == 131 and sum(a.size for a in parameters.values()) == 134, "fixed initial parameter count")
    return parameters


def grids():
    training = [(np.array(x, dtype=np.float64), u) for x, _ in CASES for u in (-.35, 0., .35)]
    offsets = ([.1, -.05, 0., 0., 0.], [0., .05, -.1, 0., 0.], [.05, -.05, .1, -.1, .05])
    development = [(np.array(x, dtype=np.float64)+offset, u)
                   for (x, _), offset in zip(CASES, offsets) for u in (-.7, -.35, 0., .35, .7)]
    require(len(training) == 9 and len(development) == 15, "fixed grids")
    return training, development


def evaluate(model, parameters, points, record, *, gradient, phase):
    rows, derivatives = [], []
    for index, (x, u0) in enumerate(points):
        trace = record.forward(model, parameters, x, u0, phase)
        reverse = record.reverse(model, trace, phase) if gradient else None
        value = float(trace.probability@trace.returns)
        row = dict(index=index, input=x.tolist(), u0=u0, internal_J=value,
                   external_G=float(trace.probability@trace.fixed_half_quality),
                   external_return=float(trace.probability@trace.fixed_half_returns),
                   probability=trace.probability.tolist(), outputs=trace.outputs.tolist(),
                   terminal_preference=[s[-1].preference for s in trace.states],
                   formation_controls=[[c.value for c in route] for route in trace.controls],
                   discounted_formation_cost=trace.discounted_formation_cost.tolist(),
                   discounted_physical_cost=trace.discounted_physical_cost.tolist(),
                   route_internal=trace.returns.tolist(), route_external=trace.fixed_half_returns.tolist(),
                   route_external_G=trace.fixed_half_quality.tolist())
        require(all(math.isfinite(row[k]) for k in ("internal_J", "external_G", "external_return")), "finite metrics")
        if gradient:
            require(reverse["value"] == value and set(reverse["parameters"]) == set(parameters), "full gradient/value")
            for name, p in parameters.items():
                g = reverse["parameters"][name]
                require(g.shape == p.shape and np.isfinite(g).all(), "finite complete parameter gradient: "+name)
            derivatives.append(reverse["parameters"])
        rows.append(row)
    means = {name: math.fsum(row[name] for row in rows)/len(rows)
             for name in ("internal_J", "external_G", "external_return")}
    if not gradient:
        return rows, means, None
    loss_gradient = {name: -np.stack([g[name] for g in derivatives]).sum(axis=0)/len(rows)
                     for name in sorted(parameters)}
    return rows, means, loss_gradient


class Adam:
    def __init__(self, parameters, arm):
        require(arm in ARMS, "declared training arm")
        self.names = tuple(name for name in sorted(parameters)
                           if arm != "preference_blind" or name != "actor.preference")
        self.first = {name: np.zeros_like(parameters[name]) for name in self.names}
        self.second = {name: np.zeros_like(parameters[name]) for name in self.names}
        self.steps = {name: 0 for name in self.names}
        self.arm = arm

    def update(self, parameters, gradient, step):
        require(all(value == step-1 for value in self.steps.values()), "all Adam clocks advance once")
        proposals = {}
        for name in self.names:
            g = gradient[name]
            first = .9*self.first[name]+(1-.9)*g
            second = .999*self.second[name]+(1-.999)*g*g
            value = parameters[name]-.002*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
            require(all(np.isfinite(a).all() for a in (g, first, second, value)), "finite Adam proposal")
            proposals[name] = (first, second, value)
        for name, (first, second, value) in proposals.items():
            parameters[name][...] = value
            self.first[name], self.second[name], self.steps[name] = first, second, step
        if self.arm == "preference_blind":
            require(not np.any(parameters["actor.preference"]), "blind preference parameter remains exactly zero")

    def state(self):
        return dict(first=self.first, second=self.second, steps=self.steps, active_names=self.names, arm=self.arm)


def paired(left, right):
    require(len(left) == len(right), "paired finite grid")
    rows = []
    for a, b in zip(left, right):
        require(a["index"] == b["index"] and a["input"] == b["input"] and a["u0"] == b["u0"], "same input/preference")
        rows.append(dict(index=a["index"], input=a["input"], u0=a["u0"],
                         **{name: a[name]-b[name] for name in ("internal_J", "external_G", "external_return")}))
    summary = {name: dict(mean=math.fsum(r[name] for r in rows)/len(rows),
                          positive=sum(r[name] > 0 for r in rows), negative=sum(r[name] < 0 for r in rows),
                          zero=sum(r[name] == 0 for r in rows))
               for name in ("internal_J", "external_G", "external_return")}
    return dict(rows=rows, summary=summary, direction="direct_preference minus preference_blind")
