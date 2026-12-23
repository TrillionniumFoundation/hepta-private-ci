"""Hand-derived predictions frozen before construction/solve/enumeration.

Rows: name, nodes, actions, outcome atoms, raw assignments, feasible assignments,
exact root value (None=infeasible), local tied actions, maximizing full assignments,
distinct maximizing reachable policies. Off-path assignments are not new policies.
"""
ROWS = (
    ('u_positive', 6, 5, 5, 3, 3, '31/40', ('refine0',), 1, 1),
    ('u_negative', 6, 5, 5, 3, 3, '31/40', ('refine1',), 1, 1),
    ('u_hidden', 8, 5, 7, 3, 3, '13/20', ('refine0', 'refine1'), 2, 2),
    ('u_revealed', 13, 11, 12, 9, 9, '31/40', ('observe',), 1, 1),
    ('bit_hidden', 7, 4, 6, 2, 2, '1/2', ('guess0', 'guess1'), 2, 2),
    ('bit_revealed', 11, 9, 10, 4, 4, '1', ('observe',), 1, 1),
    ('cannot_complete', 5, 4, 4, 3, 0, None, (), 0, 0),
    ('incomplete_stop', 2, 1, 1, 1, 0, None, (), 0, 0),
    ('empty_menu', 1, 0, 0, 1, 0, None, (), 0, 0),
    ('negative_only', 3, 2, 2, 1, 1, '-1/4', ('generate',), 1, 1),
    ('costly_quarter', 5, 3, 4, 1, 0, None, (), 0, 0),
    ('costly_tiny', 5, 3, 4, 1, 0, None, (), 0, 0),
    ('costly_zero', 5, 3, 4, 1, 1, '9/10', ('generate',), 1, 1),
    ('stop_fee', 2, 1, 1, 1, 1, '7/80', ('stop',), 1, 1),
    ('stop_no_budget', 2, 1, 1, 1, 0, None, (), 0, 0),
    ('stop_overrun', 2, 1, 1, 1, 0, None, (), 0, 0),
    ('stop_duration', 2, 1, 1, 1, 1, '7/80', ('stop',), 1, 1),
    ('already_committed', 1, 0, 0, 1, 1, '3/16', (), 1, 1),
    ('completed_h0_stop', 2, 1, 1, 1, 1, '13/20', ('stop',), 1, 1),
    ('discounted_path', 4, 3, 3, 1, 1, '-3/40', ('gen0',), 1, 1),
    ('witness_b1', 5, 4, 4, 2, 1, '2/5', ('a',), 1, 1),
    ('witness_b2', 5, 4, 4, 2, 2, '4/5', ('b',), 1, 1),
    ('planning_paid', 4, 3, 3, 1, 0, None, (), 0, 0),
    ('planning_omitted_counterexample', 4, 3, 3, 1, 1, '0', ('plan',), 1, 1),
    ('downstream_tie', 6, 5, 5, 2, 2, '1/2', ('start',), 2, 2),
    ('generation_quarter', 33, 30, 32, 729, 729, '8359/12800', ('joint',), 9, 1),
    ('generation_half', 33, 30, 32, 729, 729, '102033/160000', ('gen0', 'gen1'), 324, 4),
    ('generation_threequarter', 33, 30, 32, 729, 729, '8359/12800', ('joint',), 9, 1),
)
TOTALS = dict(profiles=28, nodes=215, actions=172, outcome_atoms=187,
              raw_assignments=2235, feasible_assignments=2224,
              infeasible_roots=8, negative_optimal_roots=2)
SCOPE = 'finite public-belief affine kernels, H<=3; no latent oracle, HCSN, training, or general-A solver'
