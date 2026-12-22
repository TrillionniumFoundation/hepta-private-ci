"""Exact saved scalar signs and deterministic positive-support graph traversal."""
from collections import deque
from fractions import Fraction as F
import re

KAPPAS = (F(0), F(1, 4), F(1), F(4))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rational(text):
    need(type(text) is str and 0 < len(text) <= 2500 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?', text),
         'bounded canonical integer/fraction lexeme before Fraction construction')
    value = F(text)
    need(str(value) == text and max(value.numerator.bit_length(),
         value.denominator.bit_length()) <= 4096, 'canonical bounded saved Fraction')
    return value


def scalar_flags(mean, risk):
    """Bits 0 legal, 1 mean, 2 risk, 3 joint, 4/5/6 utility at k=.25/1/4."""
    need(type(mean) is F and type(risk) is F, 'exact saved scalars')
    value = 1 | (2 if mean >= 0 else 0) | (4 if risk <= 0 else 0)
    if mean >= 0 and risk <= 0:
        value |= 8
    for bit, coefficient in ((4, 5), (5, 20), (6, 80)):
        # A - (20*kappa)*B; integer cross multiplication avoids a new common denominator.
        if mean.numerator * risk.denominator >= coefficient * risk.numerator * mean.denominator:
            value |= 1 << bit
    return value


def positive_row(row, state, n):
    need(type(row) is list and 0 < len(row) <= 64, 'bounded stored continuation row')
    children = []
    total = F(0)
    zeros = 0
    for edge in row:
        need(type(edge) is list and len(edge) == 3 and type(edge[1]) is int and
             state < edge[1] < n and type(edge[2]) is str, 'saved forward support edge')
        probability = rational(edge[0])
        need(0 <= probability <= 1, 'saved normalized probability')
        # No unbounded denominator accumulation even on malformed fixed input.
        need(total.denominator.bit_length() + probability.denominator.bit_length() <= 16384,
             'pre-operation normalized row bit budget')
        total += probability
        need(max(total.numerator.bit_length(), total.denominator.bit_length()) <= 8192,
             'normalized row accumulator bit budget')
        if probability > 0:
            children.append(edge[1])
        else:
            zeros += 1
    need(total == 1, 'stored normalization independently preserved')
    return tuple(sorted(set(children))), len(row), zeros


def support(edges, policy, bad=None, all_actions=False):
    """Root support; optional traversal stops on the first bad state of each path."""
    n = len(edges)
    need(n > 0 and len(policy) == n and (bad is None or len(bad) == n), 'complete BFS axes')
    reached = bytearray(n)
    first = bytearray(n)
    previous = [-1] * n
    reached[0] = 1
    queue = deque([0])
    nodes = links = 0
    while queue:
        state = queue.popleft()
        nodes += 1
        if bad is not None and bad[state]:
            first[state] = 1
            continue
        rows = edges[state] if all_actions else [edges[state][policy[state]]]
        children = set()
        for row in rows:
            if row is not None:
                links += len(row)
                children.update(row)
        for child in sorted(children):
            need(type(child) is int and state < child < n, 'strict forward support graph')
            if not reached[child]:
                reached[child] = 1
                previous[child] = state
                queue.append(child)
    return bytes(reached), bytes(first), previous, dict(nodes=nodes, links=links)


def witness_path(previous, state):
    path = [state]
    while path[-1] != 0:
        parent = previous[path[-1]]
        need(0 <= parent < path[-1] and len(path) < len(previous), 'bounded root path witness')
        path.append(parent)
    path.reverse()
    return path


def validate_rows(rows, masks, parent):
    """Check saved A/B signs and all stored gate bits, never recompute a PMF."""
    n = len(parent)
    need(type(rows) is list and len(rows) == len(masks) == n, 'complete risk rows')
    flags = []
    stats = dict(legal=0, mean_safe=0, risk_safe=0, joint_safe=0,
                 parent_anchors=0, unsupported_rows=0, scalar_pairs=0)
    for state, row in enumerate(rows):
        need(type(row) is dict and type(row['joint_safe_bits']) is int and
             0 <= row['joint_safe_bits'] < 64 and type(row['kappa_safe_bits']) is list and
             len(row['kappa_safe_bits']) == 4 and
             all(type(x) is int and 0 <= x < 64 for x in row['kappa_safe_bits']),
             'exact saved action bitset types and bounds')
        action = parent[state]
        need(masks[state][action], 'original legal parent')
        if row['advantages'] is None:
            need(row['prefix'] is None and row['joint_safe_bits'] == 1 << action and
                 row['kappa_safe_bits'] == [1 << action] * 4, 'unsupported row is parent only')
            # Parent preservation is an identity; no inference about other actions is made.
            flags.append([127 if a == action else (1 if legal else 0)
                          for a, legal in enumerate(masks[state])])
            stats['unsupported_rows'] += 1
            continue
        prefix = row['prefix']
        need(type(prefix) is list and len(prefix) == 2, 'saved prefix interval')
        low, high = map(rational, prefix)
        need(0 <= low <= high, 'nonnegative saved prefix interval')
        values = row['advantages']
        need(type(values) is list and len(values) == 6, 'complete saved action advantages')
        joint = 0
        utilities = [0] * 4
        state_flags = []
        for a, (legal, saved) in enumerate(zip(masks[state], values)):
            if not legal:
                need(saved is None, 'illegal saved risk field absent')
                state_flags.append(0)
                continue
            need(type(saved) is list and len(saved) == 3, 'saved exact A/B/maximizer tuple')
            mean, risk, maximizer = map(rational, saved)
            need(low <= maximizer <= high, 'saved maximum location inside prefix interval')
            flag = scalar_flags(mean, risk)
            state_flags.append(flag)
            stats['legal'] += 1
            stats['scalar_pairs'] += 1
            stats['mean_safe'] += bool(flag & 2)
            stats['risk_safe'] += bool(flag & 4)
            stats['joint_safe'] += bool(flag & 8)
            if flag & 8:
                joint |= 1 << a
            for j, bit in enumerate((1, 4, 5, 6)):
                if flag & (1 << bit):
                    utilities[j] |= 1 << a
            if a == action:
                need(mean == 0 and risk == 0, 'exact saved parent anchor')
                stats['parent_anchors'] += 1
        need(joint == row['joint_safe_bits'] and utilities == row['kappa_safe_bits'],
             'independent saved scalar sign versus encoded risk gates')
        need(state_flags[action] == 127, 'parent admitted in all saved sufficient gates')
        flags.append(state_flags)
    return flags, stats
