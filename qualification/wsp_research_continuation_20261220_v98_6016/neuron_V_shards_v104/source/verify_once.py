"""V: exact saved-graph/returned-word analysis; no Actor, RNG or optimizer."""
import hashlib
import json
import math
import struct
import zlib
from verification_scope import scope
from fractions import Fraction as F
from shared import (need, pin, canonical, bounded, frac, dependency, FrameSink,
                    read_frames, MODELS, LAWS, DOMAINS, MAX_WORLD_STATES, MAX_LAW_STATES)
from confirmation_statistics import exact, mean, cvar_loss, summarize, RANGE, TAIL

PROJECTION = struct.Struct('<Bdd')
HEADER = struct.Struct('<4sI32s32s')
ZERO, ONE = F(0), F(1)


class Arithmetic:
    def __init__(self, counts, budget):
        self.counts, self.budget = counts, budget

    def op(self, code, a, b):
        n = self.counts['exact_basic_operations']+1
        self.counts['exact_basic_operations'] = n
        need(n <= self.counts['limits']['exact_basic_operations'], 'fixed share of original operation cap')
        if n % 256 == 0:
            self.budget('exact_fraction_operations', n)
        a, b = bounded(a), bounded(b)
        if code == '+': value = a+b
        elif code == '-': value = a-b
        elif code == '*': value = a*b
        elif code == '/': value = a/b
        else: raise ValueError('fixed arithmetic operation')
        value = bounded(value)
        self.counts['maximum_rational_bits'] = max(self.counts['maximum_rational_bits'],
            abs(value.numerator).bit_length(), value.denominator.bit_length())
        return value

    def add(self, a, b): return self.op('+', a, b)
    def sub(self, a, b): return self.op('-', a, b)
    def mul(self, a, b): return self.op('*', a, b)
    def div(self, a, b): return self.op('/', a, b)
    def total(self, values):
        answer = ZERO
        for value in values:
            answer = self.add(answer, value)
        return answer


def prepare(_np, cfg, inputs, outputs, budget, parent_sources, counts):
    g, e = dependency(inputs, cfg, 'G'), dependency(inputs, cfg, 'E')
    need(g['scientific_result']['worlds'] == 64
         and g['scientific_result']['three_model_pins'] == cfg['model_pins']
         and e['scientific_result']['three_model_pins'] == cfg['model_pins'], 'same frozen endpoints')
    need(e['upstream']['G']['result'] == cfg['upstream']['G']['result'], 'E evaluated this exact G')
    need(g['numerical_contract'] == e['numerical_contract'], 'actual generation/evaluation numerical contract')
    for role, receipt in (('G_graph_index', g['scientific_result']['graph_index']),
                          ('E_projection_index', e['scientific_result']['projection_index']),
                          ('G_publics', g['scientific_result']['publics'])):
        need(pin(inputs.read(role)) == {k: receipt[k] for k in ('bytes', 'sha256')}, 'original science receipt')
    publics = json.loads(inputs.read('G_publics'))
    need(publics['schema'] == 'fixed-known5520-postselection-publics-v1'
         and len(publics['worlds']) == 64 and publics['history'] == cfg['history_pin'], 'complete original public list')
    partition, shard = scope(cfg, inputs, g, e)
    counts.update(expected_worlds=len(shard['world_indices']), expected_law_states=shard['law_states'],
        limits=dict(cfg['shard_verification_limits']), G_frames_verified=0,
        exact_basic_operations=0, maximum_rational_bits=0, law_states=0,
        normalized_edges=0, backward_row_visits=0, forward_row_visits=0, combined_row_visits=0,
        forward_cost_mass_contributions=0, created_state_cost_buckets=0, terminal_contributions=0,
        policy_DP_calls=0, policy_PMF_calls=0, combined_attribution_calls=0,
        completed_worlds=0, decoded_projection_words=0, new_draws=0, Actor_calls=0,
        new_parameters=0, model_training=0, optimizer_calls=0)
    return {'G': g, 'E': e, 'publics': publics['worlds'], 'q': Arithmetic(counts, budget),
            'partition': partition, 'shard': shard, 'selected': set(shard['world_indices'])}


def normal_law(raw, states, masks, q, counts):
    n = len(states)
    need(len(raw['posterior']) == len(raw['terminal_rewards']) == len(raw['edges']) == n,
         'complete original law axis')
    posterior, edges = [], []
    largest_row_error = ZERO
    for i, state in enumerate(states):
        p = frac(raw['posterior'][i])
        need(0 <= p <= 1 and len(raw['terminal_rewards'][i]) == 6, 'saved finite posterior/reward axis')
        # The complete binary-payoff PMF determines terminal expectation exactly.
        # Saved rounded terminal means are retained in G, not substituted here.
        need(all(math.isfinite(x) for x in raw['terminal_rewards'][i]), 'finite original mean fields')
        posterior.append(p)
        need(len(raw['edges'][i]) == 3, 'three original continuation rows')
        normalized = []
        for action, original in enumerate(raw['edges'][i], 1):
            need(len(original) in (0, 1, 3) and bool(original) == masks[i][action], 'complete legal outcomes')
            rows = []
            for probability, child, fee in original:
                probability, fee = frac(probability), frac(fee)
                need(probability >= 0 and 0 <= fee <= F(1, 4) and type(child) is int
                     and i < child < n and states[child]['tick'] == state['tick']+1, 'same finite DAG')
                rows.append((probability, child, fee))
                counts['normalized_edges'] += 1
                need(counts['normalized_edges'] <= 9*counts['expected_law_states'], 'fixed raw edge cap')
            if rows:
                total = q.total(x[0] for x in rows)
                need(total > 0, 'positive row probability mass')
                largest_row_error = max(largest_row_error, abs(q.sub(total, ONE)))
                rows = [(q.div(p, total), child, fee) for p, child, fee in rows]
                need(q.total(p for p, _, _ in rows) == 1, 'exact row normalization')
            normalized.append(rows)
        edges.append(normalized)
    return {'posterior': posterior, 'edges': edges, 'largest_saved_probability_sum_error': largest_row_error}


def terminal_value(p, action, q):
    if action == 0: return ZERO
    need(action in (4, 5), 'original terminal action')
    twice = q.mul(F(2), p)
    return q.sub(ONE, twice) if action == 4 else q.sub(twice, ONE)


def action_value(law, i, action, values, q, calls=False):
    if action in (0, 4, 5):
        return ONE if calls else terminal_value(law['posterior'][i], action, q)
    need(action in (1, 2, 3) and law['edges'][i][action-1], 'legal nonterminal action')
    total = ONE if calls else ZERO
    for probability, child, fee in law['edges'][i][action-1]:
        remaining = values[child] if calls else q.sub(values[child], fee)
        total = q.add(total, q.mul(probability, remaining))
    return total


def backward(law, actions, q, counts, budget):
    n = len(actions)
    values, calls = [ZERO]*n, [ZERO]*n
    counts['policy_DP_calls'] += 1
    need(counts['policy_DP_calls'] <= 6*counts['expected_worlds'], 'three policies times128 graphs')
    for i in reversed(range(n)):
        if i % 128 == 0: budget('fixed_policy_backward', counts['backward_row_visits'])
        counts['backward_row_visits'] += 1
        need(counts['backward_row_visits'] <= 3*counts['expected_law_states'], 'complete backward row cap')
        values[i] = action_value(law, i, actions[i], values, q)
        calls[i] = action_value(law, i, actions[i], calls, q, calls=True)
        need(FractionRange(values[i]) and 1 <= calls[i] <= 7, 'policy continuation range')
    return values, calls


def FractionRange(value):
    return F(-5, 2) <= value <= 1


def forward(law, states, public, actions, projection, values, calls, q, counts, budget):
    n = len(states)
    flows, occupancy, pmf = [{} for _ in range(n)], [ZERO]*n, {}
    flows[0][ZERO] = ONE
    local_buckets = 1
    expected_fees = expected_reward = belief_error = continuation_error = ZERO
    continuation_occupation = pending = broken = due = failures = ZERO
    action_occupation = [ZERO]*6
    counts['policy_PMF_calls'] += 1
    need(counts['policy_PMF_calls'] <= 6*counts['expected_worlds'], 'fixed complete PMF call cap')
    for i, state in enumerate(states):
        if i % 64 == 0: budget('complete_path_forward', counts['forward_row_visits'])
        counts['forward_row_visits'] += 1
        need(counts['forward_row_visits'] <= 3*counts['expected_law_states'], 'forward row cap')
        occupation = q.total(flows[i].values())
        occupancy[i] = occupation
        need(0 <= occupation <= 1, 'DAG state visited at most once')
        action = actions[i]
        action_occupation[action] = q.add(action_occupation[action], occupation)
        if state['pending'] is not None: pending = q.add(pending, occupation)
        if state['broken']: broken = q.add(broken, occupation)
        belief_delta = q.sub(projection[i][2], law['posterior'][i])
        belief_error = q.add(belief_error, q.mul(occupation, q.mul(belief_delta, belief_delta)))
        if action in (1, 2, 3):
            continuation_occupation = q.add(continuation_occupation, occupation)
            delta = q.sub(projection[i][1], values[i])
            continuation_error = q.add(continuation_error, q.mul(occupation, q.mul(delta, delta)))
            request = state['pending']
            if action == 2:
                request = {'due_tick': state['tick']+public['read_delay'][state['tick']]}
            if request is not None and request['due_tick'] == state['tick']+1:
                due = q.add(due, occupation)
                failure_probability = q.total(p for p, child, _ in law['edges'][i][action-1]
                                               if states[child]['broken'])
                failures = q.add(failures, q.mul(occupation, failure_probability))
        for cost, mass in flows[i].items():
            need(0 <= cost <= F(3, 2) and mass > 0, 'retained exact fee path')
            if action in (0, 4, 5):
                if action == 0:
                    outcomes = [(ZERO, ONE)]
                else:
                    probability1 = law['posterior'][i]
                    correct = q.sub(ONE, probability1) if action == 4 else probability1
                    outcomes = [(ONE, correct), (F(-1), q.sub(ONE, correct))]
                for reward, chance in outcomes:
                    if chance == 0: continue
                    value, weight = q.sub(reward, cost), q.mul(mass, chance)
                    pmf[value] = q.add(pmf.get(value, ZERO), weight)
                    expected_reward = q.add(expected_reward, q.mul(weight, reward))
                    counts['terminal_contributions'] += 1
                    need(len(pmf) <= 10000 and counts['terminal_contributions'] <= counts['limits']['terminal_contributions'],
                         'full terminal PMF cap; no atom pruning')
            else:
                for probability, child, fee in law['edges'][i][action-1]:
                    if probability == 0: continue
                    weight, child_cost = q.mul(mass, probability), q.add(cost, fee)
                    counts['forward_cost_mass_contributions'] += 1
                    need(counts['forward_cost_mass_contributions'] <= counts['limits']['forward_cost_mass_contributions'], 'fixed full path contribution cap')
                    if child_cost not in flows[child]:
                        local_buckets += 1
                        counts['created_state_cost_buckets'] += 1
                        need(local_buckets <= 10000 and counts['created_state_cost_buckets'] <= counts['limits']['created_state_cost_buckets'],
                             'per-world-policy and overall exact path bucket caps')
                    flows[child][child_cost] = q.add(flows[child].get(child_cost, ZERO), weight)
                    expected_fees = q.add(expected_fees, q.mul(weight, fee))
        flows[i] = {}  # Completed exact paths are represented in children or the retained PMF.
    need(q.total(pmf.values()) == 1, 'every path reaches a retained terminal')
    mu, cost_calls = mean(pmf, q), q.total(occupancy)
    need(mu == values[0] == q.sub(expected_reward, expected_fees)
         and cost_calls == calls[0], 'independent full PMF/backward/occupancy identities')
    risk = cvar_loss(pmf, q)
    metrics = {'pmf': pmf, 'mean': mu, 'calls': cost_calls, 'cvar_loss95': risk,
               'values': values, 'call_values': calls, 'occupancy': occupancy,
               'action_occupation': action_occupation, 'expected_edge_fees': expected_fees,
               'expected_terminal_reward': expected_reward, 'pending_occupation': pending,
               'broken_occupation': broken, 'due_completions': due, 'failure_completions': failures,
               'belief_squared_error_occupation': belief_error,
               'belief_mean_squared_error_per_call': q.div(belief_error, cost_calls),
               'continuation_squared_error_occupation': continuation_error,
               'continuation_occupation': continuation_occupation,
               'continuation_MSE_per_continuation': q.div(continuation_error, continuation_occupation)
                       if continuation_occupation else None,
               'reachable_states': sum(x > 0 for x in occupancy), 'state_cost_buckets_created': local_buckets}
    return metrics


def comparisons(law, actions, outcomes, q, counts, budget):
    """One common row pass: two exact PDI identities and first-disagreement flows."""
    n = len(actions['rn32'])
    counts['combined_attribution_calls'] += 1
    need(counts['combined_attribution_calls'] <= 2*counts['expected_worlds'], 'one combined pass per original law')
    prehit = {b: [ZERO]*n for b in ('e6', 'adam')}
    accum = {b: {'first_hit': ZERO, 'mean_PDI': ZERO, 'calls_PDI': ZERO,
                 'all_state_action_differences': 0, 'positive_candidate_occupation_differences': 0,
                 'first_hit_states': [], 'nonzero_candidate_PDI_rows': []} for b in prehit}
    for baseline in prehit: prehit[baseline][0] = ONE
    candidate = outcomes['rn32']
    for i in range(n):
        if i % 64 == 0: budget('two_comparisons_same_row', counts['combined_row_visits'])
        counts['combined_row_visits'] += 1
        need(counts['combined_row_visits'] <= counts['expected_law_states'], 'one combined row visit cap')
        action = actions['rn32'][i]
        for base, item in accum.items():
            old = outcomes[base]
            difference = action != actions[base][i]
            item['all_state_action_differences'] += int(difference)
            item['positive_candidate_occupation_differences'] += int(difference and candidate['occupancy'][i] > 0)
            advantage = q.sub(action_value(law, i, action, old['values'], q), old['values'][i])
            call_advantage = q.sub(action_value(law, i, action, old['call_values'], q, calls=True), old['call_values'][i])
            mean_term = q.mul(candidate['occupancy'][i], advantage)
            call_term = q.mul(candidate['occupancy'][i], call_advantage)
            item['mean_PDI'] = q.add(item['mean_PDI'], mean_term)
            item['calls_PDI'] = q.add(item['calls_PDI'], call_term)
            if mean_term or call_term:
                item['nonzero_candidate_PDI_rows'].append({'state': i, 'advantage': exact(advantage),
                    'candidate_occupation': exact(candidate['occupancy'][i]),
                    'mean_term': exact(mean_term), 'calls_term': exact(call_term)})
            if not prehit[base][i]: continue
            if difference:
                item['first_hit'] = q.add(item['first_hit'], prehit[base][i])
                item['first_hit_states'].append({'state': i, 'mass': exact(prehit[base][i])})
            elif action in (1, 2, 3):
                for probability, child, _fee in law['edges'][i][action-1]:
                    prehit[base][child] = q.add(prehit[base][child], q.mul(prehit[base][i], probability))
    for base, item in accum.items():
        old = outcomes[base]
        dm, dc = q.sub(candidate['mean'], old['mean']), q.sub(candidate['calls'], old['calls'])
        dr = q.sub(candidate['cvar_loss95'], old['cvar_loss95'])
        hit = item['first_hit']
        need(0 <= hit <= 1 and item['mean_PDI'] == dm and item['calls_PDI'] == dc,
             'full fixed-kernel performance difference identities')
        need(abs(dm) <= q.mul(RANGE, hit) and abs(dc) <= q.mul(F(6), hit)
             and abs(dr) <= min(RANGE, q.div(q.mul(RANGE, hit), TAIL)),
             'finite-world first-disagreement range bounds')
        item.update(first_hit=exact(hit), mean_PDI=exact(item['mean_PDI']),
                    calls_PDI=exact(item['calls_PDI']), delta_mean=exact(dm),
                    delta_calls=exact(dc), delta_cvar_loss95=exact(dr),
                    empirical_first_disagreement_bound_checked=True,
                    population_or_search_completeness_claim=False)
    return accum


def record_model(row):
    result = {}
    for key, value in row.items():
        if key == 'pmf':
            result[key] = [[exact(v), exact(p)] for v, p in sorted(value.items())]
        elif isinstance(value, F): result[key] = exact(value)
        elif type(value) is list: result[key] = [exact(x) for x in value]
        else: result[key] = value
    return result


def run(_np, cfg, prepared, inputs, outputs, budget, counts, profiles):
    need(profiles['numerical_contract'] == prepared['G']['numerical_contract']
         == prepared['E']['numerical_contract'], 'same actually observed G/E/V numerical contract')
    q = prepared['q']
    evidence = FrameSink(outputs, 'VERIFICATION', 8, 3 << 20)
    worlds = []
    graphs = read_frames(inputs, 'G_graph_index', ['G_graph_%02d' % i for i in range(4)], budget)
    projections = iter(read_frames(inputs, 'E_projection_index',
                                   ['E_projection_%02d' % i for i in range(3)], budget))
    try:
        for wi, (name, graph_raw) in enumerate(graphs):
            budget('begin_fixed_world_verification', wi)
            need(wi < 64 and name == 'world/%02d' % wi, 'full graph order')
            axis = prepared['partition']['world_rows'][wi]
            need(pin(graph_raw) == axis['frame'], 'all64 original G frame bytes')
            counts['G_frames_verified'] += 1
            if wi not in prepared['selected']:
                continue
            graph, public_row = json.loads(graph_raw), prepared['publics'][wi]
            states, masks, public = graph['states'], graph['masks'], graph['public']
            n = len(states)
            need(0 < n <= MAX_WORLD_STATES and len(masks) == n and graph['world_index'] == wi
                 and graph['root'] == 0 and graph['domain'] == DOMAINS[wi//32]
                 and graph['domain_index'] == wi%32 and graph['signature'] == public_row['signature']
                 and public == public_row['public'] and set(graph['raw_laws']) == set(LAWS),
                 'same full world/axis/public identity')
            need(all(type(s['tick']) is int and 0 <= s['tick'] <= 6 and not s['terminal'] for s in states),
                 'original nonterminal decision states including deadline')
            need(all(len(m) == 6 and any(m) and all(type(v) is bool for v in m) for m in masks),
                 'complete saved legal masks')
            keys = [(s['tick'], canonical(s)) for s in states]
            need(keys == sorted(keys) and len({x[1] for x in keys}) == n, 'complete sorted unique state axis')
            need(n == axis['states']
                 and pin(canonical(states))['sha256'] == axis['state_axis_sha256']
                 and pin(canonical(masks))['sha256'] == axis['mask_axis_sha256'],
                 'same selected whole-world state and mask axes')
            counts['law_states'] += 2*n
            need(counts['law_states'] <= counts['expected_law_states'], 'same fixed shard extent')
            graph_sha = hashlib.sha256(graph_raw).digest()
            world_rows, retained = {}, {}
            for law_name in LAWS:
                law = normal_law(graph['raw_laws'][law_name], states, masks, q, counts)
                actions, small, projection_refs = {}, {}, {}
                for model in MODELS:
                    p_name, raw = next(projections)
                    need(p_name == '%02d/%s/%s' % (wi, law_name, model)
                         and len(raw) == HEADER.size+n*PROJECTION.size, 'complete projection order/extent')
                    magic, extent, source_graph, full_return_sha = HEADER.unpack_from(raw)
                    need(magic == b'VP17' and extent == n and source_graph == graph_sha
                         and full_return_sha != bytes(32), 'original G/full-Actor return references')
                    rows = list(PROJECTION.iter_unpack(raw[HEADER.size:]))
                    for i, (action, selected, belief) in enumerate(rows):
                        need(0 <= action < 6 and masks[i][action] and math.isfinite(selected)
                             and math.isfinite(belief) and 0 <= belief <= 1, 'finite actual selected return')
                    small[model] = [(a, frac(v), frac(b)) for a, v, b in rows]
                    actions[model] = [x[0] for x in rows]
                    projection_refs[model] = {'projection': pin(raw), 'full_return_frame_sha256': full_return_sha.hex(),
                        'full_return_bytes_in_E_archive_not_reread_in_V': True}
                    counts['decoded_projection_words'] += 2*n
                outcomes = {}
                for model in MODELS:
                    values, calls = backward(law, actions[model], q, counts, budget)
                    outcomes[model] = forward(law, states, public, actions[model], small[model],
                                              values, calls, q, counts, budget)
                paired = comparisons(law, actions, outcomes, q, counts, budget)
                retained[law_name] = {'saved_row_normalization_max_error': exact(law['largest_saved_probability_sum_error']),
                    'projection_sources': projection_refs,
                    'models': {m: record_model(outcomes[m]) for m in MODELS}, 'comparisons': paired}
                world_rows[law_name] = {m: {k: outcomes[m][k] for k in ('pmf', 'mean', 'calls', 'cvar_loss95')}
                                       for m in MODELS}
            evidence.json('world/%02d' % wi, {'world': wi, 'domain': graph['domain'],
                'domain_index': graph['domain_index'], 'signature': graph['signature'],
                'graph_sha256': graph_sha.hex(), 'states': n, 'law_results': retained})
            worlds.append({'world': wi, 'domain': graph['domain'],
                'domain_index': graph['domain_index'], 'signature': graph['signature'],
                'graph_sha256': graph_sha.hex(),
                'law_results': {law: {model: {key: retained[law]['models'][model][key]
                    for key in ('pmf', 'mean', 'calls', 'cvar_loss95')}
                    for model in MODELS} for law in LAWS}})
            counts['completed_worlds'] += 1
        need(next(projections, None) is None, 'no missing or extra model projection frame')
        need(counts['G_frames_verified'] == 64
             and counts['completed_worlds'] == counts['expected_worlds']
             and [w['world'] for w in worlds] == prepared['shard']['world_indices']
             and counts['law_states'] == counts['expected_law_states']
             and counts['law_states'] == prepared['E']['scientific_result']['law_states'], 'full same cohort extent')
        need(counts['backward_row_visits'] == counts['forward_row_visits'] == 3*counts['law_states']
             and counts['combined_row_visits'] == counts['law_states']
             and counts['decoded_projection_words'] == 6*counts['law_states'], 'complete seven row passes')
        _index, receipt = evidence.finish()
        root_metrics = canonical({'schema': 'fresh64-V-shard-root-metrics-v1',
            'shard_id': cfg['shard_id'], 'world_indices': prepared['shard']['world_indices'],
            'world_partition_canonical_sha256': cfg['world_partition_canonical_sha256'],
            'models_and_laws': [list(MODELS), list(LAWS)],
            'world_rows_in_original_order': worlds,
            'per_shard_confirmation_or_summary_computed': False,
            'retained_world_frame_schema_unchanged': True})
        need(len(root_metrics) <= 16 << 20, 'bounded duplicate root-only exact records')
        compressed = zlib.compress(root_metrics, 9)
        root_ref = outputs.put('SHARD_ROOT_METRICS.json.zlib', compressed, 4 << 20)
        budget('V_shard_complete_evidence_readback', counts['completed_worlds'])
        return {'completed': True, 'worlds': counts['completed_worlds'],
                'law_states': counts['law_states'], 'shard_id': cfg['shard_id'],
                'world_indices': prepared['shard']['world_indices'],
                'world_partition_canonical_sha256': cfg['world_partition_canonical_sha256'],
                'models_and_laws': [list(MODELS), list(LAWS)], 'verification_index': receipt,
                'root_metrics_compressed': root_ref, 'root_metrics_uncompressed': pin(root_metrics),
                'new_Actor_or_optimizer_or_entropy_calls': 0,
                'global_world_count': 64, 'global_law_states': 55398,
                'complete_cohort_confirmation': False,
                'original_28_events_only_in_one_later_complete64_summary': True,
                'pooled_CVaR_bound_predeclared_vacuous_at_n32': True,
                'fixed_endpoint_not_selected_from_this_quality': True,
                'full_payoff_uses_exact_sums_of_saved_F64_edge_fees': True,
                'real_CallPut_or_physical_FirstPassage_intervention_claimed': False}
    finally:
        evidence.close_prefix()
