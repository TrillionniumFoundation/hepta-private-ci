"""Bounded canonical stochastic graph input and independently checked result."""
import hashlib
import math
import re

from stochastic_reference import SCALE, words


def need(condition, message):
    if not condition:
        raise ValueError(message)


def encode(case):
    bindings = [hashlib.sha256((case['name']+':'+label).encode()).hexdigest()
                for label in ('objective', 'model', 'cost', 'states')]
    action_count = sum(map(len, case['actions']))
    outcome_count = sum(len(law) for actions in case['actions'] for _, law in actions)
    lines = [['HEPTA_STOCHASTIC_FINITE_NDU_V1'], ['BIND']+bindings, ['PROFILE']+words(case),
             ['GRAPH', max(case['layers'])+1, len(case['layers']), action_count, outcome_count, 0, SCALE]]
    for state, (layer, actions) in enumerate(zip(case['layers'], case['actions'])):
        lines.append(['NODE', state, layer, len(actions)])
        if actions:
            for action, (fee, law) in enumerate(actions):
                lines.append(['ACTION', state, action, fee, len(law)])
                lines.extend(['OUTCOME', state, action, i, count, target]
                             for i, (count, target) in enumerate(law))
        else:
            lines.append(['TERMINAL', state, case['terminal'][state]])
    return ('\n'.join('\t'.join(map(str, row)) for row in lines)+'\n').encode(), bindings


def parse(raw, case, bindings, input_sha):
    need(raw and len(raw) <= 8_388_608 and raw.endswith(b'\n') and not raw.endswith(b'\n\n'), 'output framing')
    rows = iter(line.split('\t') for line in raw.decode('ascii')[:-1].split('\n'))

    def take(tag, count):
        row = next(rows)
        need(len(row) == count and row[0] == tag, 'output record '+tag)
        return row[1:]

    def integer(word):
        need(re.fullmatch(r'0|[1-9][0-9]*', word) is not None, 'canonical integer')
        return int(word)

    def number(word):
        need(re.fullmatch(r'-?[0-9]\.[0-9]{17}e[+-]?[0-9]{1,3}', word) is not None, 'endpoint format')
        value = float(word)
        need(math.isfinite(value), 'finite endpoint')
        return value

    take('HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1', 1)
    need(take('BIND', 5) == bindings and take('INPUT', 2) == [input_sha], 'immutable digest')
    need(take('PROFILE', 7) == words(case), 'profile bits')
    need(list(map(integer, take('COUNTS', 5))) == [max(case['layers'])+1, len(case['layers']), sum(map(len, case['actions'])), sum(len(law) for actions in case['actions'] for _, law in actions)], 'counts')
    row = take('ROOT', 8)
    need(integer(row[0]) == 0, 'initial state')
    root, gap, work = list(map(number, row[1:5])), number(row[5]), integer(row[6])
    need(0 <= gap <= case['profile'][4] and 0 < work <= 10_000_000, 'gap/work bounds')
    need(take('AUTHORITY', 2) == ['DENY_ALL'], 'authority')
    states, actions, choices = [], [], []
    for s, edges in enumerate(case['actions']):
        row = take('STATE', 8)
        need([integer(row[0]), integer(row[1])] == [s, case['layers'][s]], 'state identity')
        choice = None if row[2] == '-' else integer(row[2])
        value = list(map(number, row[3:]))
        need(all(-case['profile'][4] <= value[k] <= value[k+1] <= 0 for k in (0, 2)), 'state interval')
        need(value[1] >= value[2], 'optimal upper cannot be below policy lower')
        current = []
        for a in range(len(edges)):
            row = take('ACTION', 5)
            need([integer(row[0]), integer(row[1])] == [s, a], 'action identity')
            item = list(map(number, row[2:]))
            need(-case['profile'][4] <= item[0] <= item[1] <= 0, 'action interval')
            current.append(item)
        if edges:
            best = max(range(len(edges)), key=lambda a: current[a][0])
            need(choice == best and value[:2] == [current[best][0], max(a[1] for a in current)], 'max lower/tie/value')
        else:
            need(choice is None and value[:2] == value[2:], 'terminal policy')
        states.append(value); actions.append(current); choices.append(choice)
    need(next(rows, None) is None and states[0] == root, 'complete result/root echo')
    need(gap >= max(0.0, root[1]-root[2]), 'gap covers its reported interval')
    return states, actions, choices, gap, work


