"""Exact deterministic mean/call optimization under a terminal support cap."""
from fractions import Fraction as F


def checked(value):
    assert type(value) is F
    assert abs(value.numerator).bit_length() <= 65536
    assert value.denominator.bit_length() <= 65536
    return value


def permitted(node, cap):
    """Both binary outcomes must satisfy the cap, irrespective of their law."""
    assert type(cap) is F and cap >= 0
    fee = node['fee']
    assert type(fee) is F and fee >= 0
    terminal = {0} if fee <= cap else set()
    if 1 + fee <= cap:
        terminal.update((4, 5))
    return tuple(sorted(terminal | set(node['edges'])))


def validate(nodes, cap):
    assert 1 <= len(nodes) <= 512 and nodes[0]['tick'] == 0
    for index, node in enumerate(nodes):
        assert node['reachable'] is True
        assert type(node['tick']) is int and 0 <= node['tick'] <= 6
        assert type(node['positive']) is F and 0 <= node['positive'] <= 1
        assert set(node['legal']) == {0, 4, 5} | set(node['edges'])
        assert node['legal'] == tuple(sorted(node['legal']))
        assert 0 in permitted(node, cap), 'this contract requires a safe STOP at every node'
        for action, edges in node['edges'].items():
            assert action in (1, 2, 3) and edges
            assert node['tick'] < 6
            assert sum((probability for probability, _ in edges), F(0)) == 1
            for probability, child in edges:
                assert type(probability) is F and 0 <= probability <= 1
                assert type(child) is int and index < child < len(nodes)
                assert nodes[child]['tick'] == node['tick'] + 1
    return True


def feasible_extension(nodes, parent, cap, counts):
    """Complete the already safe root behavior with safe off-path actions."""
    assert len(parent) == len(nodes)
    assert all(type(a) is int and a in n['legal'] for a, n in zip(parent, nodes))
    reachable = {0}
    for index, node in enumerate(nodes):
        if index not in reachable:
            continue
        # Structural reachability deliberately includes zero-probability edges.
        reachable.update(child for _, child in node['edges'].get(parent[index], ()))
        counts['parent_structural_nodes_visited'] += 1
    forbidden = [index for index, (node, action) in enumerate(zip(nodes, parent))
                 if action not in permitted(node, cap)]
    assert not (reachable & set(forbidden)), 'parent root behavior is outside the sufficient domain'
    extension = tuple(0 if index in forbidden else action for index, action in enumerate(parent))
    assert all(action in permitted(node, cap) for action, node in zip(extension, nodes))
    counts['parent_structural_reachability_traversals'] += 1
    return extension, dict(reachable_nodes=len(reachable), changed_off_path_actions=len(forbidden),
                           reachable_action_changes=0)


def solve(nodes, cap, counts):
    """Maximize mean, then minimize inclusive calls, then first action index."""
    counts['lex_optimization_calls_entered'] += 1
    validate(nodes, cap)
    values = [None] * len(nodes)
    policy = [0] * len(nodes)
    root_rows = None
    for index in range(len(nodes) - 1, -1, -1):
        node = nodes[index]
        fee, positive = node['fee'], node['positive']
        rows = {0: (checked(-fee), F(1))}
        allowed = permitted(node, cap)
        if 4 in allowed:
            rows[4] = (checked(1 - 2 * positive - fee), F(1))
            rows[5] = (checked(2 * positive - 1 - fee), F(1))
        for action, edges in node['edges'].items():
            mean, calls = F(0), F(1)
            for probability, child in edges:
                mean = checked(mean + checked(probability * values[child][0]))
                calls = checked(calls + checked(probability * values[child][1]))
                counts['lex_probability_value_products'] += 2
            rows[action] = (mean, calls)
        assert tuple(sorted(rows)) == allowed
        selected = 0
        for action in sorted(rows):
            if (rows[action][0], -rows[action][1]) > (rows[selected][0], -rows[selected][1]):
                selected = action
        values[index] = rows[selected]
        policy[index] = selected
        assert 1 <= values[index][1] <= 7 - node['tick']
        counts['lex_completed_nodes'] += 1
        counts['lex_admissible_action_values'] += len(rows)
        if index == 0:
            root_rows = rows
    counts['lex_complete_optimization_DPs'] += 1
    return dict(values=tuple(values), policy=tuple(policy), root_actions=root_rows)


def atom_support(nodes, cap):
    """Policy-independent output-size bound; no policy is evaluated."""
    atoms = set()
    for node in nodes:
        fee, calls = node['fee'], node['tick'] + 1
        allowed = permitted(node, cap)
        if 0 in allowed:
            atoms.add((-fee, calls))
        if 4 in allowed:
            atoms.update(((1 - fee, calls), (-1 - fee, calls)))
    return atoms
