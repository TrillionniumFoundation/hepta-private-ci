"""Unexecuted exact-positive support traversal for a fixed, already-sealed teacher."""
from collections import deque
from fractions import Fraction as F
import re


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rational(text):
    need(type(text) is str and len(text) <= 9868 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?', text) is not None, 'bounded canonical rational syntax')
    parts = text.split('/')
    need(all(len(p.lstrip('-')) <= 4933 for p in parts), 'pre-integer lexical bit envelope')
    value = F(text)
    need(str(value) == text and max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 16384,
         'canonical reduced bounded rational')
    return value


def positive_support(teacher, masks, normalized_edges, *, budget, work):
    n = len(masks)
    need(type(teacher) is bytes and len(teacher) == n and 1 <= n <= 4096 and
         type(normalized_edges) is list and len(normalized_edges) == n, 'fixed full world axes')
    need(all(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask) for mask in masks),
         'complete strict-boolean legal masks')
    queue = deque([0])
    reached = {0}
    edge_count = 0
    rows = []
    while queue:
        budget()
        state = queue.popleft()
        action = teacher[state]
        need(action < 6 and masks[state][action], 'fixed teacher legal on every reachable state')
        edges = normalized_edges[state]
        need(type(edges) is list and len(edges) == 6, 'six original action edge axes')
        if action in (0, 4, 5):
            need(edges[action] is None, 'terminal action has no continuation edge')
            rows.append(dict(state=state, teacher=action, positive_children=[]))
            continue
        row = edges[action]
        need(type(row) is list and 1 <= len(row) <= 3, 'original complete at-most-three outcome row')
        mass = F(0)
        children = []
        for edge in row:
            need(type(edge) in (list, tuple) and len(edge) == 3, 'probability child immediate-fee edge')
            p, child, fee = edge
            p, fee = rational(p), rational(fee)
            need(type(child) is int and state < child < n and p >= 0 and fee >= 0, 'original forward nonnegative edge')
            mass = work.add(mass, p)
            if p > 0:
                children.append(child)
                edge_count += 1
                if child not in reached:
                    reached.add(child)
                    queue.append(child)
        need(mass == 1 and children, 'entire normalized row exact probability one')
        rows.append(dict(state=state, teacher=action, positive_children=children))
        need(len(reached) <= 121, 'proven fixed-teacher support bound; no truncation')
    ordered = sorted(reached)
    need(len(rows) == len(ordered) <= 121, 'every teacher support node completed once')
    return dict(states=ordered, rows=sorted(rows, key=lambda r: r['state']),
        positive_edges=edge_count, roots=[0], probabilities_used_as_exact_signs_only=True,
        new_probability_occupancy_or_PMF=False)
