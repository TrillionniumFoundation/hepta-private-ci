"""Compile exact authored finite model fields into immutable integer constants."""
from dataclasses import dataclass
import hashlib
import json
import math
import re

D = 1 << 16
HORIZON = 3
MAX_SCALAR_BITS = 128
MAX_INITIAL_MASS_BITS = 4096
SCHEMA = "hepta.integer-mass-bellman-compiled.v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_fields(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate compiled field")
        value[key] = item
    return value


def exact(text):
    """Compile-time-only reduced rational parser; never called by the query."""
    if type(text) is not str or len(text) > 100 or re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", text) is None:
        raise ValueError("bounded canonical rational string required")
    parts = text.split("/")
    numerator = int(parts[0]); denominator = int(parts[1]) if len(parts) == 2 else 1
    common = math.gcd(numerator, denominator)
    numerator //= common; denominator //= common
    rendered = str(numerator) if denominator == 1 else str(numerator)+"/"+str(denominator)
    if rendered != text or max(abs(numerator).bit_length(), denominator.bit_length()) > MAX_SCALAR_BITS:
        raise ValueError("reduced bounded canonical rational required")
    return numerator, denominator


def bounded(pair, low, high, name):
    n, d = pair
    if not low*d <= n <= high*d:
        raise ValueError("outside authored domain: "+name)
    return pair


@dataclass(frozen=True)
class Compiled:
    input_bytes: bytes
    p_q16: int
    h_q16: int
    transition: tuple
    emission: tuple
    q_w: int
    utility: tuple
    action_cost: tuple
    terminal: tuple
    observation_cost: int
    gamma_numerator: int
    gamma_denominator: int
    ordinary_scale: tuple
    genesis_scale: tuple
    ordinary_bound: tuple
    ordinary_observation_bound: tuple
    genesis_observation_bound: tuple
    original_rows: tuple
    max_initial_mass_bits: int = MAX_INITIAL_MASS_BITS

    def __post_init__(self):
        if type(self.input_bytes) is not bytes or len(self.input_bytes) > 16384:
            raise ValueError("bounded immutable authored input required")
        spec = json.loads(self.input_bytes, object_pairs_hook=unique_fields)
        wanted = _derive(spec)
        actual = tuple(getattr(self, name) for name in (
            "input_bytes", "p_q16", "h_q16", "transition", "emission", "q_w", "utility",
            "action_cost", "terminal", "observation_cost", "gamma_numerator", "gamma_denominator",
            "ordinary_scale", "genesis_scale", "ordinary_bound", "ordinary_observation_bound",
            "genesis_observation_bound", "original_rows"))
        def identical(a, b):
            if type(a) is not type(b):
                return False
            return (len(a) == len(b) and all(identical(x, y) for x, y in zip(a, b))) if type(a) is tuple else a == b
        if (not identical(actual, wanted) or type(self.max_initial_mass_bits) is not int
                or self.max_initial_mass_bits != MAX_INITIAL_MASS_BITS):
            raise ValueError("integer configuration does not equal its full authored semantics")

    def fields(self):
        return dict(schema=SCHEMA, input=json.loads(self.input_bytes), input_sha256=digest(self.input_bytes),
            dimensions=dict(states=2, terminal_actions=2, maximum_horizon=HORIZON),
            probability_denominator=D, p_q16=self.p_q16, h_q16=self.h_q16,
            transition=self.transition, emission=self.emission, q_w=self.q_w,
            utility=self.utility, action_cost=self.action_cost, terminal=self.terminal,
            observation_cost=self.observation_cost, gamma_numerator=self.gamma_numerator,
            gamma_denominator=self.gamma_denominator, ordinary_scale=self.ordinary_scale,
            genesis_scale=self.genesis_scale, ordinary_bound=self.ordinary_bound,
            ordinary_observation_bound=self.ordinary_observation_bound,
            genesis_observation_bound=self.genesis_observation_bound, original_rows=self.original_rows,
            max_initial_mass_bits=self.max_initial_mass_bits,
            scope="exact finite integer CPU arithmetic; closed mathematical probability domain; no native qualification")

    @property
    def identity(self):
        return digest(canonical(self.fields()))

    def dumps(self):
        return canonical(dict(**self.fields(), identity=self.identity))


def _derive(spec):
    expected = {"p", "h", "utility", "actionCost", "observationCost", "discount"}
    if type(spec) is not dict or set(spec) != expected:
        raise ValueError("complete exact model/objective fields required")
    p = bounded(exact(spec["p"]), 0, 1, "p")
    hazard = bounded(exact(spec["h"]), 0, 1, "h")
    if 2*hazard[0] > hazard[1]:
        raise ValueError("hazard above one half")
    if (p[0]*D) % p[1] or (hazard[0]*D) % hazard[1]:
        raise ValueError("exact Q16 transition and emission required")
    if (type(spec["utility"]) is not list or len(spec["utility"]) != 2
            or any(type(row) is not list or len(row) != 2 for row in spec["utility"])
            or type(spec["actionCost"]) is not list or len(spec["actionCost"]) != 2):
        raise ValueError("two actions and two hidden-state utility columns required")
    utility = tuple(tuple(bounded(exact(x), -1, 1, "utility") for x in row) for row in spec["utility"])
    action_cost = tuple(bounded(exact(x), 0, 1, "action cost") for x in spec["actionCost"])
    cost = bounded(exact(spec["observationCost"]), 0, 1, "observation cost")
    gamma = bounded(exact(spec["discount"]), 0, 1, "discount")
    q_w = math.lcm(*(pair[1] for row in utility for pair in row), *(pair[1] for pair in action_cost), cost[1])
    if q_w.bit_length() > 1024:
        raise ValueError("compiled objective common-denominator budget exceeded")
    scaled = lambda pair: pair[0]*(q_w//pair[1])
    u = tuple(tuple(scaled(x) for x in row) for row in utility)
    ca = tuple(scaled(x) for x in action_cost)
    terminal = tuple(tuple(x-ca[a] for x in row) for a, row in enumerate(u))
    c = scaled(cost); g, q_g = gamma
    pi, hi = p[0]*D//p[1], hazard[0]*D//hazard[1]
    transition = ((D-hi, hi), (hi, D-hi))
    emission = ((D-pi, pi), (pi, D-pi))
    ordinary = [1]; genesis = [1]; rows = [2]
    maximum = max(x for row in terminal for x in row)
    bound = [maximum]; observe_o = [0]; observe_g = [0]
    for depth in range(1, HORIZON+1):
        ordinary.append(q_g*D*D*ordinary[-1])
        genesis.append(q_g*D*ordinary[depth-1])
        observe_o.append(-c*ordinary[depth]+g*D*D*bound[depth-1])
        observe_g.append(-c*genesis[depth]+g*D*bound[depth-1])
        bound.append(max(ordinary[depth]*maximum, observe_o[depth]))
        rows.append(2+rows[-1]*rows[-1])
    return (canonical(spec), pi, hi, transition, emission, q_w, u, ca, terminal, c, g, q_g,
            tuple(ordinary), tuple(genesis), tuple(bound), tuple(observe_o), tuple(observe_g), tuple(rows))


def compile_model(spec):
    return Compiled(*_derive(spec))


def loads(raw):
    if type(raw) is not bytes or len(raw) > 65536:
        raise ValueError("bounded immutable compiled document required")
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if type(data) is not dict or type(data.get("input")) is not dict:
        raise ValueError("complete compiled document required")
    rebuilt = compile_model(data["input"])
    if rebuilt.dumps() != raw:
        raise ValueError("compiled integers, scale, policy ranks or identity differ from authored inputs")
    return rebuilt
