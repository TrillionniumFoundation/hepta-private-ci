"""SOURCE ONLY: exact rational affine policy partition on finite F32 ranks.

No Actor, model loader, BLAS, threshold experiment, data input or entry point.
This backend proves the declared rational abstraction. It does NOT establish
that a NumPy/BLAS head is monotone or equal to the rational abstraction.
All functions below remain unexecuted in this source-preparation study.
"""
from dataclasses import dataclass
from fractions import Fraction
import f32_coordinate_interval as qualified_rank

READ = 2
MAX_FINITE_MAGNITUDE = 0x7f7fffff
LAST_RANK = 2 * MAX_FINITE_MAGNITUDE
SEMANTICS = 'EXACT_RATIONAL_AFFINE_ABSTRACTION_NOT_ACTUAL_BLAS'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def charge(count, name, cap):
    value = count.get(name, 0) + 1
    need(value <= cap, 'frozen operation cap: ' + name)
    count[name] = value


def valid_rank(rank):
    need(type(rank) is int and 0 <= rank <= LAST_RANK, 'one finite numeric F32 rank')


def rank_word(rank, original_word):
    """Merge numeric zeros; preserve an originally zero word, else choose +0."""
    valid_rank(rank)
    qualified_rank.finite_word_rank(original_word)
    if rank == MAX_FINITE_MAGNITUDE:
        return original_word if (original_word & 0x7fffffff) == 0 else 0
    return qualified_rank.rank_word(rank)


def rank_value(rank, count, cap):
    """Unchanged qualified exact decoder; no float conversion or RN32."""
    valid_rank(rank)
    charge(count, 'F32_rank_value_decodes', cap)
    return qualified_rank.rank_value(rank)


@dataclass(frozen=True)
class AffineRow:
    ordinal: int
    mask: tuple
    alpha: Fraction
    beta: Fraction
    # Six entries: READ must be None; all other entries are exact rationals.
    fixed_scores: tuple


@dataclass(frozen=True)
class Switch:
    rank: int
    state: int
    old_action: int
    new_action: int


@dataclass(frozen=True)
class Cell:
    first_rank: int
    last_rank: int
    # Apply these simultaneous changes before interpreting this cell.
    changes_at_start: tuple


@dataclass(frozen=True)
class Partition:
    semantics: str
    initial_actions: tuple
    cells: tuple
    switches: tuple
    complete_declared_rank_interval: tuple


def prepare_fixed_competitor(row):
    need(type(row) is AffineRow and type(row.ordinal) is int, 'one typed affine row')
    need(type(row.mask) is tuple and len(row.mask) == 6
         and all(type(x) is bool for x in row.mask) and any(row.mask), 'fixed nonempty legal mask')
    need(type(row.alpha) is Fraction and type(row.beta) is Fraction, 'declared exact rational affine coefficients')
    need(type(row.fixed_scores) is tuple and len(row.fixed_scores) == 6
         and row.fixed_scores[READ] is None, 'READ is the only variable score')
    need(all(type(row.fixed_scores[a]) is Fraction for a in range(6) if a != READ),
         'all five constant scores are exact rational inputs to this abstraction')
    legal = [a for a in range(6) if a != READ and row.mask[a]]
    if not legal:
        return None
    # Strict update preserves the first legal index at equality.
    best = legal[0]
    for a in legal[1:]:
        if row.fixed_scores[a] > row.fixed_scores[best]:
            best = a
    return best


def action_at_rank(row, competitor, rank, count, cap):
    charge(count, 'exact_affine_action_queries', cap)
    if not row.mask[READ]:
        need(competitor is not None, 'a legal fixed competitor exists')
        return competitor
    if competitor is None:
        return READ
    z = rank_value(rank, count, cap)
    read = row.alpha + row.beta * z
    other = row.fixed_scores[competitor]
    if read > other or (read == other and READ < competitor):
        return READ
    return competitor


def partition_exact_rational_rows(rows, first_rank, last_rank, count,
                                  maximum_states, maximum_action_queries):
    """Complete rank partition of the declared rational abstraction.

    The per-state monotonicity used here follows from the exact affine formula,
    not from observations of an arbitrary score oracle. No actual BLAS oracle
    is accepted by this interface. Source binding of rows/domain is external.
    """
    valid_rank(first_rank); valid_rank(last_rank)
    need(first_rank <= last_rank, 'nonempty already-qualified F32 structural domain')
    need(type(maximum_states) is int and maximum_states > 0
         and type(maximum_action_queries) is int, 'fixed integer operation capacities')
    need(type(rows) is tuple and 0 < len(rows) <= maximum_states, 'fixed complete state axis')
    need(maximum_action_queries >= 1, 'explicit operation budget')
    initial, switches = [], []
    for ordinal, row in enumerate(rows):
        need(row.ordinal == ordinal, 'complete ordered state identities')
        other = prepare_fixed_competitor(row)
        left_action = action_at_rank(row, other, first_rank, count, maximum_action_queries)
        initial.append(left_action)
        if first_rank == last_rank:
            continue
        right_action = action_at_rank(row, other, last_rank, count, maximum_action_queries)
        if left_action == right_action:
            # For this exact affine row the two end actions imply constancy.
            continue
        need(row.mask[READ] and other is not None and row.beta != 0, 'a genuine affine crossing')
        need({left_action, right_action} == {READ, other}, 'only READ and the fixed competitor')
        low, high, steps = first_rank, last_rank, 0
        while high - low > 1:
            need(steps < 32, 'finite F32 rank bisection maximum')
            middle = (low + high) // 2
            action = action_at_rank(row, other, middle, count, maximum_action_queries)
            need(action in (left_action, right_action), 'two fixed actions')
            if action == left_action:
                low = middle
            else:
                high = middle
            steps += 1
            charge(count, 'exact_affine_threshold_bisection_steps', 32 * maximum_states)
        # low/high are actual retained bracketing observations; no extra query.
        need(high == low + 1, 'adjacent rank policy boundary')
        switches.append(Switch(high, ordinal, left_action, right_action))
    switches.sort(key=lambda item: (item.rank, item.state))
    cells, cursor, changes, position = [], first_rank, (), 0
    while position < len(switches):
        boundary = switches[position].rank
        need(cursor < boundary <= last_rank, 'strict ordered boundary')
        cells.append(Cell(cursor, boundary - 1, changes))
        group = []
        while position < len(switches) and switches[position].rank == boundary:
            group.append(switches[position]); position += 1
        changes, cursor = tuple(group), boundary
    cells.append(Cell(cursor, last_rank, changes))
    need(len(cells) <= len(rows) + 1 and len(switches) <= len(rows), 'proved one-switch bound')
    need(cells[0].first_rank == first_rank and cells[-1].last_rank == last_rank,
         'complete domain endpoints')
    need(all(a.last_rank + 1 == b.first_rank for a, b in zip(cells, cells[1:])),
         'no missing singleton or F32 rank gap')
    return Partition(SEMANTICS, tuple(initial), tuple(cells), tuple(switches),
                     (first_rank, last_rank))


def apply_cell_changes(policy, cell, count, maximum_states):
    """Lossless policy delta only. Does not evaluate a model or a law."""
    need(type(policy) is list and type(cell) is Cell, 'mutable policy plus immutable cell')
    seen = set()
    for switch in cell.changes_at_start:
        need(type(switch) is Switch and switch.state not in seen
             and switch.rank == cell.first_rank, 'one simultaneous fixed change per state')
        need(0 <= switch.state < len(policy) and policy[switch.state] == switch.old_action,
             'actual predecessor policy identity')
        seen.add(switch.state)
    for switch in cell.changes_at_start:
        charge(count, 'policy_state_changes', maximum_states)
        policy[switch.state] = switch.new_action
    return tuple(sorted(seen))
