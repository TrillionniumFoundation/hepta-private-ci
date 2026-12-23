"""Hand-specified finite graphs, not generated quality data or natural outcomes."""
from fractions import Fraction as F

from solver_types import (ACTIONS, FEES, SYNTHETIC, Branch, FiniteModel, Kernel,
                          Node, Terminal, canonical, sha)


def marker(name):
    return sha(('SYNTHETIC ONLY: '+name).encode('ascii'))


def terminal(name, quality, depth, completed=True):
    return Terminal(name, quality, completed, sum(quality)/8+min(quality)/2-FEES[depth],
                    FEES[depth], depth, (marker('target'),)*4, (marker('output'),)*4)


def assemble(name, nodes, roots, kernels, terminals):
    """Independent path enumeration builds a baseline; it does not use solver.project."""
    by_state = {(row.state_id, row.action): row for row in kernels}
    masses = {row.key: F(0) for row in terminals}

    def visit(sid, mass):
        for action in ACTIONS:
            row = by_state[sid, action]
            for atom in row.atoms:
                amount = mass*F(row.original_units, 16)*atom.mass
                if atom.terminal is not None:
                    masses[atom.terminal] += amount
                else:
                    visit(atom.successor, amount)

    for sid, mass in roots:
        visit(sid, mass)
    return FiniteModel(SYNTHETIC, marker(name), marker('checkpoint'), 'synthetic',
        (('explicit_synthetic_fixture', marker(name)),), tuple(nodes), tuple(roots), tuple(kernels),
        tuple(terminals), tuple(sorted(masses.items())))


def one_step(bad_stop=False):
    sid = marker('one-step history')
    node = Node(sid, canonical(dict(public_history='one-step', remaining=1)), 1)
    values, kernels = [], []
    for i, action in enumerate(ACTIONS):
        quality = (F(1, 63) if i == 0 else F(0), F(1), F(1), F(1))
        name = 'one-step:'+action
        values.append(terminal(name, quality, 1 if action == 'STOP' else 2,
                               not (bad_stop and action == 'STOP')))
        kernels.append(Kernel(sid, action, 4 if action == 'STOP' else 3,
                              (Branch(F(1), None, name),)))
    return assemble('one-step bad-stop='+str(bad_stop), (node,), ((sid, F(1)),), kernels, values)


def two_step(bad_stop=False):
    sid = marker('two-step root')
    nodes = [Node(sid, canonical(dict(public_history='two-step-root', remaining=2)), 2)]
    kernels, values = [], []
    for i, action in enumerate(ACTIONS):
        if action == 'STOP':
            name = 'two-step:root:STOP'
            values.append(terminal(name, (F(1),)*4, 0, not bad_stop))
            kernels.append(Kernel(sid, action, 4, (Branch(F(1), None, name),)))
            continue
        child = marker('two-step observed '+action)
        nodes.append(Node(child, canonical(dict(public_history='two-step-child', action=action, remaining=1)), 1))
        kernels.append(Kernel(sid, action, 3, (Branch(F(1, 3), child, None), Branch(F(2, 3), child, None))))
        for second in ACTIONS:
            name = 'two-step:'+action+':'+second
            values.append(terminal(name, (F(1),)*4, 1 if second == 'STOP' else 2))
            kernels.append(Kernel(child, second, 4 if second == 'STOP' else 3,
                                  (Branch(F(1), None, name),)))
    return assemble('two-step bad-stop='+str(bad_stop), nodes, ((sid, F(1)),), kernels, values)


def count_vectors():
    """All positive compositions, independently enumerated rather than DP vertices."""
    for a in range(1, 13):
        for b in range(1, 16-a):
            for c in range(1, 16-a-b):
                for d in range(1, 16-a-b-c):
                    e = 16-a-b-c-d
                    if e >= 1:
                        yield (a, b, c, d, e)
