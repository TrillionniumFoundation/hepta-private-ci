"""Saved-data five-arm analysis: no model, sampler, optimizer or filesystem API.

The caller must bind complete collected G/E/V stages before supplying a world.
Failed prefixes are not eligible inputs. The original confidence family is
kept separate from the additional finite-cohort descriptive comparisons.
"""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
import struct

MODELS = ('e6', 'rn32', 'adam', 'b', 'qb')
LAWS = ('own', 'independent')
PAIRS = (('rn32', 'e6'), ('adam', 'e6'), ('b', 'e6'), ('qb', 'e6'),
         ('rn32', 'adam'), ('b', 'adam'), ('qb', 'adam'), ('qb', 'b'))
ZERO, ONE, RANGE, TAIL = F(0), F(1), F(7, 2), F(1, 20)
F50 = struct.Struct('<50d')
FULL_HEADER = struct.Struct('<4sI')
PROJECTION_HEADER = struct.Struct('<4sI32s32s')
PROJECTION_ROW = struct.Struct('<Bdd')
MAX_BITS = 16384


def need(value, message):
    if not value:
        raise ValueError(message)


def bounded(value):
    need(type(value) is F and abs(value.numerator).bit_length() <= MAX_BITS
         and value.denominator.bit_length() <= MAX_BITS, 'exact rational extent')
    return value


def unpack_exact(value):
    need(type(value) is dict and set(value) == {'n_hex', 'd_hex', 'display_binary64'},
         'original exact scalar schema')
    for key in ('n_hex', 'd_hex'):
        need(type(value[key]) is str and len(value[key]) <= 4100, 'bounded exact scalar text')
    n, d = int(value['n_hex'], 16), int(value['d_hex'], 16)
    need(d > 0, 'positive rational denominator')
    result = bounded(F(n, d))
    need(hex(result.numerator) == value['n_hex'] and hex(result.denominator) == value['d_hex'],
         'original reduced canonical hex rational')
    return result


def exact(value):
    value = bounded(value)
    try:
        display = float(value)
    except OverflowError:
        display = None
    if display is not None and not math.isfinite(display):
        display = None
    return {'n_hex': hex(value.numerator), 'd_hex': hex(value.denominator),
            'display_binary64': display}


class Arithmetic:
    """Count every explicitly performed rational arithmetic operation."""
    def __init__(self, budget, maximum=10000000):
        self.budget, self.maximum = budget, maximum
        self.operations, self.maximum_bits = 0, 0

    def op(self, name, left, right):
        self.operations += 1
        need(self.operations <= self.maximum, 'fixed after-only arithmetic cap')
        if self.operations % 128 == 0:
            self.budget('join_exact_operations', self.operations)
        left, right = bounded(left), bounded(right)
        if name == '+':
            value = left + right
        elif name == '-':
            value = left - right
        elif name == '*':
            value = left * right
        elif name == '/':
            value = left / right
        else:
            raise ValueError('fixed arithmetic operation')
        value = bounded(value)
        self.maximum_bits = max(self.maximum_bits, abs(value.numerator).bit_length(),
                                value.denominator.bit_length())
        return value

    def add(self, a, b):
        return self.op('+', a, b)

    def sub(self, a, b):
        return self.op('-', a, b)

    def mul(self, a, b):
        return self.op('*', a, b)

    def div(self, a, b):
        return self.op('/', a, b)

    def total(self, values):
        result = ZERO
        for value in values:
            result = self.add(result, value)
        return result


def first_legal(scores, mask):
    need(len(scores) == len(mask) == 6 and any(mask)
         and all(type(v) is bool for v in mask), 'full legal action axis')
    answer = None
    for action, legal in enumerate(mask):
        if legal and (answer is None or scores[action] > scores[answer]):
            answer = action
    return answer


def verify_return_projection(full, projection, graph_sha256, masks):
    n = len(masks)
    need(type(full) is bytes and len(full) == FULL_HEADER.size + n * F50.size,
         'all fifty original return words per state')
    need(FULL_HEADER.unpack_from(full) == (b'F50W', n), 'complete full-return header')
    need(type(projection) is bytes and len(projection) == PROJECTION_HEADER.size + n * PROJECTION_ROW.size,
         'complete original projection extent')
    magic, extent, graph_digest, return_digest = PROJECTION_HEADER.unpack_from(projection)
    need(magic == b'VP17' and extent == n and graph_digest.hex() == graph_sha256
         and return_digest == hashlib.sha256(full).digest(), 'projection binds actual G and full returns')
    actions, rows = [], []
    for i, mask in enumerate(masks):
        offset = FULL_HEADER.size + i * F50.size
        raw = full[offset:offset + F50.size]
        values = F50.unpack(raw)
        need(all(math.isfinite(v) for v in values) and 0 <= values[6] <= 1,
             'finite complete actual return')
        action = first_legal(values[:6], mask)
        po = PROJECTION_HEADER.size + i * PROJECTION_ROW.size
        expected = bytes([action]) + raw[8 * action:8 * (action + 1)] + raw[48:56]
        need(projection[po:po + PROJECTION_ROW.size] == expected,
             'every projection action, selected score and belief is exact original word')
        actions.append(action)
        rows.append(raw)
    return actions, rows


def verify_factorial_words(returns, masks):
    n = len(masks)
    need(set(returns) == set(MODELS) and all(len(x) == n for x in returns.values()),
         'complete five-arm word axis')
    counts = {'protected_rows': 0, 'changed_actions': defaultdict(int),
              'joint_novel_action_rows': 0, 'joint_returns_to_parent_after_any_single_change_rows': 0,
              'joint_returns_to_parent_after_both_single_changes_rows': 0}
    table = defaultdict(int)
    for i in range(n):
        p, q, b, qb = (returns[m][i] for m in ('e6', 'rn32', 'b', 'qb'))
        need(p[:8] == q[:8] and p[32:] == q[32:], 'parent/Q protected47 output words')
        need(b[:8] == qb[:8] and b[32:] == qb[32:], 'B/QB protected47 output words')
        need(p[:32] == b[:32], 'parent/B actual Q0..Q3 equal')
        need(q[:32] == qb[:32], 'Q/QB actual Q0..Q3 equal')
        need(p[56:392] == q[56:392] == b[56:392] == qb[56:392],
             'actual mass33 and bank9 all four equal')
        actions = tuple(first_legal(F50.unpack(raw)[:6], masks[i]) for raw in (p, q, b, qb))
        table[actions] += 1
        for name, action in zip(('rn32', 'b', 'qb'), actions[1:]):
            counts['changed_actions'][name] += action != actions[0]
        counts['joint_novel_action_rows'] += actions[3] not in actions[:3]
        counts['joint_returns_to_parent_after_any_single_change_rows'] += (actions[3] == actions[0]
                                            and (actions[1] != actions[0] or actions[2] != actions[0]))
        counts['joint_returns_to_parent_after_both_single_changes_rows'] += (
            actions[3] == actions[0] and actions[1] != actions[0] and actions[2] != actions[0])
        counts['protected_rows'] += 1
    counts['changed_actions'] = dict(counts['changed_actions'])
    counts['all_four_action_contingencies'] = [dict(actions=list(key), states=value)
                                              for key, value in sorted(table.items())]
    return counts


def pmf_statistics(pmf, q):
    need(pmf and len(pmf) <= 65536 and q.total(pmf.values()) == 1,
         'complete saved normalized distribution')
    need(all(F(-5, 2) <= reward <= ONE and mass > 0 for reward, mass in pmf.items()),
         'common finite return support')
    mu = q.total(q.mul(reward, mass) for reward, mass in pmf.items())
    remaining, loss = TAIL, ZERO
    for reward, mass in sorted(pmf.items()):
        take = min(remaining, mass)
        loss = q.add(loss, q.mul(take, -reward))
        remaining = q.sub(remaining, take)
        if not remaining:
            break
    need(remaining == 0, 'complete upper loss tail')
    return mu, q.div(loss, TAIL)


def decode_saved_policy(record, n, q):
    result = {}
    for name in ('mean', 'calls', 'cvar_loss95'):
        result[name] = unpack_exact(record[name])
    for name in ('values', 'call_values', 'occupancy'):
        need(type(record[name]) is list and len(record[name]) == n, 'full saved policy vectors')
        result[name] = [unpack_exact(value) for value in record[name]]
    atoms = record['pmf']
    need(type(atoms) is list and 0 < len(atoms) <= 10000, 'complete saved per-world PMF')
    pmf = {}
    previous = None
    for pair in atoms:
        need(type(pair) is list and len(pair) == 2, 'original reward/mass atom')
        reward, mass = map(unpack_exact, pair)
        need(previous is None or previous < reward, 'strictly ordered unique retained atoms')
        pmf[reward], previous = mass, reward
    result['pmf'] = pmf
    mu, risk = pmf_statistics(pmf, q)
    need(mu == result['mean'] == result['values'][0] and risk == result['cvar_loss95'],
         'saved root value and full saved distribution identity')
    need(result['calls'] == result['call_values'][0] == q.total(result['occupancy']),
         'saved root calls and whole occupation identity')
    need(all(F(-5, 2) <= x <= ONE for x in result['values'])
         and all(ONE <= x <= 7 for x in result['call_values'])
         and all(ZERO <= x <= ONE for x in result['occupancy']), 'finite saved value/call/flow ranges')
    return result


def normalized_law(raw, states, masks, q):
    n = len(states)
    need(len(raw['posterior']) == len(raw['edges']) == len(raw['terminal_rewards']) == n,
         'original complete law axis')
    posterior, edges = [], []
    for i, state in enumerate(states):
        p = raw['posterior'][i]
        need(type(p) in (int, float) and math.isfinite(p) and 0 <= p <= 1,
             'original finite posterior word')
        posterior.append(F(float(p)))
        need(len(raw['edges'][i]) == 3 and len(raw['terminal_rewards'][i]) == 6,
             'original continuation/terminal axes')
        current = []
        for action, rows in enumerate(raw['edges'][i], 1):
            need(len(rows) in (0, 1, 3) and bool(rows) == masks[i][action], 'all original legal outcomes')
            decoded = []
            for probability, child, fee in rows:
                need(type(probability) in (int, float) and math.isfinite(probability) and probability >= 0
                     and type(fee) in (int, float) and math.isfinite(fee) and 0 <= fee <= .25
                     and type(child) is int and i < child < n
                     and states[child]['tick'] == state['tick'] + 1, 'same saved finite DAG edge')
                decoded.append((F(float(probability)), child, F(float(fee))))
            if decoded:
                total = q.total(p for p, _, _ in decoded)
                need(total > 0, 'positive complete row mass')
                decoded = [(q.div(p, total), child, fee) for p, child, fee in decoded]
                need(q.total(p for p, _, _ in decoded) == ONE, 'same exact row normalization')
            current.append(decoded)
        edges.append(current)
    return {'posterior': posterior, 'edges': edges}


def saved_parent_action_value(law, i, action, parent_values, q, calls=False):
    """One Bellman row from saved parent values, not a new policy DP."""
    if action in (0, 4, 5):
        if calls:
            return ONE
        if action == 0:
            return ZERO
        twice = q.mul(F(2), law['posterior'][i])
        return q.sub(ONE, twice) if action == 4 else q.sub(twice, ONE)
    need(action in (1, 2, 3) and law['edges'][i][action - 1], 'legal continuation')
    result = ONE if calls else ZERO
    for probability, child, fee in law['edges'][i][action - 1]:
        remaining = parent_values[child] if calls else q.sub(parent_values[child], fee)
        result = q.add(result, q.mul(probability, remaining))
    return result


def mechanisms(law, actions, outcomes, q, budget):
    """All-state parent advantage, first hit, and exact four-arm interaction."""
    n = len(actions['e6'])
    need(set(actions) == set(outcomes) == set(MODELS)
         and all(len(x) == n for x in actions.values()), 'complete five-arm saved action axis')
    parent = outcomes['e6']
    advantages = {m: [] for m in MODELS}
    call_advantages = {m: [] for m in MODELS}
    results = {}
    for model in MODELS:
        prehit = [ZERO] * n
        prehit[0] = ONE
        mean_pdi = calls_pdi = first_hit = ZERO
        bad_rows, hit_rows, pdi_rows = [], [], []
        bad_occupation = ZERO
        changed = 0
        for i in range(n):
            if i % 128 == 0:
                budget('saved_parent_advantage_and_first_hit', i)
            action = actions[model][i]
            advantage = q.sub(saved_parent_action_value(law, i, action, parent['values'], q),
                              parent['values'][i])
            call_advantage = q.sub(saved_parent_action_value(law, i, action, parent['call_values'], q, True),
                                   parent['call_values'][i])
            advantages[model].append(advantage)
            call_advantages[model].append(call_advantage)
            occupation = outcomes[model]['occupancy'][i]
            mt, ct = q.mul(occupation, advantage), q.mul(occupation, call_advantage)
            mean_pdi, calls_pdi = q.add(mean_pdi, mt), q.add(calls_pdi, ct)
            if advantage < 0:
                bad_rows.append({'state': i, 'advantage': exact(advantage),
                                 'candidate_occupation': exact(occupation)})
                bad_occupation = q.add(bad_occupation, occupation)
            if mt or ct:
                pdi_rows.append({'state': i, 'advantage': exact(advantage),
                                 'call_advantage': exact(call_advantage),
                                 'candidate_occupation': exact(occupation),
                                 'mean_term': exact(mt), 'calls_term': exact(ct)})
            different = action != actions['e6'][i]
            changed += different
            if prehit[i]:
                if different:
                    first_hit = q.add(first_hit, prehit[i])
                    hit_rows.append({'state': i, 'mass': exact(prehit[i])})
                elif action in (1, 2, 3):
                    for probability, child, _ in law['edges'][i][action - 1]:
                        prehit[child] = q.add(prehit[child], q.mul(prehit[i], probability))
        dm = q.sub(outcomes[model]['mean'], parent['mean'])
        dc = q.sub(outcomes[model]['calls'], parent['calls'])
        dr = q.sub(outcomes[model]['cvar_loss95'], parent['cvar_loss95'])
        need(mean_pdi == dm and calls_pdi == dc and ZERO <= first_hit <= ONE,
             'full saved-data mean/call performance-difference identities')
        need(abs(dm) <= q.mul(RANGE, first_hit) and abs(dc) <= q.mul(F(6), first_hit)
             and abs(dr) <= min(RANGE, q.div(q.mul(RANGE, first_hit), TAIL)),
             'same-law finite-horizon first-disagreement bounds')
        if model == 'e6':
            need(not any(advantages[model]) and not any(call_advantages[model]),
                 'every parent Bellman row exactly agrees with saved parent values')
        results[model] = {'all_state_negative_parent_advantage_count': len(bad_rows),
            'negative_parent_advantage_rows': bad_rows,
            'negative_advantage_candidate_occupation': exact(bad_occupation),
            'all_state_action_changes': changed, 'first_disagreement_probability': exact(first_hit),
            'first_disagreement_rows': hit_rows, 'nonzero_PDI_rows': pdi_rows,
            'mean_PDI': exact(mean_pdi), 'calls_PDI': exact(calls_pdi),
            'delta_mean': exact(dm), 'delta_calls': exact(dc), 'delta_cvar_loss95': exact(dr),
            'same_as_historical177_BAD_mask_definition_asserted': False}
    interaction = {}
    for metric, axis in (('mean', advantages), ('calls', call_advantages)):
        competition = q_migration = b_migration = ZERO
        row_terms = []
        for i in range(n):
            dq, db, dqb = (outcomes[m]['occupancy'][i] for m in ('rn32', 'b', 'qb'))
            aq, ab, aqb = (axis[m][i] for m in ('rn32', 'b', 'qb'))
            t0 = q.mul(dqb, q.sub(q.sub(aqb, aq), ab))
            t1 = q.mul(q.sub(dqb, dq), aq)
            t2 = q.mul(q.sub(dqb, db), ab)
            competition, q_migration, b_migration = (q.add(competition, t0),
                                                    q.add(q_migration, t1),
                                                    q.add(b_migration, t2))
            if t0 or t1 or t2:
                row_terms.append({'state': i, 'decision_competition': exact(t0),
                                  'Q_occupation_migration': exact(t1),
                                  'B_occupation_migration': exact(t2)})
        target = q.add(q.sub(q.sub(outcomes['qb'][metric], outcomes['rn32'][metric]),
                            outcomes['b'][metric]), outcomes['e6'][metric])
        need(q.add(q.add(competition, q_migration), b_migration) == target,
             'exact shared-decision and occupation interaction decomposition')
        interaction[metric] = {'total': exact(target), 'decision_competition': exact(competition),
            'Q_occupation_migration': exact(q_migration), 'B_occupation_migration': exact(b_migration),
            'nonzero_rows': row_terms}
    return {'parent_advantage_and_first_hit': results, 'factorial_interaction': interaction,
            'CVaR_additive_path_decomposition_claimed': False,
            'new_Actor_PMF_generation_or_policy_DP_calls': 0}


def analyze_world(graph_raw, full_frames, projections, verification, audits, q, budget):
    graph = json.loads(graph_raw)
    wi, states, masks = graph['world_index'], graph['states'], graph['masks']
    n = len(states)
    need(type(wi) is int and 0 <= wi < 64 and 0 < n <= 5461 and len(masks) == n
         and graph['root'] == 0 and graph['domain_index'] == wi % 32
         and graph['domain'] == ('iid' if wi < 32 else 'ood')
         and set(graph['raw_laws']) == set(LAWS), 'fixed original world axis')
    need(set(full_frames) == set(projections) == set(LAWS)
         and set(verification) == set(audits) == {'original', 'supplement'},
         'both laws and disjoint three-plus-two endpoint studies')
    graph_sha = hashlib.sha256(graph_raw).hexdigest()
    axis_sha = hashlib.sha256(json.dumps(states, ensure_ascii=False, sort_keys=True,
                                        separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    for family, expected_models in (('original', {'e6', 'rn32', 'adam'}),
                                    ('supplement', {'b', 'qb'})):
        saved = verification[family]
        need(saved['world'] == wi and saved['domain'] == graph['domain']
             and saved['domain_index'] == graph['domain_index']
             and saved['signature'] == graph['signature'] and saved['states'] == n
             and saved['graph_sha256'] == graph_sha and set(saved['law_results']) == set(LAWS),
             'V world bound to the exact original G bytes')
        need(set(audits[family]) == set(LAWS), 'both original E audit laws')
        for law in LAWS:
            need(set(saved['law_results'][law]['models']) == expected_models,
                 'fixed disjoint original/supplement endpoint names')
            audit = audits[family][law]
            need(audit['world'] == wi and audit['law'] == law and audit['states'] == n
                 and audit['graph_sha256'] == graph_sha and audit['state_axis_sha256'] == axis_sha
                 and audit['all_133_representation_words_equal'] is True
                 and audit['protected_47_return_words_equal'] is True,
                 'actual E complete representation audit identity')
    result = {'world': wi, 'domain': graph['domain'], 'domain_index': graph['domain_index'],
              'signature': graph['signature'], 'graph_sha256': graph_sha, 'states': n,
              'law_results': {}}
    scalars = {}
    for law in LAWS:
        budget('five_arm_world_law', wi)
        need(set(full_frames[law]) == set(projections[law]) == set(MODELS),
             'all five actual full returns/projections')
        need(audits['original'][law]['representation_stream_sha256']
             == audits['supplement'][law]['representation_stream_sha256'],
             'same actual protected133-word representation stream across studies')
        actions, word_rows, outcomes = {}, {}, {}
        for model in MODELS:
            actions[model], word_rows[model] = verify_return_projection(
                full_frames[law][model], projections[law][model], graph_sha, masks)
            family = 'original' if model in ('e6', 'rn32', 'adam') else 'supplement'
            saved = verification[family]['law_results'][law]
            source = saved['projection_sources'][model]
            raw = projections[law][model]
            need(source['projection'] == {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                 and source['full_return_frame_sha256'] == hashlib.sha256(full_frames[law][model]).hexdigest(),
                 'V projection references the same complete E frame')
            audit = audits[family][law]
            need(audit['action_sha256'][model] == hashlib.sha256(bytes(actions[model])).hexdigest(),
                 'whole E actual action digest reproduced')
            outcomes[model] = decode_saved_policy(saved['models'][model], n, q)
        orthogonal = verify_factorial_words(word_rows, masks)
        normalized = normalized_law(graph['raw_laws'][law], states, masks, q)
        mechanism = mechanisms(normalized, actions, outcomes, q, budget)
        scalars[law] = {model: {key: value[key] for key in ('mean', 'calls', 'cvar_loss95', 'pmf')}
                        for model, value in outcomes.items()}
        result['law_results'][law] = {'orthogonal_actual_returns': orthogonal,
            'mechanisms': mechanism,
            'models': {model: {key: exact(value[key]) for key in ('mean', 'calls', 'cvar_loss95')}
                       for model, value in outcomes.items()}}
    for model in MODELS:
        need(full_frames['own'][model] == full_frames['independent'][model],
             'separate physical forwards return identical words without oracle law input')
    result['two_physical_law_passes_actual_returns_equal'] = True
    return result, scalars


def compare(new, old, paired, q):
    dm, dr, dc = (q.sub(new[k], old[k]) for k in ('mean', 'cvar_loss95', 'calls'))
    rows = []
    for world, new_world, old_world in paired:
        differences = {k: q.sub(new_world[k], old_world[k]) for k in ('mean', 'cvar_loss95', 'calls')}
        rows.append((world, differences))
    def adverse_worlds(key, negative):
        return [{'world': wi, 'delta': exact(delta[key])} for wi, delta in rows
                if (delta[key] < 0 if negative else delta[key] > 0)]
    noninferior = dm >= 0 and dr <= 0 and dc <= 0
    return {'delta_mean': exact(dm), 'delta_pooled_cvar_loss95': exact(dr), 'delta_calls': exact(dc),
        'NDU_affine_difference': {'constant_mean': exact(dm), 'kappa_coefficient': exact(-dr),
                                  'call_cost_coefficient': exact(-dc)},
        'NDU_parameter_domain': 'kappa>=0 and call_cost>=0',
        'finite_cohort_joint_noninferiority': noninferior,
        'finite_cohort_Pareto_at_least_one_strict': noninferior and (dm > 0 or dr < 0 or dc < 0),
        'finite_cohort_NDU_strict_for_every_nonnegative_price': noninferior and dm > 0,
        'world_mean_counts': {'better': sum(d['mean'] > 0 for _, d in rows),
            'equal': sum(d['mean'] == 0 for _, d in rows), 'worse': sum(d['mean'] < 0 for _, d in rows)},
        'all_mean_regression_worlds': adverse_worlds('mean', True),
        'all_worlds_with_cvar_increase': adverse_worlds('cvar_loss95', False),
        'all_worlds_with_call_increase': adverse_worlds('calls', False),
        'worst_world_mean_delta': exact(min(d['mean'] for _, d in rows)),
        'maximum_world_cvar_delta': exact(max(d['cvar_loss95'] for _, d in rows)),
        'number_of_worlds': len(rows), 'population_noninferiority_claimed': False}


def summarize(world_scalars, q):
    need(len(world_scalars) == 64, 'complete original world cohort')
    groups = {'iid': list(range(32)), 'ood': list(range(32, 64)),
              'equal_domain_mixture': list(range(64))}
    result, saved_pools = {}, {}
    for group, indices in groups.items():
        result[group] = {}
        for law in LAWS:
            metrics, distributions = {}, {}
            for model in MODELS:
                pool = {}
                weight = q.div(ONE, F(len(indices)))
                for wi in indices:
                    row = world_scalars[wi][law][model]
                    for reward, mass in row['pmf'].items():
                        pool[reward] = q.add(pool.get(reward, ZERO), q.mul(weight, mass))
                        need(len(pool) <= 65536, 'whole pooled distribution cap; no dropped atoms')
                mu, risk = pmf_statistics(pool, q)
                means = q.div(q.total(world_scalars[i][law][model]['mean'] for i in indices), F(len(indices)))
                calls = q.div(q.total(world_scalars[i][law][model]['calls'] for i in indices), F(len(indices)))
                need(mu == means, 'pooled mean equals complete equally weighted root means')
                metrics[model] = {'mean': mu, 'cvar_loss95': risk, 'calls': calls}
                distributions[model] = pool
                saved_pools[(group, law, model)] = [[exact(r), exact(p)] for r, p in sorted(pool.items())]
            contrasts = {}
            for candidate, base in PAIRS:
                contrasts[candidate + '_minus_' + base] = compare(metrics[candidate], metrics[base],
                    [(i, world_scalars[i][law][candidate], world_scalars[i][law][base]) for i in indices], q)
            interaction = {}
            for key in ('mean', 'calls', 'cvar_loss95'):
                value = q.add(q.sub(q.sub(metrics['qb'][key], metrics['rn32'][key]),
                                    metrics['b'][key]), metrics['e6'][key])
                interaction[key] = exact(value)
            result[group][law] = {'models': {m: {k: exact(v) for k, v in row.items()}
                                             for m, row in metrics.items()},
                'complete_pooled_atom_counts': {m: len(p) for m, p in distributions.items()},
                'eight_predeclared_contrasts': contrasts, 'factorial_interaction': interaction,
                'risk_is_CVaR_of_full_world_mixture': True}
    return {'schema': 'saved-five-arm-fresh64-descriptive-join-v2', 'groups': result,
            'worlds': 64, 'worlds_per_domain': 32, 'new_descriptive_contrasts': 48,
            'original_28_confidence_events_reused_or_expanded': False,
            'new_Actor_optimizer_sampler_or_policy_DP_calls': 0,
            'pooled_risk_is_not_average_world_CVaR': True,
            'population_generalization_or_global_NDU_optimality_claimed': False}, saved_pools
