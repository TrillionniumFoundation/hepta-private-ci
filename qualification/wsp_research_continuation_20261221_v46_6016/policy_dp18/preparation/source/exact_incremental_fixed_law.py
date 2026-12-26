"""SOURCE ONLY: full and incremental exact values on a fixed finite DAG.

Mathematical backend only; does not load source data, models or numeric profiles.
Caller must bind the original law and keep a durable complete journal. These
functions are new DP work if invoked. They have not been invoked here.
"""
from dataclasses import dataclass
from fractions import Fraction

TERMINAL = (0, 4, 5)
CONTINUATION = (1, 2, 3)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def charge(count, name, caps, amount=1):
    need(type(amount) is int and amount >= 0, 'nonnegative count increment')
    next_value = count.get(name, 0) + amount
    need(name in caps and next_value <= caps[name], 'frozen aggregate cap: ' + name)
    count[name] = next_value


@dataclass(frozen=True)
class Edge:
    probability: Fraction
    child: int
    fee: Fraction


@dataclass(frozen=True)
class LawInput:
    source_identity: str
    masks: tuple
    rewards: tuple
    edges: tuple


@dataclass(frozen=True)
class PreparedLaw:
    source_identity: str
    masks: tuple
    rewards: tuple
    edges: tuple
    # Positive-probability predecessors over ALL legal actions. Conservative
    # for every selected policy in this study, and fixed across all cells.
    reverse_all_legal: tuple


@dataclass(frozen=True)
class PolicyChange:
    state: int
    old_action: int
    new_action: int


def prepare_law(raw, maximum_states, count, caps):
    need(type(raw) is LawInput, 'one already source-bound law input')
    need(type(maximum_states) is int and maximum_states > 0, 'fixed positive state capacity')
    need(type(raw.masks) is type(raw.rewards) is type(raw.edges) is tuple,
         'immutable complete law axes')
    need(type(raw.source_identity) is str and raw.source_identity,
         'external original source identity is mandatory, not self-proven')
    n = len(raw.masks)
    need(0 < n <= maximum_states and len(raw.rewards) == len(raw.edges) == n,
         'complete bounded fixed state axis')
    reverse = [set() for _ in range(n)]
    charge(count, 'law_preparation_intents', caps)
    for i in range(n):
        mask, rewards, actions = raw.masks[i], raw.rewards[i], raw.edges[i]
        need(type(mask) is tuple and len(mask) == 6
             and all(type(x) is bool for x in mask) and any(mask), 'nonempty fixed legal mask')
        need(type(rewards) is tuple and len(rewards) == 6
             and all(type(v) is Fraction for v in rewards), 'all original exact rewards')
        need(type(actions) is tuple and len(actions) == 6, 'complete original action axis')
        for action in range(6):
            row = actions[action]
            if action in TERMINAL or not mask[action]:
                need(row is None, 'unchanged terminal/illegal row representation')
                continue
            need(type(row) is tuple and 0 < len(row) <= 64, 'complete bounded legal continuation')
            total = Fraction(0)
            for edge in row:
                need(type(edge) is Edge and type(edge.probability) is Fraction
                     and type(edge.fee) is Fraction, 'exact original normalized edge')
                need(edge.probability >= 0 and edge.fee >= 0
                     and type(edge.child) is int and i < edge.child < n,
                     'nonnegative original law and strict finite DAG')
                total += edge.probability
                if edge.probability > 0:
                    reverse[edge.child].add(i)
                charge(count, 'law_edges_validated', caps)
            need(total == 1, 'exact original normalized mass, not a tolerance')
        charge(count, 'law_states_validated', caps)
    charge(count, 'law_preparation_returns', caps)
    return PreparedLaw(raw.source_identity, raw.masks, raw.rewards, raw.edges,
                       tuple(tuple(sorted(v)) for v in reverse))


def exact_row(law, policy, state, values, count, caps):
    action = policy[state]
    need(type(action) is int and 0 <= action < 6 and law.masks[state][action], 'fixed legal selected action')
    charge(count, 'DP_row_intents', caps)
    if action in TERMINAL:
        value = law.rewards[state][action]
    else:
        value = Fraction(0)
        for edge in law.edges[state][action]:
            value += edge.probability * (values[edge.child] - edge.fee)
            charge(count, 'DP_edge_terms', caps)
    charge(count, 'DP_row_returns', caps)
    return value


def full_seed_values(law, policy, count, caps, journal):
    """One FULL new exact DP, unless a separately qualified saved seed is used."""
    need(type(law) is PreparedLaw and type(policy) is list and len(policy) == len(law.masks),
         'complete fixed policy and prepared law')
    need(callable(journal), 'durable event sink required by eventual execution wrapper')
    charge(count, 'full_DP_intents', caps)
    values = [Fraction(0) for _ in policy]
    for state in range(len(policy) - 1, -1, -1):
        journal({'phase': 'seed_row_intent', 'state': state, 'action': policy[state]})
        value = exact_row(law, policy, state, values, count, caps)
        journal({'phase': 'seed_row_return', 'state': state, 'value': str(value)})
        values[state] = value
    charge(count, 'full_DP_returns', caps)
    return values


def reverse_ancestor_closure(law, changed, count, caps):
    """Includes D and every positive-mass ancestor under any fixed legal action."""
    need(type(law) is PreparedLaw, 'prepared original law')
    closure = set(changed)
    pending = list(changed)
    for state in pending:
        need(type(state) is int and 0 <= state < len(law.masks), 'changed state identity')
    while pending:
        state = pending.pop()
        charge(count, 'ancestor_vertices_processed', caps)
        for parent in law.reverse_all_legal[state]:
            charge(count, 'reverse_edges_inspected', caps)
            if parent not in closure:
                closure.add(parent)
                pending.append(parent)
    return tuple(sorted(closure, reverse=True))


def update_after_cell(law, policy, values, changes, count, caps, journal):
    """Exact equality to a full new DP, conditional on a correct prior values vector.

    Changes are the fixed cell event list. This routine mutates only these
    policy entries and then the reverse ancestor closure. A failure leaves a
    recorded prefix and must NOT be presented as a completed value vector or
    automatically retried. The caller retains the original seed and journals.
    """
    need(type(law) is PreparedLaw and type(policy) is list and type(values) is list
         and len(policy) == len(values) == len(law.masks), 'complete prior policy/value axes')
    need(type(changes) is tuple and callable(journal), 'fixed changes and durable event sink')
    seen = set()
    for change in changes:
        need(type(change) is PolicyChange and change.state not in seen
             and 0 <= change.state < len(policy), 'one change per fixed state')
        need(policy[change.state] == change.old_action
             and type(change.new_action) is int and 0 <= change.new_action < 6
             and law.masks[change.state][change.new_action]
             and change.old_action != change.new_action, 'actual predecessor and legal new action')
        seen.add(change.state)
    closure = reverse_ancestor_closure(law, tuple(sorted(seen)), count, caps)
    journal({'phase': 'cell_policy_and_closure_intent',
             'changes': [(c.state, c.old_action, c.new_action) for c in changes],
             'reverse_topological_closure': list(closure)})
    charge(count, 'incremental_DP_intents', caps)
    for change in changes:
        policy[change.state] = change.new_action
        charge(count, 'policy_changes_applied', caps)
    updates = []
    for state in closure:
        old = values[state]
        need(type(old) is Fraction, 'retained exact prior value')
        journal({'phase': 'incremental_row_intent', 'state': state,
                 'action': policy[state], 'old_value': str(old)})
        new = exact_row(law, policy, state, values, count, caps)
        journal({'phase': 'incremental_row_return', 'state': state, 'value': str(new)})
        values[state] = new
        updates.append((state, old, new))
    charge(count, 'incremental_DP_returns', caps)
    return tuple(updates)
