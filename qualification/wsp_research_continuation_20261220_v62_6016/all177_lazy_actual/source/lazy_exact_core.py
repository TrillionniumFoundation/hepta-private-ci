"""Ungrouped fixed two-parent envelope planner; no scientific work on import."""
from fractions import Fraction as F
import math

LAWS = ('independent', 'learned')
TERMINAL = (0, 4, 5)
ZERO = F(0)
SAME_ACTION = 1
AUTO_E6_NONNEGATIVE_DELTA = 2
AUTO_R3_NONPOSITIVE_DELTA = 3
NUMERIC_GAMMA = 4
NOT_REQUESTED_E6_ADMITTED = 5
KEEP_SAME_ACTION = 1
KEEP_E6 = 2
RESTORE_R3 = 3
TWO_PARENT_SUFFICIENT_CONFLICT = 4


def need(ok, message):
    if not ok:
        raise ValueError(message)


class Accounting:
    def __init__(self, limits, poll):
        self.limits = limits
        self.poll = poll
        self.counts = {}
        self.maxbits = {}

    def hit(self, name, n=1, cap=None):
        need(type(n) is int and n >= 0, 'nonnegative named count')
        next_count = self.counts.get(name, 0) + n
        if cap is not None:
            need(next_count <= self.limits[cap], 'operation cap: ' + name)
        self.counts[name] = next_count

    def fraction(self, x, stage):
        need(type(x) is F, 'exact Fraction object')
        bits = [abs(x.numerator).bit_length(), x.denominator.bit_length()]
        m = self.maxbits.setdefault(stage, [0, 0])
        m[0], m[1] = max(m[0], bits[0]), max(m[1], bits[1])
        need(x.denominator > 0 and max(bits) <= self.limits['normalized_fraction_bits'],
             'normalized rational width cap')
        return x

    def sub(self, x, y, stage):
        self.hit('fraction_subtractions')
        return self.fraction(x - y, stage)

    def add(self, x, y, stage):
        self.hit('fraction_additions')
        return self.fraction(x + y, stage)

    def mul(self, x, y, stage):
        self.hit('fraction_multiplications')
        return self.fraction(x * y, stage)

    def div(self, x, y, stage):
        self.hit('fraction_divisions')
        return self.fraction(x / y, stage)

    def sign(self, x):
        self.hit('delta_sign_classifications')
        return (x > 0) - (x < 0)


def parse_saved_values(obj, case_id, arm, law, n, account):
    need(type(obj) is dict and obj['case_id'] == case_id and obj['arm'] == arm
         and obj['law'] == law and obj['root'] == 0, 'saved value semantic identity')
    values = obj['values_exact']
    need(type(values) is list and len(values) == n, 'complete saved value vector')
    out = []
    for text in values:
        need(type(text) is str and 0 < len(text) <= 8194, 'bounded rational spelling')
        parts = text.split('/')
        need(len(parts) in (1, 2), 'original integer or rational value')
        for j, p in enumerate(parts):
            q = p[1:] if j == 0 and p.startswith('-') else p
            need(0 < len(q) <= 4096 and q.isascii() and q.isdecimal(),
                 'bounded decimal integer')
        value = account.fraction(F(text), 'saved_value')
        need(str(value) == text, 'original canonical Fraction spelling')
        account.hit('saved_value_fraction_parses', cap='saved_value_fraction_parses')
        out.append(value)
    return out


def selected_probability_row(raw, law, i, action, account):
    """Use exactly the original JSON -> F64 -> Fraction, then normalization."""
    states, masks = raw['states'], raw['masks']
    n = len(states)
    need(type(action) is int and 0 <= action < 6 and masks[i][action],
         'legal selected parent action')
    if action in TERMINAL:
        account.hit('numeric_gamma_terminal_zero_rows')
        return ()
    row = raw['raw_laws'][law]['edges'][i][action - 1]
    need(type(row) is list and 0 < len(row) <= 64, 'bounded selected edge row')
    account.hit('selected_probability_rows_normalized')
    account.hit('selected_edge_items', len(row), cap='selected_edge_items')
    account.counts['maximum_selected_outdegree'] = max(
        account.counts.get('maximum_selected_outdegree', 0), len(row))
    words, total = [], ZERO
    for item in row:
        need(type(item) is list and len(item) == 3, 'probability/child/fee layout')
        p, child, _fee = item
        need(type(child) is int and i < child < n
             and states[child]['tick'] == states[i]['tick'] + 1,
             'strict selected child and clock')
        need(type(p) in (int, float) and math.isfinite(p), 'finite stored mass')
        f = float(p)
        need(type(p) is not int or int(f) == p, 'exact stored integer conversion')
        p = account.fraction(F(f), 'probability_word')
        account.hit('probability_F64_to_Fraction')
        need(p >= ZERO, 'nonnegative original mass')
        total = account.add(total, p, 'probability_sum')
        words.append((p, child))
    need(total > ZERO, 'positive original selected row mass')
    # Rewards and fees cancel in the Gamma identity. Their original bytes and
    # original full-graph producer validation remain bound; no new fee parse.
    return tuple((account.div(p, total, 'normalized_probability'), child)
                 for p, child in words)


def numeric_gamma(raw, law, i, action, delta, parent, account):
    need(parent in (0, 1), 'R3/e6 parent index')
    account.poll()
    account.hit('numeric_gamma_rows', cap='numeric_gamma_rows')
    account.hit('numeric_gamma_R3' if parent == 0 else 'numeric_gamma_e6')
    row = selected_probability_row(raw, law, i, action, account)
    total = ZERO
    for p, child in row:
        account.hit('gamma_child_positive_or_negative_part')
        part = max(delta[child], ZERO) if parent == 0 else min(delta[child], ZERO)
        term = account.mul(p, part, 'gamma_product')
        total = account.add(total, term, 'gamma_accumulator')
    local = max(delta[i], ZERO) if parent == 0 else min(delta[i], ZERO)
    account.hit('gamma_local_positive_or_negative_part')
    gamma = (account.sub(total, local, 'gamma') if parent == 0
             else account.sub(local, total, 'gamma'))
    account.hit('numeric_gamma_sign_comparisons')
    # Hex preserves exact reduced integers without a decimal-string limit.
    exact = [format(gamma.numerator, 'x'), format(gamma.denominator, 'x')]
    return [NUMERIC_GAMMA, gamma >= ZERO, exact]


def plan_world(raw, case, actions0, actions1, value_objects, account, write_row):
    """Emit each original state once. This is neither policy DP nor grouping."""
    n, case_id = case['states'], case['case_id']
    need(type(n) is int and 0 < n <= 25000 and case['root'] == 0, 'case metadata')
    need(type(raw) is dict and set(raw) == {'states', 'masks', 'public', 'root', 'raw_laws'},
         'complete original world schema')
    need(raw['root'] == 0 and raw['public']['id'] == case['public_id'], 'world identity')
    need(len(raw['states']) == len(raw['masks']) == n and set(raw['raw_laws']) == set(LAWS),
         'whole world state and law axes')
    need(type(actions0) is bytes and type(actions1) is bytes
         and len(actions0) == len(actions1) == n, 'whole original action words')
    for law in LAWS:
        graph = raw['raw_laws'][law]
        need(set(graph) == {'posterior', 'terminal_rewards', 'edges', 'probability_sum_error_max'}
             and len(graph['posterior']) == len(graph['terminal_rewards']) == len(graph['edges']) == n,
             'original raw law axes')
    for i in range(n):
        if i % 128 == 0:
            account.poll()
        tick, mask = raw['states'][i]['tick'], raw['masks'][i]
        need(type(tick) is int and 0 <= tick <= 6, 'original DAG clock domain')
        need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask)
             and any(mask), 'complete original mask')
        need(actions0[i] < 6 and actions1[i] < 6 and mask[actions0[i]] and mask[actions1[i]],
             'both saved legal actions')
        account.hit('state_mask_and_action_bindings')
    values, deltas, signs = {}, {}, {}
    for law in LAWS:
        v0 = parse_saved_values(value_objects['r3'][law], case_id, 'reference_r3', law, n, account)
        v1 = parse_saved_values(value_objects['e6'][law], case_id, 'support1_candidate', law, n, account)
        values[law] = (v0, v1)
        deltas[law], signs[law] = [], []
        for i in range(n):
            if i % 128 == 0:
                account.poll()
            d = account.sub(v1[i], v0[i], 'saved_value_delta')
            account.hit('saved_value_delta_subtractions', cap='saved_value_delta_subtractions')
            deltas[law].append(d)
            signs[law].append(account.sign(d))
    local = {'states': n, 'same_action': 0, 'different_action': 0, 'kept_e6': 0,
             'restored_R3': 0, 'two_parent_sufficient_conflicts': 0,
             'negative_delta_states': {law: 0 for law in LAWS},
             'negative_delta_union': 0, 'changed_action_negative_union': 0,
             'proof_records': 0, 'numeric_gamma_records': 0, 'unrequested_records': 0}
    chosen = bytearray()
    for i in range(n):
        account.poll()
        a0, a1 = actions0[i], actions1[i]
        sign = [signs[law][i] for law in LAWS]
        for k, law in enumerate(LAWS):
            local['negative_delta_states'][law] += int(sign[k] < 0)
        negative = any(x < 0 for x in sign)
        local['negative_delta_union'] += int(negative)
        g0, g1 = [], []
        if a0 == a1:
            local['same_action'] += 1
            if a0 in TERMINAL:
                need(sign == [0, 0], 'same terminal action implies equal saved values')
                account.hit('same_terminal_delta_equality_checks', 2)
            g0 = [[SAME_ACTION, True, None] for _ in LAWS]
            g1 = [[SAME_ACTION, True, None] for _ in LAWS]
            action, reason = a1, KEEP_SAME_ACTION
        else:
            local['different_action'] += 1
            local['changed_action_negative_union'] += int(negative)
            for k, law in enumerate(LAWS):
                g1.append([AUTO_E6_NONNEGATIVE_DELTA, True, None] if sign[k] >= 0 else
                          numeric_gamma(raw, law, i, a1, deltas[law], 1, account))
            if all(x[1] for x in g1):
                g0 = [[NOT_REQUESTED_E6_ADMITTED, None, None] for _ in LAWS]
                action, reason = a1, KEEP_E6
            else:
                for k, law in enumerate(LAWS):
                    g0.append([AUTO_R3_NONPOSITIVE_DELTA, True, None] if sign[k] <= 0 else
                              numeric_gamma(raw, law, i, a0, deltas[law], 0, account))
                if all(x[1] for x in g0):
                    action, reason = a0, RESTORE_R3
                else:
                    action, reason = 255, TWO_PARENT_SUFFICIENT_CONFLICT
        if action == a1:
            local['kept_e6'] += 1
        elif action == 255:
            local['two_parent_sufficient_conflicts'] += 1
        else:
            local['restored_R3'] += 1
        for record in g0 + g1:
            key = ('numeric_gamma_records' if record[0] == NUMERIC_GAMMA else
                   'unrequested_records' if record[0] == NOT_REQUESTED_E6_ADMITTED else 'proof_records')
            local[key] += 1
        write_row([i, a0, a1, *sign, action, reason, g0, g1])
        chosen.append(action)
        account.hit('state_plan_rows_completed', cap='state_plan_rows_completed')
    local['root_saved_values_hex'] = {
        law: [[format(x[0].numerator, 'x'), format(x[0].denominator, 'x')]
              for x in (values[law][0], values[law][1])] for law in LAWS}
    local['root_delta_hex'] = {law: [format(deltas[law][0].numerator, 'x'),
                                    format(deltas[law][0].denominator, 'x')] for law in LAWS}
    local['root_selected_action_or_255'] = chosen[0]
    local['complete_two_parent_sufficient_plan'] = local['two_parent_sufficient_conflicts'] == 0
    need(local['kept_e6'] + local['restored_R3'] + local['two_parent_sufficient_conflicts'] == n,
         'complete disjoint state decision partition')
    return bytes(chosen), local
