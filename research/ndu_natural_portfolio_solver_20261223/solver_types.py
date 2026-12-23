"""Immutable finite public-history model; private rewards never form actor keys."""
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction as F
import hashlib
import json

ACTIONS = ('text', 'image', 'audio', 'video', 'STOP')
FEES = (F(10, 64), F(15, 64), F(19, 64))
NATURAL = 'a237-uniform8-public-history-terminal-eta1-v1'
SYNTHETIC = 'explicit-synthetic-floor-count-v1'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def fraction(value, lower=None, upper=None):
    need(type(value) is F and (lower is None or value >= lower)
         and (upper is None or value <= upper), 'Exact Fraction in declared domain')


def encode(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is bytes:
        return {'exact_bytes_hex': value.hex()}
    if is_dataclass(value):
        return {field.name: encode(getattr(value, field.name)) for field in fields(value)}
    if type(value) in (tuple, list):
        return [encode(v) for v in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'String record keys')
        return {k: encode(v) for k, v in value.items()}
    need(value is None or type(value) in (str, bool, int), 'No implicit float or mutable object serialization')
    return value


def canonical(value):
    return (json.dumps(encode(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False)+'\n').encode('ascii')


def sha(raw):
    need(type(raw) is bytes, 'Hash exact immutable bytes')
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Node:
    state_id: str
    public_inputs: bytes
    remaining: int

    def __post_init__(self):
        need(digest(self.state_id) and type(self.public_inputs) is bytes
             and 0 < len(self.public_inputs) <= 16384
             and type(self.remaining) is int and self.remaining in (1, 2),
             'Immutable complete public history, with a finite refinement budget')


@dataclass(frozen=True)
class Terminal:
    key: str
    quality: tuple
    completed: bool
    reward: F
    fee: F
    depth: int
    target_hashes: tuple
    payload_hashes: tuple

    def __post_init__(self):
        need(type(self.key) is str and 1 <= len(self.key) <= 128
             and type(self.quality) is tuple and len(self.quality) == 4
             and all(type(q) is F and 0 <= q <= 1 for q in self.quality)
             and type(self.completed) is bool and type(self.depth) is int and self.depth in (0, 1, 2),
             'Private complete terminal quality/completion attributes')
        fraction(self.reward, -1, 1)
        fraction(self.fee)
        need(self.fee == FEES[self.depth]
             and self.reward == sum(self.quality)/8 + min(self.quality)/2 - self.fee,
             'Exactly one full terminal fee and original joint-quality formula')
        for row in (self.target_hashes, self.payload_hashes):
            need(type(row) is tuple and len(row) == 4 and all(digest(v) for v in row),
                 'Complete private target/output provenance, never actor input')


@dataclass(frozen=True)
class Branch:
    mass: F
    successor: str | None
    terminal: str | None

    def __post_init__(self):
        fraction(self.mass, F(0), F(1))
        need(self.mass > 0 and (self.successor is None) != (self.terminal is None),
             'Positive paired conditional model atom')
        need((self.successor is None or digest(self.successor))
             and (self.terminal is None or type(self.terminal) is str and 1 <= len(self.terminal) <= 128),
             'One typed successor or terminal locator')


@dataclass(frozen=True)
class Kernel:
    state_id: str
    action: str
    original_units: int
    atoms: tuple

    def __post_init__(self):
        need(digest(self.state_id) and type(self.action) is str and self.action in ACTIONS
             and type(self.original_units) is int and 1 <= self.original_units <= 12
             and type(self.atoms) is tuple and 1 <= len(self.atoms) <= 32
             and all(type(v) is Branch for v in self.atoms)
             and sum(v.mass for v in self.atoms) == 1,
             'All positive exact conditional masses; old actor units are separate')


@dataclass(frozen=True)
class FiniteModel:
    profile: str
    original_model_identity: str
    checkpoint_sha256: str
    batch_prefix: str
    source_bindings: tuple
    nodes: tuple
    roots: tuple
    kernels: tuple
    terminals: tuple
    original_projection: tuple

    def __post_init__(self):
        need(type(self.profile) is str and self.profile in (NATURAL, SYNTHETIC) and digest(self.original_model_identity)
             and digest(self.checkpoint_sha256) and type(self.batch_prefix) is str
             and (self.batch_prefix == 'pilot/train_actual' or self.batch_prefix == 'train_initial'
                  or self.batch_prefix in tuple('round_%02d/actual' % i for i in range(1, 5))
                  or self.profile == SYNTHETIC and self.batch_prefix == 'synthetic'),
             'Fixed training-only source profile; evaluation adaptation is not admitted')
        need(type(self.source_bindings) is tuple and len(self.source_bindings) >= 1
             and all(type(v) is tuple and len(v) == 2 and type(v[0]) is str and digest(v[1])
                     for v in self.source_bindings)
             and len({k for k, _v in self.source_bindings}) == len(self.source_bindings),
             'Immutable source identity bindings')
        need(type(self.nodes) is tuple and 1 <= len(self.nodes) <= 72
             and all(type(v) is Node for v in self.nodes), 'Bounded immutable decision graph')
        nodes = {v.state_id: v for v in self.nodes}
        need(len(nodes) == len(self.nodes)
             and len({v.public_inputs for v in self.nodes}) == len(self.nodes),
             'No duplicate public state or private split of identical complete actor inputs')
        need(type(self.roots) is tuple and 1 <= len(self.roots) <= 8
             and all(type(v) is tuple and len(v) == 2 and v[0] in nodes
                     and type(v[1]) is F and v[1] > 0 for v in self.roots)
             and len({v[0] for v in self.roots}) == len(self.roots)
             and sum(v[1] for v in self.roots) == 1, 'Exact positive public root prior')
        need(type(self.terminals) is tuple and 1 <= len(self.terminals) <= 584
             and all(type(v) is Terminal for v in self.terminals), 'Complete terminal attribute table')
        terminals = {v.key: v for v in self.terminals}
        need(len(terminals) == len(self.terminals), 'Distinct source terminal locators')
        need(type(self.kernels) is tuple and len(self.kernels) == 5*len(nodes)
             and all(type(v) is Kernel for v in self.kernels)
             and {(v.state_id, v.action) for v in self.kernels} == {(sid, a) for sid in nodes for a in ACTIONS},
             'Exactly all five known actions at each public state')
        coverage, incoming = [], set()
        for row in self.kernels:
            node = nodes[row.state_id]
            terminal_step = row.action == 'STOP' or node.remaining == 1
            for atom in row.atoms:
                need((atom.terminal is not None) == terminal_step,
                     'STOP/last refinement terminates; first refinement reaches a decision')
                if terminal_step:
                    need(atom.terminal in terminals, 'Known paired terminal')
                    want_depth = 2-node.remaining if row.action == 'STOP' else 2
                    need(terminals[atom.terminal].depth == want_depth, 'Physical path depth and once-only fee')
                    coverage.append(atom.terminal)
                else:
                    need(atom.successor in nodes and nodes[atom.successor].remaining == node.remaining-1,
                         'Nonterminal zero-reward transition strictly decreases the budget')
                    incoming.add(atom.successor)
        need(len(coverage) == len(set(coverage)) == len(terminals)
             and set(coverage) == set(terminals), 'Every source leaf retained exactly once')
        need(not incoming & {key for key, _mass in self.roots}
             and incoming | {key for key, _mass in self.roots} == set(nodes),
             'All states reachable from the complete root distribution; no omitted histories')
        for sid in nodes:
            need(sum(v.original_units for v in self.kernels if v.state_id == sid) == 16,
                 'Retained original public actor is a legal positive count law')
        need(type(self.original_projection) is tuple
             and all(type(v) is tuple and len(v) == 2 and v[0] in terminals
                     and type(v[1]) is F and v[1] > 0 for v in self.original_projection)
             and len(self.original_projection) == len(terminals)
             and {v[0] for v in self.original_projection} == set(terminals)
             and sum(v[1] for v in self.original_projection) == 1,
             'Complete original baseline projection; all values are probabilities, not counts')
        if self.profile == NATURAL:
            need(len(terminals) == 584 and sum(len(v.atoms) for v in self.kernels) == 648
                 and all(nodes[key].remaining == 2 for key, _mass in self.roots),
                 'Exact a237 natural graph coverage')

    @property
    def identity(self):
        return sha(canonical(self))


@dataclass(frozen=True)
class Constraints:
    failure_budget: F | None
    modal_lower: tuple

    def __post_init__(self):
        if self.failure_budget is not None:
            fraction(self.failure_budget, 0, 1)
        need(type(self.modal_lower) is tuple and len(self.modal_lower) == 4
             and all(v is None or type(v) is F and 0 <= v <= 1 for v in self.modal_lower),
             'Four explicit optional mean-quality lower bounds')


@dataclass(frozen=True)
class CountPolicy:
    model_identity: str
    rows: tuple

    def __post_init__(self):
        need(digest(self.model_identity) and type(self.rows) is tuple
             and 1 <= len(self.rows) <= 72
             and all(type(v) is tuple and len(v) == 2 for v in self.rows),
             'Bounded immutable public count table')
        for sid, counts in self.rows:
            need(digest(sid) and type(counts) is tuple and len(counts) == 5
                 and all(type(v) is int and 1 <= v <= 12 for v in counts) and sum(counts) == 16,
                 'Positive integers, not a rounded kernel or empirical sample count')
        need(len({v[0] for v in self.rows}) == len(self.rows), 'Unique public-state rows')

    def validate_for(self, model):
        need(type(model) is FiniteModel and self.model_identity == model.identity
             and {v[0] for v in self.rows} == {v.state_id for v in model.nodes},
             'Complete policy belongs to this exact fixed model')
        return self


@dataclass(frozen=True)
class ActorTable:
    compatible_model_identity: str
    rows: tuple

    def __post_init__(self):
        need(digest(self.compatible_model_identity) and type(self.rows) is tuple
             and 1 <= len(self.rows) <= 72
             and all(type(row) is tuple and len(row) == 2 and type(row[0]) is bytes
                     and type(row[1]) is tuple and len(row[1]) == 5
                     and all(type(x) is int and x >= 1 for x in row[1]) and sum(row[1]) == 16
                     for row in self.rows)
             and len({row[0] for row in self.rows}) == len(self.rows), 'Public-only immutable actor table')

    def choose_counts(self, public_input_bytes, compatible_model_identity):
        need(type(public_input_bytes) is bytes
             and compatible_model_identity == self.compatible_model_identity, 'Explicit fixed-model compatibility')
        found = [counts for key, counts in self.rows if key == public_input_bytes]
        need(len(found) == 1, 'Unknown complete public history; no target-informed fallback')
        return found[0]
