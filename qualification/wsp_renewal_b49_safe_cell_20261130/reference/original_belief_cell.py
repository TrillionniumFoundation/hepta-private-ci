"""One numerical B49 proposal; acceptance uses original F64 policies, not logits."""
from fractions import Fraction
import math
import numpy as np

TERMINAL = (0, 4, 5)
MARGIN = 1e-8
MAX_ROWS = 200000


def charge(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def finite(a, shape):
    if not isinstance(a, np.ndarray) or a.dtype != np.dtype('<f8') or a.shape != shape or not np.isfinite(a).all():
        raise ValueError('finite binary64 array and exact shape required')


def selected(scores, masks):
    return np.where(masks, scores, -np.inf).argmax(axis=1)


def checked(scores, masks, terminal):
    n = len(scores)
    finite(scores, (n, 6)); finite(terminal, (n, 6))
    if (not isinstance(masks, np.ndarray) or masks.dtype != np.dtype('bool') or masks.shape != (n, 6)
            or not np.all(masks[:, TERMINAL]) or np.any(scores[:, 0] != 0)
            or np.any(terminal[:, 0] != 0) or np.any(scores[:, 4] != -scores[:, 5])
            or np.any(terminal[:, 4] != -terminal[:, 5])
            or np.any(abs(scores[:, 4:]) > 1) or np.any(abs(terminal[:, 4:]) > 1)):
        raise ValueError('original STOP, legal terminals and antisymmetric bounded pairs required')


def ceil_f64(value):
    answer = float(value)
    if not math.isfinite(answer):
        raise ArithmeticError('finite represented constraint')
    if Fraction.from_float(answer) < value:
        answer = math.nextafter(answer, math.inf)
    if not math.isfinite(answer) or Fraction.from_float(answer) < value:
        raise ArithmeticError('outward constraint conversion')
    return answer


def threshold(m, work):
    if not 0 <= m < 1:
        raise ValueError('finite inverse threshold domain')
    charge(work, 'proposal_log1p_calls', 2)
    return math.log1p(m) - math.log1p(-m)


def build_world(hidden, parent, keep, masks, terminal, work, budget):
    """Conservative rounding for the recorded affine proxy, no exp certificate."""
    checked(keep, masks, terminal)
    n = len(keep); finite(hidden, (n, 49)); finite(parent, (4, 49))
    if not 0 < n <= MAX_ROWS or np.any(abs(hidden) > 1) or not np.all(hidden[:, -1] == 1):
        raise ValueError('bounded original H49 and bias')
    old = selected(keep, masks)
    maxima = np.where(masks[:, 1:4], keep[:, 1:4], -np.inf).max(axis=1)
    parent_rational = [Fraction.from_float(float(v)) for v in parent[3]]
    rows, rhs, identities = [], [], []
    for node in range(n):
        budget(); action, m = int(old[node]), float(maxima[node])
        pending = []
        if action not in TERMINAL:
            if m <= 0:
                raise ArithmeticError('STOP tie contradicts original continuation')
            if m < 1:
                t = threshold(m, work)
                interior = t - min(MARGIN, t / 2)
                pending = [(1, -interior, 'CONTINUE_LOWER'), (-1, -interior, 'CONTINUE_UPPER')]
        else:
            truth = float(terminal[node, 5])
            if truth == 0 and m <= 0:
                charge(work, 'zero_truth_automatic_terminal_states')
                continue
            if m >= 1:
                raise ArithmeticError('bounded terminal could not beat earlier continuation')
            direction = (1 if truth > 0 else -1) if truth != 0 else (1 if action == 5 else -1)
            if truth == 0 and action not in (4, 5):
                raise ArithmeticError('STOP could not beat positive continuation')
            lower = threshold(max(0.0, m), work) + MARGIN
            pending = [(direction, lower, 'CORRECT_TERMINAL')]
        if not pending:
            charge(work, 'automatic_continue_states')
            continue
        anchor = sum((Fraction.from_float(float(v)) * b for v, b in zip(hidden[node], parent_rational)), Fraction(0))
        charge(work, 'exact_anchor_dots_completed')
        charge(work, 'exact_anchor_product_words', 49)
        for sign, lower, kind in pending:
            rows.append(sign * hidden[node])
            rhs.append(ceil_f64(Fraction.from_float(lower) - sign * anchor))
            identities.append(dict(node=node, kind=kind, sign=sign, recorded_logit_lower=lower))
            if len(rows) > MAX_ROWS:
                raise ValueError('fixed constraint row cap')
    matrix = np.asarray(rows, dtype='<f8').reshape(-1, 49)
    bounds = np.asarray(rhs, dtype='<f8')
    charge(work, 'constraint_rows_completed', len(rhs))
    return matrix, bounds, identities


def propose(matrix, rhs, parent, solver, work, budget):
    """One cold solve; no rescaling, retry, margin search or exact optimum claim."""
    finite(parent, (4, 49)); finite(matrix, (len(rhs), 49)); finite(rhs, (len(rhs),))
    if work.get('proposal_calls_attempted', 0):
        raise RuntimeError('one proposal per parent')
    charge(work, 'proposal_calls_attempted'); budget()
    numerical = {}
    work['solver_work'] = numerical
    if len(rhs):
        charge(work, 'numerical_solver_calls_attempted')
        delta, multipliers, report = solver.solve_dual(matrix, rhs, numerical, budget)
        charge(work, 'numerical_solver_calls_completed')
    else:
        delta, multipliers = np.zeros(49), np.zeros(0)
        report = dict(converged=True, status='EMPTY_KEEP', numerical_optimizer_calls=0)
    finite(delta, (49,)); finite(multipliers, (len(rhs),))
    answer = parent.copy()
    with np.errstate(over='raise', invalid='raise'):
        answer[3] = np.where(delta == 0, parent[3], parent[3] + delta)
    finite(answer, (4, 49))
    charge(work, 'proposal_calls_completed')
    return answer, dict(delta=delta, multipliers=multipliers, numerical=report,
        solver_work=numerical, exact_minimum_norm_proved=False,
        affine_proxy_feasibility_implies_f64_policy=False)


def policy_gate(keep, candidate, masks, terminal):
    checked(keep, masks, terminal); checked(candidate, masks, terminal)
    old, new = selected(keep, masks), selected(candidate, masks)
    old_term, new_term = np.isin(old, TERMINAL), np.isin(new, TERMINAL)
    q_unchanged = keep[:, :4].tobytes() == candidate[:, :4].tobytes()
    same_class = old_term == new_term
    same_continue = np.where(old_term, True, old == new)
    old_reward = terminal[np.arange(len(old)), old]
    new_reward = terminal[np.arange(len(new)), new]
    optimum = terminal[:, TERMINAL].max(axis=1)
    dominates = (~old_term) | (new_term & (new_reward >= old_reward))
    correct = (~old_term) | (new_term & (new_reward == optimum))
    good = same_class & same_continue & dominates & correct
    return dict(passed=bool(q_unchanged and np.all(good)), Q_STOP_score_words_unchanged=q_unchanged,
        wrong_state_indices=np.flatnonzero(~good).tolist(), same_terminal_class=bool(np.all(same_class)),
        same_continuation_actions=bool(np.all(same_continue)), terminal_payoff_nondecrease=bool(np.all(dominates)),
        terminal_payoff_optimal=bool(np.all(correct)),
        original_STOP_actions_changed=int(np.count_nonzero((old == 0) & (new != 0))))


def value_gate(old_detail, new_detail, old_report, new_report):
    """Post-evaluation word and ordering checks; not another DP."""
    ov, nv = old_detail['values'], new_detail['values']
    finite(ov, (len(ov),)); finite(nv, (len(ov),))
    finite(old_detail['occupancy'], (len(ov),)); finite(new_detail['occupancy'], (len(ov),))
    if not all(math.isfinite(float(r['expected_expense'])) for r in (old_report, new_report)):
        raise ArithmeticError('finite expense intermediates required')
    same_occ = old_detail['occupancy'].tobytes() == new_detail['occupancy'].tobytes()
    same_fee = float(old_report['expected_expense']).hex() == float(new_report['expected_expense']).hex()
    nondecreasing = bool(np.all(nv >= ov))
    return dict(passed=bool(same_occ and same_fee and nondecreasing),
        occupancy_words_unchanged=same_occ, expense_word_unchanged=same_fee,
        every_stored_F64_value_nondecreasing=nondecreasing,
        negative_value_indices=np.flatnonzero(nv < ov).tolist())
