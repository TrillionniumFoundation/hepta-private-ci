"""Independent topological closure check for the saved fixed-teacher support."""
from fractions import Fraction as F
from bounded_io import need
from teacher_support import rational


def verify(support, teacher, masks, edges, work):
    n = len(teacher)
    states = support['states']
    need(type(states) is list and 1 <= len(states) <= 121 and states == sorted(set(states)) and
        states[0] == 0 and all(type(s) is int and 0 <= s < n for s in states),
        'complete sorted nonempty support witness')
    witness = support['rows']
    need(type(witness) is list and [r['state'] for r in witness] == states, 'same witness row axis')
    # Strictly forward original edges give a separate topological proof, without a BFS queue.
    proved = {0}
    positive_count = 0
    for state, row in zip(states,witness):
        work.tick()
        action = teacher[state]
        need(state in proved and row['teacher'] == action and action < 6 and masks[state][action],
            'every claimed node has an already-proved positive predecessor')
        saved = edges[state][action]
        if action in (0,4,5):
            need(saved is None and row['positive_children'] == [], 'terminal witness has no successor')
            continue
        need(type(saved) is list and 1 <= len(saved) <= 3, 'original full selected continuation row')
        mass, children = F(0), []
        for probability, child, fee in saved:
            p, f = rational(probability), rational(fee)
            need(p >= 0 and f >= 0 and type(child) is int and state < child < n, 'forward normalized nonnegative edge')
            mass = work.add(mass,p)
            if p:
                proved.add(child); children.append(child); positive_count += 1
        need(mass == 1 and children == row['positive_children'], 'all and only positive original children')
    need(proved == set(states) and positive_count == support['positive_edges'] and
        support['roots'] == [0], 'root reachability and closure, no unsupported extra state')
    return dict(support_nodes=len(states),positive_edges=positive_count,
        independent_topological_closure=True,probability_occupancy_or_PMF=False)
