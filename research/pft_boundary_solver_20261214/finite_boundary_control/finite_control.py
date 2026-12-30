"""Exact finite parameter-field control for the frozen three-state model.

This implements a specified entropy-control problem, not a generic LLM solver.
The rational kernel is an exact CTMC semigroup at multiples of log(2).
"""

from fractions import Fraction as F
from itertools import product
import hashlib
import json


BASE_GENERATOR = ((-1, 1, 0), (1, -2, 1), (0, 1, -1))


def identity(size):
    return [[F(i == j) for j in range(size)] for i in range(size)]


def matmul(a, b):
    if not a or not b or any(len(row) != len(b) for row in a):
        raise ValueError("matrix shape")
    width = len(b[0])
    if any(len(row) != width for row in b):
        raise ValueError("matrix shape")
    columns = list(zip(*b))
    return [[sum((x*y for x, y in zip(row, col)), F(0)) for col in columns] for row in a]


def apply(a, vector):
    if not a or any(len(row) != len(vector) for row in a):
        raise ValueError("matrix-vector shape")
    return [sum((x*y for x, y in zip(row, vector)), F(0)) for row in a]


def row_apply(vector, a):
    if len(vector) != len(a) or not a:
        raise ValueError("row shape")
    return [sum((vector[i]*a[i][j] for i in range(len(a))), F(0)) for j in range(len(a[0]))]


def validate_kernel(matrix):
    if not matrix or any(len(row) != len(matrix) for row in matrix):
        raise ValueError("kernel shape")
    if any(any(x < 0 for x in row) or sum(row) != 1 for row in matrix):
        raise ValueError("not stochastic")
    return matrix


def kernel(rate, steps=1):
    if type(rate) is not int or not 1 <= rate <= 8:
        raise ValueError("rate")
    if type(steps) is not int or not 0 <= steps <= 16:
        raise ValueError("steps")
    v, w = (1, 0, -1), (1, -2, 1)
    result = [[F(1, 3) + F(v[i]*v[j], 2**(rate*steps+1))
               + F(w[i]*w[j], 6*2**(3*rate*steps)) for j in range(3)] for i in range(3)]
    return validate_kernel(result)


def validate_model(rates, steps, family, epsilon):
    if not 1 <= len(rates) <= 4 or type(steps) is not int or not 1 <= steps <= 4:
        raise ValueError("model dimensions")
    for rate in rates:
        kernel(rate, 0)
    if family not in {"AND", "OR"}:
        raise ValueError("family")
    if not isinstance(epsilon, F) or not 0 < epsilon < 1:
        raise ValueError("epsilon")


def terminal_factors(count, family, epsilon):
    if type(count) is not int or not 1 <= count <= 4:
        raise ValueError("factor count")
    if family == "AND":
        coefficients = (epsilon, 1-epsilon)
        local = (F(0), F(1, 2), F(1))
    elif family == "OR":
        coefficients = (F(1), -(1-epsilon))
        local = (F(1), F(1, 2), F(0))
    else:
        raise ValueError("family")
    if not isinstance(epsilon, F) or not 0 < epsilon < 1:
        raise ValueError("epsilon")
    return coefficients, [[(F(1),)*3, local] for _ in range(count)]


def local_potentials(rates, factors, remaining_steps):
    if len(rates) != len(factors) or any(len(cell) != 2 for cell in factors):
        raise ValueError("factor shape")
    return [[apply(kernel(rate, remaining_steps), factor) for factor in cell]
            for rate, cell in zip(rates, factors)]


def multiply(values):
    result = F(1)
    for value in values:
        result *= value
    return result


def factor_value(coefficients, potentials, state):
    if len(potentials) != len(state) or any(type(i) is not int or not 0 <= i < 3 for i in state):
        raise ValueError("factor state")
    return sum((coefficient*multiply(potentials[k][r][state[k]] for k in range(len(state)))
                for r, coefficient in enumerate(coefficients)), F(0))


def joint_kernel(rates):
    states = list(product(range(3), repeat=len(rates)))
    kernels = [kernel(rate) for rate in rates]
    return validate_kernel([[multiply(kernels[k][x[k]][y[k]] for k in range(len(rates)))
                             for y in states] for x in states])


def joint_generator(rates):
    states = list(product(range(3), repeat=len(rates)))
    lookup = {state: i for i, state in enumerate(states)}
    out = [[F(0) for _ in states] for _ in states]
    for i, state in enumerate(states):
        for k, rate in enumerate(rates):
            for destination in range(3):
                value = rate*BASE_GENERATOR[state[k]][destination]
                if destination == state[k]:
                    out[i][i] += value
                elif value:
                    other = state[:k]+(destination,)+state[k+1:]
                    out[i][lookup[other]] += value
    return out


def controlled_kernel(passive, previous_h, next_h):
    validate_kernel(passive)
    if len(previous_h) != len(passive) or len(next_h) != len(passive):
        raise ValueError("h shape")
    if min(previous_h+next_h) <= 0 or apply(passive, next_h) != previous_h:
        raise ValueError("backward inconsistency")
    return validate_kernel([[passive[i][j]*next_h[j]/previous_h[i]
                             for j in range(len(passive))] for i in range(len(passive))])


def model_identity(rates, steps, family, epsilon):
    raw = json.dumps({"rates": list(rates), "steps": steps, "family": family,
                      "epsilon": str(epsilon), "model": "three-state-noisy-logic.v1"},
                     sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def messages(potentials, state, epoch, step, model):
    return [{"cell": k, "epoch": epoch, "step": step, "model": model,
             "values": [str(channel[state[k]]) for channel in cell]}
            for k, cell in enumerate(potentials)]


def exclusion_products(packets, count, epoch, step, model):
    """A zero-aware product reduction on current scalar potentials only.

    This validates snapshot labels, not participant honesty or identity ownership.
    """
    if len(packets) != count or not 1 <= count <= 4:
        raise ValueError("message count")
    values = {}
    for packet in packets:
        if set(packet) != {"cell", "epoch", "step", "model", "values"}:
            raise ValueError("message fields")
        k = packet["cell"]
        if (type(k) is not int or not 0 <= k < count or k in values
                or packet["epoch"] != epoch or packet["step"] != step or packet["model"] != model
                or len(packet["values"]) != 2):
            raise ValueError("message snapshot")
        vector = [F(value) for value in packet["values"]]
        if any(value < 0 or value > 1 for value in vector):
            raise ValueError("message value domain")
        values[k] = vector
    result = [[F(0), F(0)] for _ in range(count)]
    for r in range(2):
        zeros = sum(values[k][r] == 0 for k in range(count))
        nonzero_product = multiply(values[k][r] for k in range(count) if values[k][r])
        for k in range(count):
            own = values[k][r]
            result[k][r] = (nonzero_product/own if zeros == 0 else
                            nonzero_product if zeros == 1 and own == 0 else F(0))
    return result


def rates_from_messages(rate, coefficients, local_h, local_state, other_products):
    if len(coefficients) != 2 or len(local_h) != 2 or len(other_products) != 2:
        raise ValueError("local rate shape")
    values = [sum((coefficients[r]*local_h[r][j]*other_products[r] for r in range(2)), F(0))
              for j in range(3)]
    if type(local_state) is not int or not 0 <= local_state < 3 or min(values) <= 0:
        raise ValueError("local rate denominator")
    return {j: rate*BASE_GENERATOR[local_state][j]*values[j]/values[local_state]
            for j in range(3) if j != local_state and BASE_GENERATOR[local_state][j]}


def output_at(state, family, input_value=1):
    if input_value not in {-1, 1}:
        raise ValueError("input")
    local = [F(1+input_value*(i-1), 2) for i in state]
    if family == "AND":
        return multiply(local)
    if family == "OR":
        return 1-multiply(1-x for x in local)
    raise ValueError("family")
