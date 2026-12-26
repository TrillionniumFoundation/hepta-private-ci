"""One saved-dual proposal, at most one exact pricing DP, fixed-policy PMFs."""
from fractions import Fraction as F
import hashlib

COST = F(1, 100)
ETA = F(1)
BITS = 65536


def need(condition, code):
    if not condition:
        raise ValueError(code)


def checked(x):
    need(type(x) is F, 'RATIONAL_TYPE')
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= BITS,
         'RATIONAL_BITS')
    return x


def validate(nodes, actual=False):
    need(type(nodes) is list and 1 <= len(nodes) <= 396, 'GRAPH_SIZE')
    legal_count = edge_count = 0
    losses = set()
    for i, n in enumerate(nodes):
        need(n['reachable'] is True and type(n['tick']) is int and 0 <= n['tick'] <= 6,
             'NODE_REACH_TIME')
        need(0 <= checked(n['fee']) <= 3 and 0 <= checked(n['positive']) <= 1,
             'NODE_FEE_POSTERIOR')
        need(n['legal'] == tuple(sorted({0, 4, 5} | set(n['edges']))), 'LEGAL_ACTIONS')
        need(set(n['edges']) <= {1, 2, 3}, 'CONTINUATION_ACTIONS')
        need(n['tick'] < 6 or not n['edges'], 'TERMINAL_TIME')
        for action, edges in n['edges'].items():
            need(1 <= len(edges) <= 3, 'BRANCH_COUNT')
            need(sum((checked(p) for p, _ in edges), F()) == 1, 'BRANCH_MASS')
            for p, child in edges:
                need(0 <= p <= 1 and type(child) is int and i < child < len(nodes),
                     'BRANCH_VALUE')
                need(nodes[child]['tick'] == n['tick'] + 1 and nodes[child]['fee'] >= n['fee'],
                     'TICK_FEE_POTENTIAL')
                edge_count += 1
        legal_count += len(n['legal'])
        losses.update(n['fee'] + k for k in (-1, 0, 1))
    need(nodes[0]['tick'] == 0 and nodes[0]['fee'] == 0, 'INITIAL_NODE')
    if actual:
        need((len(nodes), legal_count, edge_count, len(losses)) == (396, 1453, 437, 276),
             'FIXED_GRAPH_COUNTS')
    return {'nodes': len(nodes), 'actions': legal_count, 'edges': edge_count,
            'loss_atoms': len(losses), 'inclusive_call_bound': 7}


def terminal(node, action):
    fee, p = node['fee'], node['positive']
    if action == 0:
        return ((-fee, F(1)),)
    need(action in (4, 5), 'TERMINAL_ACTION')
    win = p if action == 5 else 1-p
    return tuple((r, x) for r, x in ((1-fee, win), (-1-fee, 1-win)) if x)


def scores(node, values, penalty, counts, prefix):
    need(checked(penalty) >= 0, 'NEGATIVE_HINGE_PENALTY')
    out = {}
    for action in node['legal']:
        if action in node['edges']:
            value = -COST
            for p, child in node['edges'][action]:
                value = checked(value + checked(p * values[child]))
                counts[prefix + '_probability_products'] += 1
        else:
            value = -COST
            for reward, p in terminal(node, action):
                utility = checked(reward - penalty * max(-reward-ETA, F()))
                value = checked(value + checked(p * utility))
                counts[prefix + '_probability_products'] += 1
        out[action] = checked(value)
        counts[prefix + '_action_evaluations'] += 1
    return out


def first_max(rows, allowed=None):
    actions = sorted(rows if allowed is None else allowed)
    need(bool(actions) and all(a in rows for a in actions), 'EMPTY_ACTION_FAMILY')
    best = actions[0]
    for a in actions[1:]:
        if rows[a] > rows[best]:
            best = a
    return best


def propose(nodes, potential, penalty, counts):
    need(len(potential) == len(nodes), 'POTENTIAL_SHAPE')
    for v in potential:
        checked(v)
    policy = []
    root_rows = None
    for i, node in enumerate(nodes):
        rows = scores(node, potential, penalty, counts, 'proposal')
        policy.append(first_max(rows, node['edges'] if i == 0 else None))
        if i == 0:
            root_rows = rows
    raw = bytes(policy)
    counts['proposals_completed'] += 1
    return raw, {'root_action': policy[0], 'root_unrestricted_argmax': first_max(root_rows),
                 'root_rows': root_rows, 'policy_sha256': hashlib.sha256(raw).hexdigest()}


def price(nodes, penalty, counts):
    values, policy = [None] * len(nodes), [0] * len(nodes)
    for i in range(len(nodes)-1, -1, -1):
        rows = scores(nodes[i], values, penalty, counts, 'pricing')
        best = first_max(rows)
        values[i], policy[i] = rows[best], best
        counts['pricing_nodes_completed'] += 1
    counts['pricing_DP_completed'] += 1
    return values, bytes(policy)


def certify(nodes, values, policy, penalty, counts):
    need(len(values) == len(policy) == len(nodes), 'BELLMAN_CERTIFICATE_SHAPE')
    for i, node in enumerate(nodes):
        rows = scores(node, values, penalty, counts, 'certificate')
        need(all(v <= values[i] for v in rows.values()), 'BELLMAN_UPPER')
        need(rows[policy[i]] == values[i] and policy[i] == first_max(rows),
             'BELLMAN_ATTAINMENT_TIE')
        counts['Bellman_certificate_nodes_completed'] += 1
    return True


def policy_pmf(nodes, policy, counts):
    need(len(policy) == len(nodes) and all(a in n['legal'] for a, n in zip(policy, nodes)),
         'POLICY_DOMAIN')
    cache = {}
    def visit(i):
        if i in cache:
            return cache[i]
        node, action = nodes[i], policy[i]
        out = {}
        def add(reward, n, probability):
            need(1 <= n <= 7 and -4 <= checked(reward) <= 1, 'JOINT_OUTCOME_RANGE')
            if probability:
                need(checked(probability) > 0, 'JOINT_PROBABILITY')
                key = (reward, n)
                out[key] = checked(out.get(key, F()) + probability)
        if action in node['edges']:
            for p, child in node['edges'][action]:
                if p:
                    for (reward, n), conditional in visit(child).items():
                        add(reward, n+1, checked(p * conditional))
                        counts['PMF_probability_products'] += 1
        else:
            for reward, p in terminal(node, action):
                add(reward, 1, p)
        need(sum(out.values(), F()) == 1 and 1 <= len(out) <= 1932, 'JOINT_MASS_SIZE')
        cache[i] = out
        counts['PMF_nodes_completed'] += 1
        return out
    result = visit(0)
    counts['policy_PMF_completed'] += 1
    return result
