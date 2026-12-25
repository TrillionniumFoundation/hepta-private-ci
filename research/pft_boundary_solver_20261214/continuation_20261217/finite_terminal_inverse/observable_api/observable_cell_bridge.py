"""Exact finite-state output bridge around the frozen terminal adapter.

A known many-to-one output map supplies only an observable constraint. This
adapter preserves the reference conditional law inside each output class.
It chooses an entropy projection; it never reconstructs historical weights.
Only exact int/Fraction probabilities and a single fixed initial state are
supported. This module makes no model calls and computes no parameter gradient.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

from finite_cell_bridge import TerminalBridge, UnreachableTerminalSupport, terminal_bridge


class UnreachableOutputSupport(UnreachableTerminalSupport):
    """Positive requested output mass has zero reference output probability."""


def _distribution(values, expected_size):
    try:
        values = tuple(values)
    except TypeError as error:
        raise ValueError("probabilities must be a finite iterable") from error
    if len(values) != expected_size or not values:
        raise ValueError("distribution dimension mismatch")
    if any(type(value) is not int and not isinstance(value, Fraction)
           for value in values):
        raise ValueError("exact int/Fraction probabilities required; floats/bools rejected")
    result = tuple(Fraction(value) for value in values)
    if any(value < 0 for value in result) or sum(result, Fraction(0)) != 1:
        raise ValueError("probabilities must be nonnegative and sum exactly to one")
    return result


def _output_masses(state_masses, labels, output_count):
    return tuple(sum((mass for mass, label in zip(state_masses, labels)
                      if label == output), Fraction(0))
                 for output in range(output_count))


@dataclass(frozen=True)
class ObservableBridge:
    terminal_bridge: TerminalBridge
    state_output_labels: tuple
    target_output_distribution: tuple
    reference_output_distribution: tuple
    output_likelihood_ratio: tuple
    output_kl_terms: tuple

    @property
    def surviving_parameter_state_support(self):
        return tuple(state for state, mass
                     in enumerate(self.terminal_bridge.target_distribution) if mass > 0)

    def as_dict(self):
        terminal = self.terminal_bridge.as_dict()
        inputs = {
            "reference_kernels": terminal["input"]["reference_kernels"],
            "initial_state": self.terminal_bridge.initial_state,
            "state_output_labels": list(self.state_output_labels),
            "target_output_distribution": [str(x) for x in self.target_output_distribution],
            "coordinate_contract": self.terminal_bridge.coordinate_contract,
        }
        encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")
        support = self.surviving_parameter_state_support
        return {
            "schema": "hepta.finite-cell-observable-bridge.exact-reference.v1",
            "input": inputs,
            "input_sha256": hashlib.sha256(encoded).hexdigest(),
            "state_count": len(self.state_output_labels),
            "output_count": len(self.target_output_distribution),
            "reference_output_distribution": [str(x) for x in self.reference_output_distribution],
            "output_likelihood_ratio": [str(x) for x in self.output_likelihood_ratio],
            "attained_output_distribution": [
                str(x) for x in _output_masses(self.terminal_bridge.controlled_marginals[-1],
                                               self.state_output_labels,
                                               len(self.target_output_distribution))],
            "lifted_parameter_terminal_distribution": [
                str(x) for x in self.terminal_bridge.target_distribution],
            "surviving_parameter_state_support": list(support),
            "multiple_parameter_states_survive": len(support) > 1,
            "output_kl_exact_logarithmic_terms": [
                {"output_index": output, "weight": str(weight), "log_ratio": str(ratio)}
                for output, weight, ratio in self.output_kl_terms],
            "output_support_gate_passed": True,
            "output_and_path_KL_equal_exactly": True,
            "reference_conditionals_within_target_outputs_preserved": True,
            "reference_impossible_zero_output_ratio_convention": "0",
            "fixed_initial_state": True,
            "reference_dynamics_already_known": True,
            "output_mapping_already_known": True,
            "target_is_requested_output_distribution": True,
            "historical_model_weights_recovered": False,
            "source_authentication_established": False,
            "parameter_gradient_computed": False,
            "model_calls": 0,
            "native_hia_execution": False,
            "physical_decentralized_training_measured": False,
            "llm_quality_or_training_speedup_measured": False,
            "terminal_bridge": terminal,
        }


def observable_bridge(reference_kernels, initial_state, state_output_labels,
                      target_output_distribution, coordinate_contract):
    """Lift an output law and call the frozen finite terminal bridge.

    For state i with output y, the canonical lifted target is
    mu[i] = r_T[i] * nu[y] / p[y], where p is the reference output law.
    Labels are nonnegative Python integer indices, with bools rejected.
    The output dimension is max(labels)+1; unused indices are permitted
    only with zero target mass. Input snapshots retain the full map and law.
    """
    if not isinstance(coordinate_contract, str) or not coordinate_contract.strip():
        raise ValueError("coordinate contract is required")
    try:
        labels = tuple(state_output_labels)
    except TypeError as error:
        raise ValueError("state output labels must be a finite iterable") from error
    if not labels or any(type(label) is not int or label < 0 for label in labels):
        raise ValueError("state output labels must be nonnegative integer indices; bools rejected")
    n = len(labels)
    m = max(labels) + 1
    if type(initial_state) is not int or not 0 <= initial_state < n:
        raise ValueError("a single valid integer initial state is required")
    target = _distribution(target_output_distribution, m)
    try:
        kernels = tuple(tuple(_distribution(row, n) for row in kernel)
                        for kernel in reference_kernels)
    except TypeError as error:
        raise ValueError("reference kernels must be finite matrices") from error
    if any(len(kernel) != n for kernel in kernels):
        raise ValueError("reference kernels must be square in the stated state space")
    r = tuple(Fraction(state == initial_state) for state in range(n))
    for kernel in kernels:
        r = tuple(sum((r[i] * kernel[i][j] for i in range(n)), Fraction(0))
                  for j in range(n))
    p = _output_masses(r, labels, m)
    if any(nu > 0 and probability == 0 for nu, probability in zip(target, p)):
        raise UnreachableOutputSupport("positive target mass outside reference output support")
    ratios = tuple(nu / probability if probability else Fraction(0)
                   for nu, probability in zip(target, p))
    lifted = tuple(mass * ratios[label] for mass, label in zip(r, labels))
    bridge = terminal_bridge(kernels, initial_state, lifted,
                             coordinate_contract=coordinate_contract)
    if bridge.reference_marginals[-1] != r:
        raise ArithmeticError("reference terminal distribution disagrees with frozen adapter")
    if _output_masses(bridge.controlled_marginals[-1], labels, m) != target:
        raise ArithmeticError("requested output distribution not attained exactly")
    # Group the frozen terminal/path KL terms by the actual output map.
    # Positive lifted masses share exactly nu[y]/p[y] inside output y.
    for state, (reference_mass, mass) in enumerate(zip(r, lifted)):
        if mass and mass / reference_mass != ratios[labels[state]]:
            raise ArithmeticError("within-output likelihood ratio differs")
    terms = tuple((output, target[output], ratios[output])
                  for output in range(m) if target[output])
    return ObservableBridge(bridge, labels, target, p, ratios, terms)

