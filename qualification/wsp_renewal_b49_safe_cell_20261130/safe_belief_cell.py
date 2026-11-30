"""One preselected exact-H sign class inside a payoff-safe convex proxy cell.

This is a proposal construction. Only complete original F64 policy/value replay
and the serialized exact shared ball can admit a candidate.
"""
from fractions import Fraction
import hashlib
import numpy as np
from reference import original_belief_cell as original

TERMINAL = original.TERMINAL
MARGIN = original.MARGIN
MAX_ROWS = original.MAX_ROWS
charge = original.charge
finite = original.finite
checked = original.checked
selected = original.selected
value_gate = original.value_gate


def choose_class(worlds, work, budget):
    """First original-world/row occupied wrong submit; never try another target."""
    if work.get('target_selections_attempted', 0):
        raise RuntimeError('one deterministic target selection per parent')
    charge(work, 'target_selections_attempted')
    if not isinstance(worlds, list) or not 1 <= len(worlds) <= 32:
        raise ValueError('fixed ordered world list')
    actions = []
    for world in worlds:
        budget(); h, scores, masks, terminal, occupancy = (
            world[k] for k in ('hidden', 'scores', 'masks', 'terminal', 'occupancy'))
        checked(scores, masks, terminal); n = len(scores)
        finite(h, (n, 49)); finite(occupancy, (n,))
        if n == 0 or np.any(abs(h) > 1) or not np.all(h[:, 48] == 1) or np.any(occupancy < 0):
            raise ValueError('complete original H49 and nonnegative occupancy')
        actions.append(selected(scores, masks))
    target = None
    for ordinal, world in enumerate(worlds):
        for node, action in enumerate(actions[ordinal]):
            budget(); charge(work, 'target_rows_examined')
            reward = float(world['terminal'][node, action])
            if action in (4, 5) and reward < 0 and world['occupancy'][node] > 0:
                target = dict(ordinal=ordinal, node=node, old_action=int(action),
                              old_reward=reward, occupancy_hex=float(world['occupancy'][node]).hex(),
                              direction=1 if world['terminal'][node, 5] > 0 else -1)
                break
        if target is not None:
            break
    masks = [np.zeros(len(w['hidden']), dtype=bool) for w in worlds]
    if target is None:
        charge(work, 'target_selections_completed')
        return dict(status='KEEP_NO_OCCUPIED_WRONG_SUBMIT', target=None, equivalent=[], conflicts=[],
                    new_worlds=0, numerical_proposal_calls=0), masks
    raw = worlds[target['ordinal']]['hidden'][target['node']].tobytes()
    target['H49_word_sha256'] = hashlib.sha256(raw).hexdigest()
    equivalents, conflicts = [], []
    for ordinal, world in enumerate(worlds):
        for node, h in enumerate(world['hidden']):
            budget(); charge(work, 'exact_H_class_rows_examined')
            if h.tobytes() != raw:
                continue
            action = int(actions[ordinal][node]); truth = float(world['terminal'][node, 5])
            reward = float(world['terminal'][node, action])
            row = dict(ordinal=ordinal, node=node, old_action=action, old_reward=reward,
                       terminal=action in TERMINAL, chosen_for_flip=False)
            if action in (4, 5) and reward < 0:
                row['chosen_for_flip'] = True; masks[ordinal][node] = True
                if (1 if truth > 0 else -1) != target['direction']:
                    conflicts.append(dict(**row, reason='WRONG_SUBMITS_REQUIRE_OPPOSITE_AFFINE_SIGNS'))
            elif action in TERMINAL and truth * target['direction'] < 0:
                conflicts.append(dict(**row, reason='OPPOSITE_TRUTH_POSITIVE_OR_STOP_PAYOFF_MUST_BE_PROTECTED'))
            equivalents.append(row)
    charge(work, 'exact_H_class_members', len(equivalents))
    charge(work, 'wrong_terminal_class_members', sum(int(m.sum()) for m in masks))
    charge(work, 'target_selections_completed')
    return dict(status='ABSTAIN_TARGET_PROXY_SIGN_ALIAS_CONFLICT' if conflicts else 'ONE_CLASS_SELECTED',
                target=target, equivalent=equivalents, conflicts=conflicts,
                equality='exact original little-endian49-word bytes; no approximate clustering',
                conflict_scope='opposite strict signs in this shared affine proxy cell; not global F64 family infeasibility'), masks


def build_world(hidden, parent, keep, masks, terminal, must_flip, work, budget):
    checked(keep, masks, terminal); n = len(keep)
    finite(hidden, (n, 49)); finite(parent, (4, 49))
    if (not isinstance(must_flip, np.ndarray) or must_flip.dtype != np.dtype(bool)
            or must_flip.shape != (n,) or np.any(abs(hidden) > 1) or not np.all(hidden[:, 48] == 1)):
        raise ValueError('fixed target mask and original H49')
    old = selected(keep, masks)
    maxima = np.where(masks[:, 1:4], keep[:, 1:4], -np.inf).max(axis=1)
    parent_rational = [Fraction.from_float(float(v)) for v in parent[3]]
    rows, rhs, identities = [], [], []
    for node in range(n):
        budget(); action, m = int(old[node]), float(maxima[node]); pending = []
        truth = float(terminal[node, 5]); reward = float(terminal[node, action])
        if must_flip[node] and not (action in (4, 5) and reward < 0):
            raise ValueError('only original wrong-submit target class may be forced')
        if action not in TERMINAL:
            if m <= 0:
                raise ArithmeticError('original continuation contradicts STOP tie')
            if m < 1:
                threshold = original.threshold(m, work)
                interior = threshold - min(MARGIN, threshold / 2)
                pending = [(1, -interior, 'CONTINUE_LOWER'), (-1, -interior, 'CONTINUE_UPPER')]
        else:
            if m >= 1:
                raise ArithmeticError('terminal cannot beat earlier bounded continuation')
            if must_flip[node]:
                direction = 1 if truth > 0 else -1
                pending = [(direction, original.threshold(max(0.0, m), work) + MARGIN, 'SELECTED_CLASS_CORRECT_SUBMIT')]
            elif action == 0:
                if m > 0:
                    raise ArithmeticError('STOP cannot beat positive continuation')
                if truth != 0:
                    pending = [(1 if truth > 0 else -1, 0.0, 'STOP_NONNEGATIVE_PAYOFF')]
            elif reward > 0:
                direction = 1 if action == 5 else -1
                pending = [(direction, original.threshold(max(0.0, m), work) + MARGIN, 'PRESERVE_POSITIVE_PAYOFF')]
            elif m > 0:
                # One lobe of the true two-lobe terminal-safe union is chosen.
                direction = 1 if action == 5 else -1
                pending = [(direction, original.threshold(m, work) + MARGIN, 'UNSELECTED_TERMINAL_OLD_SIDE')]
        if not pending:
            charge(work, 'safe_states_without_proxy_rows'); continue
        anchor = sum((Fraction.from_float(float(v)) * b for v, b in zip(hidden[node], parent_rational)), Fraction(0))
        charge(work, 'exact_anchor_dots_completed'); charge(work, 'exact_anchor_product_words', 49)
        for sign, lower, kind in pending:
            rows.append(sign * hidden[node])
            rhs.append(original.ceil_f64(Fraction.from_float(lower) - sign * anchor))
            identities.append(dict(node=node, kind=kind, sign=sign, recorded_logit_lower=lower))
            if len(rows) > MAX_ROWS:
                raise ValueError('fixed row cap')
    charge(work, 'constraint_rows_completed', len(rhs))
    return np.asarray(rows, dtype='<f8').reshape(-1, 49), np.asarray(rhs, dtype='<f8'), identities


def policy_gate(keep, candidate, masks, terminal, must_flip):
    checked(keep, masks, terminal); checked(candidate, masks, terminal)
    if must_flip.dtype != np.dtype(bool) or must_flip.shape != (len(keep),):
        raise ValueError('exact selected-class mask')
    old, new = selected(keep, masks), selected(candidate, masks)
    old_term, new_term = np.isin(old, TERMINAL), np.isin(new, TERMINAL)
    q_unchanged = keep[:, :4].tobytes() == candidate[:, :4].tobytes()
    same_class = old_term == new_term
    same_continue = np.where(old_term, True, old == new)
    old_reward = terminal[np.arange(len(old)), old]
    new_reward = terminal[np.arange(len(new)), new]
    dominates = (~old_term) | (new_term & (new_reward >= old_reward))
    target_valid = (~must_flip) | (old_term & (old_reward < 0))
    fixed = (~must_flip) | (new_term & (new_reward == terminal[:, TERMINAL].max(axis=1)))
    good = same_class & same_continue & dominates & target_valid & fixed
    return dict(passed=bool(q_unchanged and np.all(good)), Q_STOP_score_words_unchanged=q_unchanged,
                same_terminal_class=bool(np.all(same_class)), same_continuation_actions=bool(np.all(same_continue)),
                terminal_payoff_nondecrease=bool(np.all(dominates)), selected_class_correct=bool(np.all(fixed & target_valid)),
                wrong_state_indices=np.flatnonzero(~good).tolist(),
                original_STOP_actions_changed=int(np.count_nonzero((old == 0) & (new != 0))),
                unselected_wrong_terminals_need_not_be_correct=True)
