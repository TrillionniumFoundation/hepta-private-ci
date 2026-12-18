"""Exact finite-state terminal bridge for a fixed, known initial state.

Constructs the minimum-relative-entropy path law for known reference kernels.
This finite Doob/Schrodinger construction does not recover historical model
weights. The backward pass propagates probabilities, not parameter gradients.
"""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json


class UnreachableTerminalSupport(ValueError):
    """Target mass is assigned to a reference-impossible event."""


def _fraction(value):
    if type(value) is int or isinstance(value, Fraction):
        return Fraction(value)
    raise ValueError("exact int/Fraction probabilities required; floats/bools rejected")


def _distribution(values, size=None):
    result = tuple(_fraction(x) for x in values)
    if not result or (size is not None and len(result) != size):
        raise ValueError("distribution dimension mismatch")
    if any(x < 0 for x in result) or sum(result) != 1:
        raise ValueError("probabilities must be nonnegative and sum exactly to one")
    return result


def _forward(distribution, kernel):
    n = len(distribution)
    return tuple(sum((distribution[i]*kernel[i][j] for i in range(n)),
                     Fraction(0)) for j in range(n))


def _decimal_kl(terms, precision=80):
    """Display calculation only; exact logarithmic terms are also retained."""
    with localcontext() as context:
        context.prec = precision
        result = Decimal(0)
        for weight, ratio in terms:
            w = Decimal(weight.numerator)/Decimal(weight.denominator)
            z = Decimal(ratio.numerator)/Decimal(ratio.denominator)
            result += w*z.ln()
        return str(+result)


@dataclass(frozen=True)
class TerminalBridge:
    reference_kernels: tuple
    controlled_kernels: tuple
    initial_state: int
    target_distribution: tuple
    reference_marginals: tuple
    controlled_marginals: tuple
    backward_messages: tuple
    terminal_likelihood_ratio: tuple
    kl_terms: tuple
    coordinate_contract: str

    def as_dict(self):
        vector = lambda row: [str(x) for x in row]
        matrix = lambda rows: [vector(row) for row in rows]
        inputs = {
            "reference_kernels": [matrix(k) for k in self.reference_kernels],
            "initial_state": self.initial_state,
            "target_distribution": vector(self.target_distribution),
            "coordinate_contract": self.coordinate_contract,
        }
        fingerprint = hashlib.sha256(json.dumps(
            inputs, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode()).hexdigest()
        identified = [[bool(q > 0) for q in row]
                      for row in self.controlled_marginals[:-1]]
        terminal_potential = []
        for reference_mass, ratio in zip(self.reference_marginals[-1],
                                          self.terminal_likelihood_ratio):
            if reference_mass == 0:
                terminal_potential.append({"status": "unidentified_reference_impossible",
                                           "canonical_likelihood_ratio": "0"})
            elif ratio == 0:
                terminal_potential.append({"status": "positive_infinity_cost",
                                           "likelihood_ratio": "0"})
            else:
                terminal_potential.append({"status": "finite",
                                           "cost": "-log("+str(ratio)+")",
                                           "likelihood_ratio": str(ratio)})
        return {
            "schema": "hepta.finite-cell-terminal-bridge.exact-reference.v1",
            "input": inputs, "input_sha256": fingerprint,
            "status": "exact_terminal_distribution_verified",
            "controlled_kernels": [matrix(k) for k in self.controlled_kernels],
            "reference_marginals": matrix(self.reference_marginals),
            "controlled_marginals": matrix(self.controlled_marginals),
            "backward_messages": matrix(self.backward_messages),
            "terminal_likelihood_ratio": vector(self.terminal_likelihood_ratio),
            "terminal_cost_potential": terminal_potential,
            "kl_exact_logarithmic_terms": [
                {"weight": str(w), "log_ratio": str(r)} for w, r in self.kl_terms],
            "kl_decimal_display": _decimal_kl(self.kl_terms),
            "kl_decimal_is_interval_bound": False,
            "path_law_unique_on_reference_support": True,
            "transition_rows_identified_by_path_law": identified,
            "complete_transition_kernel_unique": all(all(row) for row in identified),
            "zero_message_row_convention": "retain original reference row",
            "fixed_initial_state": True,
            "arbitrary_fixed_initial_distribution_supported": False,
            "all_probabilities_exact_Fraction": True,
            "parameter_gradient_computed": False,
            "reference_dynamics_already_known": True,
            "target_is_requested_distribution_not_recovered_training_history": True,
            "source_authentication_established": False,
            "native_hia_execution": False,
            "llm_quality_or_training_speedup_measured": False,
        }


def terminal_bridge(reference_kernels, initial_state, target_distribution, *,
                    coordinate_contract):
    """Solve a terminal marginal constraint with one backward probability pass.

    A single fixed initial state is essential. A fixed mixed initial law and
    an independently prescribed terminal law generally require two factors.
    """
    if not isinstance(coordinate_contract, str) or not coordinate_contract.strip():
        raise ValueError("coordinate contract is required")
    target = _distribution(target_distribution)
    n = len(target)
    if type(initial_state) is not int or not 0 <= initial_state < n:
        raise ValueError("a single valid integer initial state is required")
    kernels = tuple(tuple(_distribution(row, n) for row in kernel)
                    for kernel in reference_kernels)
    if any(len(kernel) != n for kernel in kernels):
        raise ValueError("reference kernels must be square in the stated space")
    initial = tuple(Fraction(i == initial_state) for i in range(n))
    reference = [initial]
    for kernel in kernels:
        reference.append(_forward(reference[-1], kernel))
    endpoint = reference[-1]
    if any(mu > 0 and r == 0 for mu, r in zip(target, endpoint)):
        raise UnreachableTerminalSupport("positive target mass outside reference support")
    terminal_ratio = tuple(mu/r if r else Fraction(0)
                           for mu, r in zip(target, endpoint))
    messages = [None] * (len(kernels)+1)
    messages[-1] = terminal_ratio
    for t in range(len(kernels)-1, -1, -1):
        messages[t] = tuple(sum((p*h for p, h in zip(row, messages[t+1])),
                                Fraction(0)) for row in kernels[t])
    if messages[0][initial_state] != 1:
        raise ArithmeticError("fixed-initial likelihood normalization failed")
    controlled = []
    for t, kernel in enumerate(kernels):
        rows = []
        for i, row in enumerate(kernel):
            h = messages[t][i]
            controlled_row = (tuple(p*next_h/h for p, next_h
                                    in zip(row, messages[t+1]))
                              if h else row)
            if any(x < 0 for x in controlled_row) or sum(controlled_row) != 1:
                raise ArithmeticError("controlled row is not stochastic")
            rows.append(controlled_row)
        controlled.append(tuple(rows))
    marginals = [initial]
    for kernel in controlled:
        marginals.append(_forward(marginals[-1], kernel))
    if marginals[-1] != target:
        raise ArithmeticError("terminal marginal not attained exactly")
    for t, (base, tilted, h) in enumerate(zip(reference, marginals, messages)):
        if tilted != tuple(r*f for r, f in zip(base, h)):
            raise ArithmeticError("Doob marginal identity failed")
        if t < len(kernels):
            for i in range(n):
                for j in range(n):
                    if (tilted[i]*controlled[t][i][j]
                            != base[i]*kernels[t][i][j]*messages[t+1][j]):
                        raise ArithmeticError("exact controlled edge-flow identity failed")
    terms = tuple((mu, ratio) for mu, ratio in zip(target, terminal_ratio) if mu)
    return TerminalBridge(kernels, tuple(controlled), initial_state, target,
                          tuple(reference), tuple(marginals), tuple(messages),
                          terminal_ratio, terms, coordinate_contract)

