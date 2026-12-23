"""Finite completion portfolio over the pinned fixed-H HCSN reference.

This is a scalar-output research fixture, not a natural-modality decoder.
The terminal entropic profile is explicit; local cell cost is not a meter.
"""
from dataclasses import dataclass
from types import MappingProxyType
import math
import numpy as np


def frozen(value):
    a = np.array(value, dtype=np.float64, copy=True)
    if not np.isfinite(a).all():
        raise ValueError("finite binary64 array required")
    a.setflags(write=False)
    return a


def risk_value(probability, returns, beta):
    """Value and exact-math cotangents for the bounded terminal CE profile."""
    p, r = frozen(probability), frozen(returns)
    if p.shape != (3,) or r.shape != (3,) or np.min(p) < 1e-12:
        raise ValueError("three positive-probability completed routes required")
    if (abs(float(p.sum())-1) > 1e-12 or not math.isfinite(beta)
            or not (beta == 0 or 1e-8 <= beta <= 5)):
        raise ValueError("normalized probability and beta in {0} union [1e-8,5] required")
    if np.max(np.abs(r)) > 10:
        raise ValueError("return outside this numerical profile")
    mean = float(p@r)
    if beta == 0:
        return mean, p, frozen(p*(r-mean))
    centered = -beta*(r-mean)
    excess = np.expm1(centered)
    average_excess = float(p@excess)
    denominator = 1+average_excess
    if not denominator > 0 or not math.isfinite(denominator):
        raise ArithmeticError("unresolved entropic normalizer")
    value = mean-math.log1p(average_excess)/beta
    tilted = p*np.exp(centered)/denominator
    logits_bar = -p*(excess-average_excess)/(beta*denominator)
    return value, frozen(tilted), frozen(logits_bar)


@dataclass(frozen=True)
class PortfolioForward:
    owner: object
    configuration: tuple
    parameters: object
    input: np.ndarray
    root: object
    continuations: tuple
    root_features: np.ndarray
    continuation_features: tuple
    probability: np.ndarray
    outputs: np.ndarray
    returns: np.ndarray
    output_partials: np.ndarray
    work: object


class DynamicPortfolio:
    """All three completed routes: joint, first-then-second, second-then-first.

    Budget is two modeled units. Singleton actions cost one; the joint action
    costs 1.5. The second action completes the missing output, with probability
    one and zero policy score. Every route returns both outputs. The next
    encoded input includes the already emitted scalar and the actual budget.
    """
    profile = "hepta.ndu.fixed-H.dynamic-completion.scalar-fixture.v1"

    def __init__(self, closed_loop):
        if closed_loop.n != 3 or closed_loop.input_size != 5:
            raise ValueError("three cells and five encoded inputs required")
        self.body = closed_loop
        self.feedback = frozen([[.12, -.04, .03, .02, -.01],
                                [-.03, .10, -.02, .04, .01]])
        self.action_embedding = frozen([[.08, -.02, .01, 0, 0],
                                        [-.01, .07, -.03, 0, 0]])
        self.budget_embedding = frozen([0, 0, 0, .03, -.02])
        self.targets = frozen([.2, -.15])
        self.costs = frozen([1.5, 2, 2])
        self.price = .05
        self.consistency = .2
        self.initial = tuple(c.state(s.boundary, .8*s.active,
                                     np.full(c.ages, .2/c.ages))
                             for c, s in zip(self.body.cells, self.body.initial))

    def configuration(self):
        return (self.profile, self.body.configuration(), self.price, self.consistency,
                tuple(self.feedback.ravel()), tuple(self.action_embedding.ravel()),
                tuple(self.budget_embedding), tuple(self.targets), tuple(self.costs))

    def default_parameters(self):
        p = {"body."+k: np.array(v, copy=True)
             for k, v in self.body.default_parameters().items()}
        p["actor.weight"] = .2*np.sin(.3+np.arange(18)).reshape(3, 6)
        p["actor.bias"] = np.array([.1, -.05, .03])
        p["readout.weight"] = .25*np.cos(.2+np.arange(12)).reshape(2, 6)
        p["readout.bias"] = np.array([.02, -.03])
        return p

    def parameters(self, supplied):
        template = self.default_parameters()
        if set(supplied) != set(template):
            raise ValueError("parameter names mismatch")
        p = {k: frozen(supplied[k]) for k in sorted(template)}
        if any(p[k].shape != template[k].shape for k in p):
            raise ValueError("parameter shapes mismatch")
        return MappingProxyType(p)

    def terminal(self, output):
        error = output-self.targets
        mismatch = output[0]-output[1]
        quality = 1-.5*float(error@error)-self.consistency*mismatch*mismatch
        derivative = -error-2*self.consistency*mismatch*np.array([1., -1.])
        return quality, derivative

    def forward(self, supplied, encoded_input):
        p, x = self.parameters(supplied), frozen(encoded_input)
        if x.shape != (5,):
            raise ValueError("five encoded inputs required")
        body_parameters = {k[5:]: v for k, v in p.items() if k.startswith("body.")}
        root = self.body.run(x[None, :], body_parameters, initial=self.initial)
        f = root.features[0].reshape(6)
        logits = p["actor.weight"]@f+p["actor.bias"]
        exp = np.exp(logits-float(np.max(logits)))
        probability = exp/exp.sum()
        if np.min(probability) < 1e-12:
            raise ValueError("route probability below numerical profile")
        emitted = p["readout.weight"]@f+p["readout.bias"]
        outputs = [emitted.copy()]
        continuations, continuation_features = [], []
        states = tuple(step.after for step in root.steps[0])
        for first in (0, 1):
            remaining_budget = 2-1
            next_input = (x+self.action_embedding[first]
                          +self.feedback[first]*emitted[first]
                          +remaining_budget*self.budget_embedding)
            sequence = self.body.run(next_input[None, :], body_parameters, initial=states)
            after = sequence.features[0].reshape(6)
            final_output = emitted.copy()
            missing = 1-first
            final_output[missing] = p["readout.weight"][missing]@after+p["readout.bias"][missing]
            outputs.append(final_output)
            continuations.append(sequence)
            continuation_features.append(frozen(after))
        terminal = [self.terminal(y) for y in outputs]
        returns = np.array([v[0] for v in terminal])-self.price*self.costs
        sequences = (root, *continuations)
        work = {k: sum(s.work[k] for s in sequences) for k in
                ("timesteps", "scalar_inverse_calls", "population_linear_solves", "controller_iterations")}
        work.update(completed_routes=3, distinct_body_steps=3, rollout_optimizer_updates=0,
                    modeled_costs=self.costs.tolist(), cost_unit="fixture action units, not wall time")
        return PortfolioForward(self, self.configuration(), p, x, root, tuple(continuations), frozen(f),
                                tuple(continuation_features), frozen(probability),
                                frozen(outputs), frozen(returns),
                                frozen([v[1] for v in terminal]), MappingProxyType(work))

    def reverse(self, trace, beta):
        if trace.owner is not self or trace.configuration != self.configuration():
            raise ValueError("trace belongs to a different portfolio instance or configuration")
        p = trace.parameters
        value, return_bar, logits_bar = risk_value(trace.probability, trace.returns, beta)
        g = {k: np.zeros_like(v) for k, v in p.items()}
        g["actor.weight"] = np.outer(logits_bar, trace.root_features)
        g["actor.bias"] = np.array(logits_bar, copy=True)
        root_bar = p["actor.weight"].T@logits_bar
        input_bar = np.zeros(5)
        terminal = [dict(boundary=0., active=np.zeros(c.bins), refractory=np.zeros(c.ages))
                    for c in self.body.cells]
        reverse_work = dict(population_adjoint_solves=0, controller_adjoint_solves=0)

        def add_body(result):
            for name, derivative in result["parameters"].items():
                g["body."+name] += derivative
            for name in reverse_work:
                reverse_work[name] += result["work"][name]

        def add_readout(modality, feature, cotangent):
            g["readout.weight"][modality] += cotangent*feature
            g["readout.bias"][modality] += cotangent
            return cotangent*p["readout.weight"][modality]

        joint = return_bar[0]*trace.output_partials[0]
        for modality in (0, 1):
            root_bar += add_readout(modality, trace.root_features, joint[modality])
        for first in (0, 1):
            leaf = first+1
            missing = 1-first
            partial = return_bar[leaf]*trace.output_partials[leaf]
            feature_bar = add_readout(missing, trace.continuation_features[first], partial[missing])
            result = self.body.vjp(trace.continuations[first],
                                   observations=feature_bar.reshape(1, 3, 2))
            add_body(result)
            next_input_bar = result["inputs"][0]
            input_bar += next_input_bar
            first_bar = partial[first]+float(next_input_bar@self.feedback[first])
            root_bar += add_readout(first, trace.root_features, first_bar)
            for total, seed in zip(terminal, result["initial"]):
                total["boundary"] += seed.boundary
                total["active"] += seed.active
                total["refractory"] += seed.refractory
        state_class = type(self.initial[0])
        terminal = tuple(state_class(q["boundary"], q["active"], q["refractory"]) for q in terminal)
        result = self.body.vjp(trace.root, observations=root_bar.reshape(1, 3, 2), terminal=terminal)
        add_body(result)
        input_bar += result["inputs"][0]
        if any(not np.isfinite(v).all() for v in [input_bar, *g.values()]):
            raise ArithmeticError("nonfinite complete portfolio gradient")
        return dict(value=value, parameters=g, encoded_input=input_bar,
                    initial_state=result["initial"], risk_tilt=return_bar,
                    logits_cotangent=logits_bar, work=reverse_work)
