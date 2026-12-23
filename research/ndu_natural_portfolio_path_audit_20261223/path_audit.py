"""Expand complete conditional-graph paths, then fold their terminal masses."""
from fractions import Fraction as F

from path_audit_model import ACTIONS, Model, bounded, canonical, digest, keys, need, pair, rational, sha

MAX_TERMINAL_PATHS = 10824


def encode(value):
    if type(value) is F:
        return pair(value)
    if type(value) in (tuple, list):
        return [encode(item) for item in value]
    if type(value) is dict:
        need(all(type(key) is str for key in value), 'String evidence keys')
        return {key: encode(item) for key, item in value.items()}
    need(value is None or type(value) in (str, int, bool), 'No float in exact path evidence')
    return value


def read_policy(model, saved):
    need(type(model) is Model, 'Independent decoded model type')
    keys(saved, ('model_identity', 'rows'), 'count policy')
    need(saved['model_identity'] == model.identity and type(saved['rows']) is list
         and len(saved['rows']) == len(model.nodes), 'Policy binds this whole model and every state')
    rows = {}
    for row in saved['rows']:
        need(type(row) is list and len(row) == 2 and digest(row[0]) and row[0] not in rows
             and type(row[1]) is list and len(row[1]) == 5
             and all(type(value) is int and 1 <= value <= 12 for value in row[1])
             and sum(row[1]) == 16, 'Unique five-action positive integer count row')
        rows[row[0]] = tuple(row[1])
    need(set(rows) == {node.key for node in model.nodes}, 'No unknown or missing public state policy')
    return rows


def complete_paths(model, choices):
    """No global state accumulation is used while constructing paths."""
    need(type(model) is Model and set(choices) == {node.key for node in model.nodes}, 'Complete fixed graph choice map')
    menu = {(kernel.state, kernel.action): kernel for kernel in model.kernels}
    roots = tuple(sorted(model.roots))
    terminal_order = tuple(sorted(leaf.key for leaf in model.terminals))
    terminal_index = {key: index for index, key in enumerate(terminal_order)}
    paths = []

    def descend(root_index, state, mass, steps):
        need(len(steps) < 2 and mass > 0, 'Two-decision finite path depth')
        for action_index, action in enumerate(ACTIONS):
            action_mass = bounded(mass * F(choices[state][action_index], 16))
            for atom_index, atom in enumerate(menu[state, action].atoms):
                probability = bounded(action_mass * atom.probability)
                extended = steps + ((action_index, atom_index),)
                if atom.terminal is not None:
                    need(len(paths) < MAX_TERMINAL_PATHS, 'Prospective complete-path count cap')
                    paths.append((root_index, extended, terminal_index[atom.terminal], probability))
                else:
                    descend(root_index, atom.successor, probability, extended)

    for root_index, (state, mass) in enumerate(roots):
        descend(root_index, state, mass, ())
    need(paths and sum(row[3] for row in paths) == 1, 'The complete path law is normalized')
    return roots, terminal_order, tuple(paths)


def fold_paths(model, roots, terminal_order, paths):
    """Only after enumeration: sum each complete path at all its visited nodes."""
    nodes = {node.key: node for node in model.nodes}
    leaves = {leaf.key: leaf for leaf in model.terminals}
    menu = {(kernel.state, kernel.action): kernel for kernel in model.kernels}
    states = {key: F(0) for key in nodes}
    occupancy = {(key, action): F(0) for key in nodes for action in ACTIONS}
    terminals = {key: F(0) for key in leaves}
    covered = set()
    for root_index, steps, terminal_index, mass in paths:
        state = roots[root_index][0]
        terminal = terminal_order[terminal_index]
        terminals[terminal] += mass
        for position, (action_index, atom_index) in enumerate(steps):
            action = ACTIONS[action_index]
            atom = menu[state, action].atoms[atom_index]
            states[state] += mass
            occupancy[state, action] += mass
            covered.add((state, action, atom_index))
            if atom.terminal is None:
                need(position + 1 < len(steps), 'Nonterminal path has its complete continuation')
                state = atom.successor
            else:
                need(position + 1 == len(steps) and atom.terminal == terminal, 'Exactly the declared terminal branch')
    need(covered == {(row.state, row.action, index) for row in model.kernels for index in range(len(row.atoms))},
         'Every saved conditional atom participates in the complete expansion')
    need(all(0 < value <= 1 for value in states.values()) and all(0 < value <= 1 for value in terminals.values())
         and sum(terminals.values()) == 1, 'Positive complete physical visit and terminal probabilities')
    for key, value in states.items():
        need(sum(occupancy[key, action] for action in ACTIONS) == value, 'Action occupancy sums to its visit probability')
    quality = tuple(sum(terminals[key] * leaves[key].quality[mode] for key in leaves) for mode in range(4))
    depths = tuple(sum((terminals[key] for key in leaves if leaves[key].depth == depth), F(0)) for depth in range(3))
    metrics = dict(
        failure_mass=sum((terminals[key] for key in leaves if not leaves[key].completed), F(0)),
        modal_means=quality,
        joint_quality=sum(terminals[key] * (sum(leaves[key].quality)/8 + min(leaves[key].quality)/2) for key in leaves),
        fee=sum(terminals[key] * leaves[key].fee for key in leaves),
        reward=sum(terminals[key] * leaves[key].reward for key in leaves),
        depth_masses=depths, explicit_stop_mass=depths[0] + depths[1], phase_compute_in_fee=False)
    order = tuple(sorted(model.nodes, key=lambda node: (-node.remaining, node.key)))
    projection = dict(
        occupancy=tuple((node.key, action, bounded(occupancy[node.key, action])) for node in order for action in ACTIONS),
        state_mass=tuple((key, bounded(value)) for key, value in sorted(states.items())),
        terminal_mass=tuple((key, bounded(value)) for key, value in sorted(terminals.items())),
        metrics=metrics)
    return projection, len(covered)


def read_projection(model, saved):
    keys(saved, ('occupancy', 'state_mass', 'terminal_mass', 'metrics'), 'saved projection')
    decoded = {}
    for field, length in (('occupancy', 5 * len(model.nodes)), ('state_mass', len(model.nodes)),
                          ('terminal_mass', len(model.terminals))):
        rows = saved[field]
        need(type(rows) is list and len(rows) == length, 'Complete saved ' + field)
        result, seen = [], set()
        for row in rows:
            width = 3 if field == 'occupancy' else 2
            need(type(row) is list and len(row) == width and type(row[0]) is str, 'Exact saved projection row')
            if width == 3:
                need(type(row[1]) is str and row[1] in ACTIONS, 'Known saved occupancy action')
                key = (row[0], row[1])
            else:
                key = row[0]
            need(key not in seen, 'No duplicate saved projection locator')
            seen.add(key)
            mass = rational(row[-1], 0, 1)
            need(mass > 0, 'Every positive-support saved projection entry is positive')
            result.append(tuple(row[:-1]) + (mass,))
        decoded[field] = tuple(result)
    metrics = saved['metrics']
    keys(metrics, ('failure_mass', 'modal_means', 'joint_quality', 'fee', 'reward',
                   'depth_masses', 'explicit_stop_mass', 'phase_compute_in_fee'), 'saved physical metrics')
    need(metrics['phase_compute_in_fee'] is False, 'Original fee excludes phase computation')
    values = {'phase_compute_in_fee': False}
    for field in ('failure_mass', 'joint_quality', 'fee', 'reward', 'explicit_stop_mass'):
        values[field] = rational(metrics[field], -1 if field == 'reward' else 0, 1)
    for field, length in (('modal_means', 4), ('depth_masses', 3)):
        need(type(metrics[field]) is list and len(metrics[field]) == length, 'Complete saved metric vector')
        values[field] = tuple(rational(value, 0, 1) for value in metrics[field])
    decoded['metrics'] = values
    return decoded


def audit_projection(model, policy, saved_projection, *, baseline):
    need(type(baseline) is bool, 'Explicit original or candidate role')
    choices = read_policy(model, policy)
    if baseline:
        menu = {(row.state, row.action): row for row in model.kernels}
        need(all(choices[state] == tuple(menu[state, action].original_units for action in ACTIONS) for state in choices),
             'Baseline is exactly the retained original actor')
    roots, terminal_order, paths = complete_paths(model, choices)
    recomputed, atom_count = fold_paths(model, roots, terminal_order, paths)
    stored = read_projection(model, saved_projection)
    for field in ('state_mass', 'occupancy', 'terminal_mass', 'metrics'):
        need(stored[field] == recomputed[field], 'Independent complete-path equality: ' + field)
    if baseline:
        need(dict(recomputed['terminal_mass']) == dict(model.original_projection),
             'Every original actor source mass independently reproduced')
    return encode(dict(
        schema='fixed-public-conditional-graph-path-proof-v1', passed=True,
        role='baseline' if baseline else 'free_candidate', model_identity=model.identity,
        policy_identity=sha(canonical(policy)), root_order=tuple(key for key, _mass in roots),
        terminal_order=terminal_order, paths=paths, complete_terminal_paths=len(paths),
        conditional_atoms_covered=atom_count, public_states=len(model.nodes), terminal_sources=len(model.terminals),
        recomputed_projection=recomputed, exact_equality_without_numeric_tolerance=True,
        propagation='enumerate complete root/action/atom paths first; fold only terminal path masses afterwards',
        source_occurrence_trajectory_reconstruction_claimed=False,
        independent_optimizer_proof=False, CE_enclosure_recomputed=False,
        neural_or_codec_execution=False, original_artifact_gate_replaced=False))
