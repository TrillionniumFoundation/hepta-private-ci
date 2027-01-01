"""Compile the proved affine cost field; no fitting or numerical search."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from math import gcd, lcm


BELIEFS = ((1, 28), (1, 10), (1, 4), (1, 2), (3, 4), (9, 10), (27, 28), (1, 1), (0, 1))
ACTIONS = (1, 2, 2, 2, 2, 2, 0, 0, 1)
OBSERVATION_PLUS = ((15, 56), (3, 10), (3, 8), (1, 2), (5, 8), (7, 10), (41, 56), (3, 4), (1, 4))
EXPECTED_STEPS_NUMERATORS = (0, 83, 160, 195, 160, 83, 0, 0, 0)
SUCCESS_NUMERATORS = (27, 27, 27, 27, 27, 27, 27, 28, 28)
LOWER_COST = Fraction(27, 2564)
UPPER_COST = Fraction(9, 332)


def bounded_integer(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("exact integer outside the declared domain")
    return value


def cost_value(numerator, denominator):
    bounded_integer(numerator, 0, 2**32 - 1)
    bounded_integer(denominator, 1, 2**32 - 1)
    if gcd(numerator, denominator) != 1:
        raise ValueError("canonical reduced cost required")
    cost = Fraction(numerator, denominator)
    if not LOWER_COST <= cost < UPPER_COST:
        raise ValueError("cost outside the proved threshold-three policy region")
    return cost


def values_for_cost(cost):
    values = tuple(Fraction(a, 28) - cost * Fraction(e, 35)
                   for a, e in zip(SUCCESS_NUMERATORS, EXPECTED_STEPS_NUMERATORS))
    denominator = lcm(*(v.denominator for v in values))
    return tuple(int(v * denominator) for v in values), denominator


@dataclass(frozen=True, slots=True)
class Head:
    cost_numerator: int
    cost_denominator: int
    value_numerators: tuple
    value_denominator: int

    def __post_init__(self):
        cost = cost_value(self.cost_numerator, self.cost_denominator)
        if (type(self.value_numerators) is not tuple
                or len(self.value_numerators) != 9
                or any(type(x) is not int for x in self.value_numerators)
                or type(self.value_denominator) is not int
                or (self.value_numerators, self.value_denominator) != values_for_cost(cost)):
            raise ValueError("value weights differ from the exact affine field")

    def dumps(self):
        data = dict(schema="hepta.hcsn-lattice-stopping-head.v1",
                    objective=dict(observation_cost=[self.cost_numerator, self.cost_denominator],
                                   discount=[1, 1], utility=[[1, 0], [0, 1]], action_cost=[0, 0],
                                   terminal_required=True, horizon="unbounded with finite expected stopping"),
                    dynamics=dict(emission_correct=[3, 4], transition_hazard=[0, 1],
                                  conditional_observation_law="iid given fixed hidden binary state"),
                    initial_domain=dict(beliefs=BELIEFS, maximum_mass_bits=4096,
                                        zero_total="reject", arbitrary_other_belief="reject"),
                    action_labels=["predict_state_0", "predict_state_1", "observe"],
                    actions=ACTIONS, positive_observation=OBSERVATION_PLUS,
                    children=[None if a != 2 else [i - 1, i + 1] for i, a in enumerate(ACTIONS)],
                    expected_steps=dict(numerators=EXPECTED_STEPS_NUMERATORS, denominator=35),
                    success_probability=dict(numerators=SUCCESS_NUMERATORS, denominator=28),
                    value=dict(numerators=self.value_numerators, denominator=self.value_denominator),
                    cost_region=dict(lower_inclusive=[27, 2564], upper_exclusive=[9, 332]),
                    tie_rule="terminal before observation",
                    scope="directly authored finite-state optimal stopping head; not a general foundation model")
        return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

    @property
    def identity(self):
        return hashlib.sha256(self.dumps()).hexdigest()


def authored_head(numerator=1, denominator=64):
    cost = cost_value(numerator, denominator)
    values, common = values_for_cost(cost)
    return Head(numerator, denominator, values, common)


def load_head(data):
    if type(data) is not bytes or len(data) > 16384:
        raise ValueError("bounded canonical head bytes required")
    def unique(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError("duplicate key")
            obj[key] = value
        return obj
    try:
        obj = json.loads(data, object_pairs_hook=unique)
        cost = obj["objective"]["observation_cost"]
        if type(cost) is not list or len(cost) != 2:
            raise ValueError("two integer cost fields required")
        head = authored_head(*cost)
        if data != head.dumps():
            raise ValueError("complete canonical head identity differs")
        return head
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("invalid canonical head") from error


def admit_mass(masses):
    if type(masses) not in (tuple, list) or len(masses) != 2:
        raise ValueError("exactly two integer masses required")
    m0, m1 = (bounded_integer(x, 0, 2**4096 - 1) for x in masses)
    total = m0 + m1
    if not total:
        raise ValueError("zero total has no posterior belief")
    for index, (numerator, denominator) in enumerate(BELIEFS):
        if m0 * denominator == total * numerator:
            return index
    raise ValueError("belief outside this controller's initial domain")


def query(head, state):
    if type(head) is not Head:
        raise ValueError("admitted immutable head required")
    bounded_integer(state, 0, 8)
    return dict(head_identity=head.identity, state=state, action=ACTIONS[state],
                value=[head.value_numerators[state], head.value_denominator],
                expected_steps=[EXPECTED_STEPS_NUMERATORS[state], 35],
                success_probability=[SUCCESS_NUMERATORS[state], 28],
                positive_observation=list(OBSERVATION_PLUS[state]),
                children=None if ACTIONS[state] != 2 else [state - 1, state + 1])


def advance(state, observation):
    bounded_integer(state, 0, 8)
    if type(observation) is not int or observation not in (-1, 1):
        raise ValueError("observation must be exactly minus or plus one")
    if ACTIONS[state] != 2:
        raise ValueError("terminal controller state cannot consume another observation")
    return state + observation
