"""Exact support separation; no exponential, Bellman, path fold or ML call.

The caller pins the independent decoder before importing this module. The public
entry re-decodes externally bound original bytes, not an arbitrary Model object.
"""
from fractions import Fraction

from path_audit_model import ACTIONS, bounded, canonical, keys, need, pair, read_model, sha

DECODER_SHA256 = '3c9522b6f17755c75cbf12996fd8af6151d816edd15638c6fb94b340af3e6dba'
MAX_OUTPUT_BYTES = 1024 * 1024


def analyse_bytes(raw, model_sha256, saved_policy, *, allow_synthetic=False):
    """Return a strict sufficient proof or an explicit inconclusive result."""
    model = read_model(raw, model_sha256, allow_synthetic=allow_synthetic)
    keys(saved_policy, ('model_identity', 'rows'), 'comparison count policy')
    need(saved_policy['model_identity'] == model.identity
         and type(saved_policy['rows']) is list
         and len(saved_policy['rows']) == len(model.nodes), 'Policy binds the complete model')
    choices = {}
    for row in saved_policy['rows']:
        need(type(row) is list and len(row) == 2 and type(row[0]) is str
             and row[0] not in choices and type(row[1]) is list and len(row[1]) == 5
             and all(type(v) is int and 1 <= v <= 12 for v in row[1])
             and sum(row[1]) == 16, 'Unique complete positive count16 policy row')
        choices[row[0]] = tuple(row[1])
    need(set(choices) == {node.key for node in model.nodes}, 'No missing or unknown policy state')
    leaves = {leaf.key: leaf for leaf in model.terminals}
    menu = {(kernel.state, kernel.action): kernel for kernel in model.kernels}
    uppers, witnesses, records, all_gaps = {}, {}, [], []
    covered_atoms, covered_terminals = set(), set()
    for node in sorted(model.nodes, key=lambda item: (item.remaining, item.key)):
        action_bounds = []
        stop_lower = stop_witness = None
        for action in ACTIONS:
            best_value = best_path = best_terminal = None
            for atom_index, atom in enumerate(menu[node.key, action].atoms):
                covered_atoms.add((node.key, action, atom_index))
                step = {'state': node.key, 'action': action, 'conditional_atom_index': atom_index}
                if atom.terminal is not None:
                    value = leaves[atom.terminal].reward
                    path, terminal = (step,), atom.terminal
                    covered_terminals.add(terminal)
                else:
                    need(atom.successor in uppers, 'Every successor has lower physical budget')
                    value = uppers[atom.successor]
                    tail, terminal = witnesses[atom.successor]
                    path = (step,) + tail
                need(1 <= len(path) <= node.remaining, 'A complete bounded witness path')
                if best_value is None or value > best_value:
                    best_value, best_path, best_terminal = value, path, terminal
                if action == 'STOP':
                    need(atom.terminal is not None, 'STOP is immediately terminal')
                    if stop_lower is None or value < stop_lower:
                        stop_lower, stop_witness = value, {'path': path, 'terminal': terminal}
            need(type(best_value) is Fraction, 'Every action has a reachable terminal')
            action_bounds.append({'action': action, 'upper': pair(best_value),
                                  'path': best_path, 'terminal': best_terminal})
        need(type(stop_lower) is Fraction, 'A complete STOP lower bound')
        selected = max(action_bounds, key=lambda row: Fraction(*map(int, row['upper'])))
        uppers[node.key] = Fraction(*map(int, selected['upper']))
        witnesses[node.key] = (selected['path'], selected['terminal'])
        gaps = []
        for row in action_bounds[:-1]:
            margin = bounded(stop_lower - Fraction(*map(int, row['upper'])))
            all_gaps.append(margin)
            gaps.append({'action': row['action'], 'stop_lower_minus_action_upper': pair(margin)})
        minimum = min(Fraction(*map(int, row['stop_lower_minus_action_upper'])) for row in gaps)
        records.append({'state': node.key, 'remaining': node.remaining,
                        'stop_lower': pair(stop_lower), 'stop_lower_witness': stop_witness,
                        'all_action_upper_bounds': action_bounds, 'refinement_margins': gaps,
                        'minimum_margin': pair(minimum), 'strict_stop_dominance': minimum > 0})
    need(covered_atoms == {(row.state, row.action, index)
                          for row in model.kernels for index in range(len(row.atoms))},
         'All complete conditional atoms inspected')
    need(covered_terminals == set(leaves), 'All terminal reward sources inspected')
    proved = all(row['strict_stop_dominance'] for row in records)
    optimum_counts = (1, 1, 1, 1, 12)
    result = {
        'schema': 'exact-public-graph-stop-support-dominance-v1',
        'status': 'strict_stop_dominance_proved' if proved else 'sufficient_condition_inconclusive',
        'model_identity': model.identity, 'model_profile': model.profile,
        'checkpoint_sha256': model.checkpoint, 'batch_prefix': model.prefix,
        'decoder_sha256': DECODER_SHA256, 'comparison_policy_sha256': sha(canonical(saved_policy)),
        'public_states': len(model.nodes), 'conditional_atoms_checked': len(covered_atoms),
        'terminal_rewards_checked': len(covered_terminals), 'refinement_comparisons': len(all_gaps),
        'strictly_dominated_refinement_choices': sum(value > 0 for value in all_gaps),
        'strictly_dominated_states': sum(row['strict_stop_dominance'] for row in records),
        'minimum_support_margin': pair(min(all_gaps)), 'states': records,
        'unique_count16_optimum_when_proved': list(optimum_counts) if proved else None,
        'supplied_policy_is_proved_unique_optimum':
            all(row == optimum_counts for row in choices.values()) if proved else None,
        'all_eta_positive_terminal_CE_when_proved': proved,
        'continuous_floor_one_over_16_same_optimum_when_proved': proved,
        'sufficient_condition_failure_means_suboptimality': False,
        'saved_solver_optimality_or_CE_intervals_used': False,
        'exponential_or_Bellman_or_occupancy_or_ML_evaluated': False,
        'general_recursive_NDU_or_shared_neural_policy_claimed': False,
        'global_quality_constraints_included': False,
        'fee_scope': 'One original complete terminal fee; phase computation remains excluded.',
    }
    need(len(canonical(result)) <= MAX_OUTPUT_BYTES, 'Complete dominance record output cap')
    return result
