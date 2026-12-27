"""Fixed task/patch grammar. Role sharing is a hypothesis, not a learned parser."""

from collections import Counter
from itertools import permutations
import re


def concepts(contract):
    s = contract.lower()
    interval = re.fullmatch(
        r'keep values between low and high\. (include|exclude) the lower endpoint and '
        r'(include|exclude) the upper endpoint\. preserve input order and multiplicity\.', s)
    if interval:
        return 'interval', interval.groups()
    unique = re.fullmatch(
        r'remove duplicates, keeping each first original spelling in original input order\. '
        r'for comparison keys, (preserve whitespace|strip surrounding whitespace) and '
        r'(compare case-sensitively|use casefold\(\))\. do not normalize the returned spelling\.', s)
    if unique:
        return 'unique', unique.groups()
    if s.startswith('return (person id, matching visit count)'):
        return 'counts', (contract,)
    if s.startswith('return the ids of people with no matching visit.'):
        return 'missing', (contract,)
    raise ValueError('outside the declared task grammar')


def patch_semantics(kind, source):
    if kind == 'interval':
        m = re.fullmatch(
            r'def repair\(items, low, high\):\n    return \[x for x in items if low '
            r'(<|<=) x (<|<=) high\]\n', source)
        if not m:
            raise ValueError('unrecognized interval implementation')
        return m.groups()
    if kind == 'unique':
        m = re.fullmatch(
            r'def repair\(items\):\n    seen = set\(\)\n    result = \[\]\n'
            r'    for item in items:\n        key = item(\.strip\(\))?(\.casefold\(\))?\n'
            r'        if key not in seen:\n            seen.add\(key\)\n'
            r'            result.append\(item\)\n    return result\n', source)
        if not m:
            raise ValueError('unrecognized unique implementation')
        return tuple(bool(s) for s in m.groups())
    if kind in ('counts', 'missing'):
        if not source.startswith('SELECT ') or not source.endswith(';') or source.count(';') != 1:
            raise ValueError('outside single SELECT grammar')
        return (re.sub(r'\b(people|visits)_\d+\b', r'\1_#', source),)
    raise ValueError('unknown task')


def visible(obs):
    # The learner and selectors never receive public tests or observed grades.
    return obs['contract'], {a: obs['actions'][a]['replacement'] for a in 'ABCD'}


def slot_key(kind, position, symbol, share):
    role = 'shared-endpoint' if share and kind == 'interval' else str(position)
    return kind, role, symbol


class Circuit:
    def __init__(self, mode):
        assert mode in ('whole', 'factorized', 'shared')
        self.mode = mode
        self.weights = Counter()
        self.roster = set()

    def entries(self, contract, source):
        kind, symbols = concepts(contract)
        semantics = patch_semantics(kind, source)
        if self.mode == 'whole':
            return [((kind, 'whole', contract), semantics)]
        assert len(symbols) == len(semantics)
        return [(slot_key(kind, i, symbol, self.mode == 'shared'), value)
                for i, (symbol, value) in enumerate(zip(symbols, semantics))]

    def update(self, contract, source, sign=1):
        # Integer one-hot count edit; no optimizer, alignment, or BP.
        for key, value in self.entries(contract, source):
            self.weights[(key, value)] += sign
            if self.weights[(key, value)] < 0:
                raise ValueError('invalid retraction')
            self.roster.add(key)

    def choose(self, contract, candidates):
        feasible = []
        for a, code in candidates.items():
            entries = self.entries(contract, code)
            if all(self.weights[(key, value)] > 0 and
                   not any(other_key == key and other_value != value and n > 0
                           for (other_key, other_value), n in self.weights.items())
                   for key, value in entries):
                feasible.append(a)
        return feasible[0] if len(feasible) == 1 else None

    def active(self):
        return sorted((repr(k), v) for k, v in self.weights.items() if v)


def check_relabeling(circuit, contract, candidates, original):
    count = 0
    for order in permutations('ABCD'):
        relabeled = dict(zip('ABCD', (candidates[key] for key in order)))
        prediction = circuit.choose(contract, relabeled)
        assert (prediction is None and original is None) or (
            original is not None and prediction is not None and
            relabeled[prediction] == candidates[original])
        count += 1
    return count
