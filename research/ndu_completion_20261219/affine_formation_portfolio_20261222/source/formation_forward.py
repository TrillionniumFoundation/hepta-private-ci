"""Three completed routes with forward preference formation and an affine value.

This scalar research kernel evaluates a full finite law; it is not a sampler,
an optimizer, a natural-modality decoder or a measured resource-cost model.
"""
from dataclasses import dataclass
from types import MappingProxyType
import math
import numpy as np
from dynamic_portfolio import DynamicPortfolio, frozen
from formation_math import CompletionState, form_control, integral_discount, terminal_fields
from formation_reverse import reverse_affine


@dataclass(frozen=True)
class FormationForward:
    owner: object
    configuration: tuple
    parameters: object
    input: np.ndarray
    initial_preference: float
    initial_state: CompletionState
    root: object
    continuations: tuple
    root_features: np.ndarray
    continuation_features: tuple
    probability: np.ndarray
    controls: tuple
    states: tuple
    outputs: np.ndarray
    terminal_values: np.ndarray
    output_partials: np.ndarray
    preference_partials: np.ndarray
    fixed_half_quality: np.ndarray
    component_quality: np.ndarray
    preference_weights: np.ndarray
    physical_rates: np.ndarray
    formation_rates: np.ndarray
    discounted_physical_cost: np.ndarray
    discounted_formation_cost: np.ndarray
    returns: np.ndarray
    fixed_half_returns: np.ndarray
    work: object


class AffineFormationPortfolio(DynamicPortfolio):
    """Two unit task intervals; committing gates all later state and flow.

The inherited price times action units is now explicitly a constant utility
cost rate over each active unit interval. Formation has rate lambda*nu^2/2.
These declared rates recover the old undiscounted total when delta is zero;
they are not the HCSN solver's cost variable or an actual hardware meter.
"""
    profile = "hepta.ndu.fixed-H.affine-formation.scalar-fixture.v1"
    maximum = .4
    reversion = .35
    formation_price = .04
    horizon = 2

    def __init__(self, closed_loop, *, delta=.12, formation_enabled=True):
        if type(formation_enabled) is not bool or isinstance(delta, bool):
            raise ValueError("boolean formation flag and numeric discount required")
        super().__init__(closed_loop)
        self.delta = float(delta)
        self.interval_discount = integral_discount(self.delta)
        self.one_discount = math.exp(-self.delta)
        self.terminal_discount = math.exp(-2*self.delta)
        self.decay = math.exp(-self.reversion)
        self.gain = integral_discount(self.reversion)
        self.formation_enabled = formation_enabled
        self.preference_embedding = frozen([.05, -.03, .02, .01, -.015])

    def configuration(self):
        initial = tuple((s.boundary, tuple(s.active), tuple(s.refractory)) for s in self.initial)
        return (super().configuration(), self.delta, self.formation_enabled,
                self.maximum, self.reversion, self.formation_price, self.horizon,
                self.interval_discount, self.one_discount, self.terminal_discount,
                self.decay, self.gain, tuple(self.preference_embedding), initial)

    def default_parameters(self):
        p = super().default_parameters()
        if sum(a.size for a in p.values()) != 107:
            raise ValueError("this profile binds the original 107 scalar parameters")
        p["formation.weight"] = .08*np.sin(.17+np.arange(24)).reshape(3, 8)
        return p

    def control(self, p, row, feature, preference):
        return form_control(p["formation.weight"], row, feature, preference,
                            enabled=self.formation_enabled, maximum=self.maximum,
                            decay=self.decay, gain=self.gain)

    def forward(self, supplied, encoded_input, *, u0=0.0):
        p, x = self.parameters(supplied), frozen(encoded_input)
        if x.shape != (5,) or isinstance(u0, bool) or not math.isfinite(u0):
            raise ValueError("five finite inputs and finite scalar inherited u0 required")
        u0 = float(u0)
        body_parameters = {k[5:]: v for k, v in p.items() if k.startswith("body.")}
        root = self.body.run(x[None, :], body_parameters, initial=self.initial)
        f = frozen(root.features[0].reshape(6))
        logits = p["actor.weight"]@f+p["actor.bias"]
        if not np.isfinite(logits).all():
            raise ArithmeticError("nonfinite root actor logits")
        exp = np.exp(logits-float(np.max(logits)))
        probability = exp/exp.sum()
        if not np.isfinite(probability).all() or np.min(probability) < 1e-12:
            raise ValueError("route probability below the inherited numerical profile")
        emitted = frozen(p["readout.weight"]@f+p["readout.bias"])
        physical_state = tuple(step.after for step in root.steps[0])
        start = CompletionState(0, u0, frozen([0., 0.]), (False, False), False, self.initial)
        root_controls = tuple(self.control(p, row, f, u0) for row in (0, 1, 2))
        joint = CompletionState(1, root_controls[0].preference_after, emitted,
                                (True, True), True, physical_state)
        route_states = [(joint, joint.absorb_to_horizon())]
        controls = [(root_controls[0],)]
        continuations, after_features = [], []
        for first in (0, 1):
            missing, first_control = 1-first, root_controls[first+1]
            u1 = first_control.preference_after
            visible = frozen([emitted[i] if i == first else 0.0 for i in (0, 1)])
            middle = CompletionState(1, u1, visible, (first == 0, first == 1),
                                     False, physical_state)
            # Only this explicit public feedback carries u1 into the next body.
            next_input = (x+self.action_embedding[first]
                          +self.feedback[first]*emitted[first]+self.budget_embedding
                          +self.preference_embedding*u1)
            sequence = self.body.run(next_input[None, :], body_parameters, initial=physical_state)
            after = frozen(sequence.features[0].reshape(6))
            second = self.control(p, missing+1, after, u1)
            final_output = np.array(visible, copy=True)
            final_output[missing] = p["readout.weight"][missing]@after+p["readout.bias"][missing]
            completed = CompletionState(2, second.preference_after, frozen(final_output),
                                        (True, True), True,
                                        tuple(step.after for step in sequence.steps[0]))
            route_states.append((middle, completed))
            controls.append((first_control, second))
            continuations.append(sequence)
            after_features.append(after)
        outputs = frozen([states[-1].outputs for states in route_states])
        terms = [terminal_fields(y, states[-1].preference, self.targets, self.consistency)
                 for y, states in zip(outputs, route_states)]
        physical_rates = frozen(self.price*np.array([[1.5, 0.], [1., 1.], [1., 1.]]))
        formation_rates = frozen([[self.formation_price*c.value*c.value/2 for c in route]
                                  +[0.]*(2-len(route)) for route in controls])
        weights = np.array([self.interval_discount, self.one_discount*self.interval_discount])
        physical_cost = frozen(physical_rates@weights)
        formation_cost = frozen(formation_rates@weights)
        terminal_values = frozen([t[0] for t in terms])
        external_quality = frozen([t[3] for t in terms])
        returns = frozen(self.terminal_discount*terminal_values-physical_cost-formation_cost)
        external_returns = frozen(self.terminal_discount*external_quality-physical_cost-formation_cost)
        sequences = (root, *continuations)
        work = {k: sum(s.work[k] for s in sequences) for k in
                ("timesteps", "scalar_inverse_calls", "population_linear_solves", "controller_iterations")}
        work.update(completed_routes=3, distinct_body_steps=3, root_actor_calls=1,
                    formation_decisions=5 if self.formation_enabled else 0,
                    modeled_route_body_steps=(1, 2, 2), modeled_active_intervals=(1, 2, 2),
                    terminal_clock=(2, 2, 2), committed_after=(1, 2, 2),
                    hcsn_internal_dt=self.body.dt, optimizer_updates=0,
                    clock_unit="outer declared task unit; not measured seconds",
                    cost_unit="declared utility rates; no hardware cost measurement")
        return FormationForward(self, self.configuration(), p, x, u0, start, root,
                                tuple(continuations), f, tuple(after_features), frozen(probability),
                                tuple(controls), tuple(route_states), outputs, terminal_values,
                                frozen([t[1] for t in terms]), frozen([t[2] for t in terms]),
                                external_quality, frozen([t[4] for t in terms]), frozen([t[5] for t in terms]),
                                physical_rates, formation_rates, physical_cost, formation_cost,
                                returns, external_returns, MappingProxyType(work))

    def reverse(self, trace):
        return reverse_affine(self, trace)
