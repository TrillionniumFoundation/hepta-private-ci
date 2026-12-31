"""Strict bounded input contract. No I/O, learned encoder, or likelihood factorization."""
from dataclasses import dataclass
from fractions import Fraction
from math import gcd
import re

SCHEMA = 'hepta.exact-finite-belief.request.v1'
INPUT_BITS = 64
INTERMEDIATE_BITS = 131072
RECORD_BYTES = 1048576
WORK_LIMITS = {
    'coefficient_checks': 8200, 'canonical_gcd_calls': 8200,
    'fraction_copies': 8200, 'zero_constructions': 256,
    'fraction_additions': 9496, 'fraction_multiplications': 1024,
    'fraction_divisions': 128, 'normalization_checks': 82,
    'support_checks': 16, 'serializations': 7, 'serialized_bytes': 4194304,
    'hash_calls': 6, 'hash_bytes': 3145728,
}
REQUEST_KEYS = frozenset(('schema', 'hidden_states', 'actions', 'outcomes', 'prior',
    'kernel', 'selected_action', 'observed_outcome', 'context', 'origins'))
CONTEXT_KEYS = frozenset(('task_sha256', 'model_generation_sha256',
    'history_sha256', 'visible_state', 'step'))
ORIGIN_KEYS = frozenset(('prior_sha256', 'kernel_sha256', 'action_sha256',
    'observation_sha256'))


class BeliefContractError(ValueError):
    def __init__(self, code, work, request_sha256=None):
        super().__init__(code)
        self.code = code
        self.work = tuple(sorted(work.items()))
        self.request_sha256 = request_sha256


class Work:
    def __init__(self):
        self.values = {key: 0 for key in WORK_LIMITS}
        self.values['maximum_result_bits'] = 0
        self.request_sha256 = None

    def fail(self, code):
        raise BeliefContractError(code, self.values, self.request_sha256)

    def charge(self, key, amount=1):
        self.values[key] += amount
        if self.values[key] > WORK_LIMITS[key]:
            self.fail('WORK_LIMIT:' + key)

    def result(self, value):
        bits = max(value.numerator.bit_length(), value.denominator.bit_length())
        self.values['maximum_result_bits'] = max(self.values['maximum_result_bits'], bits)
        if bits > INTERMEDIATE_BITS:
            self.fail('INTERMEDIATE_BITS')
        return value

    def zero(self):
        self.charge('zero_constructions')
        return self.result(Fraction(0, 1))

    def add(self, left, right):
        self.charge('fraction_additions')
        return self.result(left + right)

    def multiply(self, left, right):
        self.charge('fraction_multiplications')
        return self.result(left * right)

    def divide(self, left, right):
        self.charge('fraction_divisions')
        if right.numerator == 0:
            self.fail('INTERNAL_ZERO_DIVISION')
        return self.result(left / right)

    def coefficient(self, value):
        self.charge('coefficient_checks')
        if type(value) is not Fraction:
            self.fail('EXACT_FRACTION_REQUIRED')
        n, d = value.numerator, value.denominator
        if type(n) is not int or type(d) is not int or d <= 0 or not 0 <= n <= d:
            self.fail('PROBABILITY_RANGE')
        if max(n.bit_length(), d.bit_length()) > INPUT_BITS:
            self.fail('INPUT_BITS')
        self.charge('canonical_gcd_calls')
        if gcd(n, d) != 1:
            self.fail('NONCANONICAL_FRACTION')
        self.charge('fraction_copies')
        return self.result(Fraction(n, d))

    def normalized(self, values):
        total = self.zero()
        for value in values:
            total = self.add(total, value)
        self.charge('normalization_checks')
        if total.numerator != total.denominator:
            self.fail('NOT_EXACTLY_NORMALIZED')

    def snapshot(self):
        return tuple(sorted(self.values.items()))


def strict_dict(value, keys, work):
    if (type(value) is not dict or len(value) != len(keys)
            or any(type(key) is not str for key in value) or set(value) != keys):
        work.fail('UNKNOWN_OR_MISSING_FIELDS')
    return value.copy()


def token(value, work):
    if (type(value) is not str or not 1 <= len(value) <= 64
            or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}', value) is None):
        work.fail('BOUNDED_IDENTIFIER_REQUIRED')
    return value


def sha(value, work):
    if type(value) is not str or len(value) != 64 or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        work.fail('EXACT_SOURCE_SHA_REQUIRED')
    return value


def vector(value, length, work):
    if type(value) is not tuple or len(value) != length:
        work.fail('IMMUTABLE_EXACT_DIMENSION_REQUIRED')
    return value


def labels(value, maximum, work):
    if type(value) is not tuple or not 1 <= len(value) <= maximum:
        work.fail('CATALOG_DIMENSION')
    result = tuple(token(v, work) for v in value)
    if len(set(result)) != len(result):
        work.fail('DUPLICATE_IDENTIFIER')
    return result


@dataclass(frozen=True)
class Snapshot:
    hidden_states: tuple
    actions: tuple
    outcomes: tuple
    prior: tuple
    kernel: tuple
    selected_action: str
    selected_index: int
    observed_outcome: tuple | None
    observed_index: int | None
    context: tuple
    origins: tuple


def admit(value, work):
    raw = strict_dict(value, REQUEST_KEYS, work)
    if type(raw['schema']) is not str or raw['schema'] != SCHEMA:
        work.fail('SCHEMA')
    hidden = labels(raw['hidden_states'], 8, work)
    actions = labels(raw['actions'], 8, work)
    source_outcomes = raw['outcomes']
    if type(source_outcomes) is not tuple or not 1 <= len(source_outcomes) <= 16:
        work.fail('OUTCOME_DIMENSION')
    outcomes = tuple(tuple(token(v, work) for v in vector(pair, 2, work))
                     for pair in source_outcomes)
    if len(set(outcomes)) != len(outcomes):
        work.fail('DUPLICATE_OUTCOME')
    action = token(raw['selected_action'], work)
    if action not in actions:
        work.fail('UNKNOWN_ACTION')
    observed = raw['observed_outcome']
    if observed is not None:
        observed = tuple(token(v, work) for v in vector(observed, 2, work))
        if observed not in outcomes:
            work.fail('UNKNOWN_OBSERVABLE_OUTCOME')
    context = strict_dict(raw['context'], CONTEXT_KEYS, work)
    for key in ('task_sha256', 'model_generation_sha256', 'history_sha256'):
        sha(context[key], work)
    token(context['visible_state'], work)
    if type(context['step']) is not int or not 0 <= context['step'] < 2147483647:
        work.fail('STEP')
    origins = strict_dict(raw['origins'], ORIGIN_KEYS, work)
    for key in ('prior_sha256', 'kernel_sha256', 'action_sha256'):
        sha(origins[key], work)
    if observed is None:
        if origins['observation_sha256'] is not None:
            work.fail('UNOBSERVED_SOURCE_MUST_BE_NONE')
    else:
        sha(origins['observation_sha256'], work)
    n, m = len(hidden), len(outcomes)
    prior_raw = vector(raw['prior'], n, work)
    kernel_raw = vector(raw['kernel'], len(actions), work)
    for action_rows in kernel_raw:
        for row in vector(action_rows, n, work):
            for column in vector(row, n, work):
                vector(column, m, work)
    prior = tuple(work.coefficient(v) for v in prior_raw)
    kernel = tuple(tuple(tuple(tuple(work.coefficient(v) for v in column)
        for column in row) for row in action_rows) for action_rows in kernel_raw)
    return Snapshot(hidden, actions, outcomes, prior, kernel, action, actions.index(action),
        observed, None if observed is None else outcomes.index(observed),
        tuple(sorted(context.items())), tuple(sorted(origins.items())))
