"""Independent saved-result verification; never imports the evaluated program."""
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp/recursive_event_ndu_v1/actual_local_one')
OUT = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/recursive_event_ndu_actual_peer_v1')
COUNTS = Counter()
READS = []


def check(category, ok, detail=None):
    COUNTS[category] += 1
    if not ok:
        raise ValueError((category, detail))


def unique(items):
    out = {}
    for k, v in items:
        if k in out:
            raise ValueError(('duplicate_json_key', k))
        out[k] = v
    return out


def parse(b):
    return json.loads(b, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def identity(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}


def read(p):
    before = p.stat()
    b = p.read_bytes()
    after = p.stat()
    check('stable_read', (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                         before.st_ctime_ns) ==
          (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), str(p))
    READS.append({'path': str(p), **identity(b)})
    return b


def fraction(p):
    check('fraction_shape', type(p) is list and len(p) == 2 and
          all(type(s) is str and len(s) <= 2500 for s in p))
    n, d = map(int, p)
    check('fraction_domain', d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 8192)
    q = F(n, d)
    check('fraction_canonical', str(q.numerator) == p[0] and str(q.denominator) == p[1])
    return q


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def interval(p):
    check('interval_shape', type(p) is list and len(p) == 2)
    lo, hi = map(fraction, p)
    check('interval_domain', 0 <= lo <= hi <= 1)
    return lo, hi


def decimal(q):
    with localcontext() as ctx:
        ctx.prec = 24
        return str(Decimal(q.numerator) / Decimal(q.denominator))


def subtract(x, y):
    return x[0] - y[1], x[1] - y[0]


def sign_of(iv):
    if iv[0] > 0:
        return 'strictly_positive'
    if iv[1] < 0:
        return 'strictly_negative'
    if iv == (F(), F()):
        return 'exact_zero'
    return 'contains_zero'


PROFILES = {
    'mean': (F(), F(), F(), F(1, 8)),
    'recursive_mean_variance': (F(1, 4), F(), F(), F(1, 8)),
    'implicit_cubic_q8over9': (F(1, 4), F(1), F(1, 8), F(1, 8)),
}


def verify_enclosure(weighted, saved, name, layer):
    """Only tests reported endpoints against exact polynomial inequalities."""
    lo, hi = interval(saved)
    check('conditional_probability', sum((r[0] for r in weighted), F()) == 1 and
          all(w > 0 and 0 <= l <= u <= 1 for w, l, u in weighted))
    alpha, beta, cubic, dt = PROFILES[name]
    rhs = []
    for ix in (1, 2):
        mean = sum((r[0] * r[ix] for r in weighted), F())
        variance = sum((r[0] * (r[ix] - mean)**2 for r in weighted), F())
        check('variance_closed_domain', 0 <= variance <= mean * (1 - mean))
        rhs.append(mean - alpha * variance)
    hlo = (1 + dt * beta) * lo + dt * cubic * lo**3
    hhi = (1 + dt * beta) * hi + dt * cubic * hi**3
    check('reported_endpoint_polynomial_inequalities', hlo <= rhs[0] <= rhs[1] <= hhi)
    check('reported_width_budget', hi - lo <= F(1, 2**77))
    if name != 'implicit_cubic_q8over9':
        check('rational_profile_exact_endpoints', (lo, hi) == tuple(rhs))
    elif layer == 'continuation':
        check('child_grid_and_width', hi - lo == F(1, 2**80) and
              (lo * 2**80).denominator == (hi * 2**80).denominator == 1)
    else:
        check('root_dyadic_grid', (lo * 2**80).denominator ==
              (hi * 2**80).denominator == 1)
    return (lo, hi), (rhs[0] - hlo, hhi - rhs[1])


def direct_leaf_probability(path, counts):
    """Derives physical mass from action path, not the program's matrix formula."""
    if path == ['STOP']:
        return F(counts[0][4], 16), None
    check('path_first_action_chance', len(path) in (3, 4) and
          type(path[0]) is int and 0 <= path[0] < 4 and path[1] in (-1, 1))
    node = 1 + 2 * path[0] + (1 if path[1] == 1 else 0)
    p = F(counts[0][path[0]], 16) * F(1, 2)
    if len(path) == 3:
        check('path_stop', path[2] == 'STOP')
        return p * F(counts[node][4], 16), node
    check('path_final_action_chance', type(path[2]) is int and 0 <= path[2] < 4 and
          path[3] in (-1, 1))
    return p * F(counts[node][path[2]], 16) * F(1, 2), node


def main():
    expected_names = {'SOURCE.original.py', 'INPUT.original.json', 'RESULT.json',
                      'RECEIPT.json', 'ARTIFACT_MANIFEST.json'}
    check('actual_namespace', {p.name for p in BASE.iterdir()} == expected_names)
    raw = {n: read(BASE / n) for n in sorted(expected_names)}
    check('actual_total_cap', sum(map(len, raw.values())) == 688032 < (4 << 20))
    manifest, receipt, result, spec = [parse(raw[n]) for n in
                                     ('ARTIFACT_MANIFEST.json', 'RECEIPT.json',
                                      'RESULT.json', 'INPUT.original.json')]
    check('manifest_schema', manifest['schema'] == 'hepta.recursive-public-event-ndu.manifest.v1'
          and manifest['complete'] is True and len(manifest['files']) == 4)
    entries = {x['name']: x for x in manifest['files']}
    check('manifest_namespace', set(entries) == expected_names - {'ARTIFACT_MANIFEST.json'})
    for name, row in entries.items():
        check('manifest_member_full_identity', {k: row[k] for k in ('bytes', 'sha256', 'git_blob')}
              == identity(raw[name]), name)
    check('frozen_source', identity(raw['SOURCE.original.py'])['sha256'] ==
          'f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a')
    check('frozen_input', identity(raw['INPUT.original.json'])['sha256'] ==
          'ab177fe7c243289bad91750eaa81debd3571f53a8ee1aa6497c7a83f7d54ccb7')
    check('receipt_shape', receipt['schema'] == 'hepta.recursive-public-event-ndu.receipt.v1'
          and receipt['complete'] is True and receipt['new_model_training_solver_exp_log_random_calls'] == 0)
    check('receipt_source_input', receipt['source'] == identity(raw['SOURCE.original.py']) and
          receipt['input'] == identity(raw['INPUT.original.json']))
    check('receipt_three_files', set(receipt['files']) ==
          {'SOURCE.original.py', 'INPUT.original.json', 'RESULT.json'})
    for name, pin in receipt['files'].items():
        check('receipt_file_identity', pin == identity(raw[name]))
    check('receipt_timing_and_publication_count', 0 <= receipt['cpu_seconds'] < 60 and
          0 <= receipt['wall_seconds'] < 100 and receipt['checks'] == 230249 and
          receipt['checks'] + 1 + 5*2 + 1 == 230261)
    inp = {}
    for name, pin in spec['files'].items():
        b = read(Path(pin['path']))
        check('input_pin_full_bytes', identity(b) == {k: pin[k] for k in ('bytes', 'sha256', 'git_blob')}, name)
        inp[name] = parse(b)
    check('exact_eleven_inputs', set(inp) == {'controller', 'audit', 'mapping', *(f'tree_{c:02}' for c in range(8))})
    control, audit, mapping = (inp[x] for x in ('controller', 'audit', 'mapping'))
    audit_roots = {(x['domain'], x['context_for_audit_only']): x for x in audit['roots']}
    check('fixed_model_and_floor', result['fixed_checkpoint'] == spec['current_checkpoint'] ==
          control['generator_checkpoint_sha256'] == '677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'
          and control['original_floor_checkpoint_sha256'] == spec['floor_checkpoint'] ==
          '95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')
    check('actual_controller_id', result['controller_id'] == control['controller_id'] ==
          '2822b5d26937267563e28107b0663f3f173c4db52ecab4c45c39061822418214')
    check('actual_scope_flags', result['schema'] == 'hepta.recursive-public-event-ndu.result.v1'
          and result['complete'] is True and result['all_error_endpoint_only_not_all_error_rates_for_recursive_R'] is True
          and result['live_T_caller_executed'] is False and result['new_general_NDU_optimum_claimed'] is False
          and result['new_generator_or_training_calls'] == result['new_optimizer_calls'] ==
          result['new_exp_log_or_random_calls'] == 0)
    profiles = {k: dict(zip(('alpha', 'beta', 'cubic', 'dt'), map(pair, v))) for k, v in PROFILES.items()}
    check('three_fixed_profiles', result['profiles'] == spec['profiles'] == profiles)
    domains = ('public_history', 'actor_feature')
    scenarios = ('incumbent', 'successful_uniform_word', 'all_preaction_errors_A')
    visibility = ('hidden_J', 'J_visible_at_first_continuation')
    fields = ('domain', 'context_for_audit_only', 'scenario', 'evaluator_information', 'profile')
    records = {tuple(r[k] for k in fields): r for r in result['records']}
    wanted = set(product(domains, range(8), scenarios, visibility, PROFILES))
    check('all_288_records_once', result['record_count'] == len(result['records']) == len(records) == 288 and set(records) == wanted)
    check('all_584_mapping_leaves', len(mapping['leaves']) == 584)
    graphs = {}
    for domain, c, scenario, vis in product(domains, range(8), scenarios, visibility):
        root_audit = audit_roots[domain, c]
        key = root_audit['root_public_key']
        row = control['domains'][domain][key]
        observations = control['domains']['public_history'][key]['observations']
        tree = inp[f'tree_{c:02}']
        leaves = mapping['leaves'][73*c:73*(c+1)]
        check('tree_structure', tree['all_canonical_paths_constructed'] is True and
              tree['failure_probability_count'] == 0 and tree['leaf_scores'] == 73 and len(tree['policy_nodes']) == 9)
        for n, node in enumerate(tree['policy_nodes']):
            check('public_observation_original', hashlib.sha256(bytes.fromhex(observations[n])).hexdigest() == node['public_history_sha256'])
        if scenario == 'incumbent':
            cols, ws = [[n['integer_counts'] for n in tree['policy_nodes']]], [F(1)]
        else:
            cols = [x['counts'] for x in row['columns']]
            pa = fraction(row['success_probability_A']) if scenario == 'successful_uniform_word' else F(1)
            ws = [pa] if len(cols) == 1 else [pa, 1-pa]
        check('column_mixture', len(cols) in (1, 2) and len(cols) == len(ws) and
              sum(ws, F()) == 1 and all(w >= 0 for w in ws))
        mixed = [F() for _ in range(73)]
        stop, groups = [], defaultdict(list)
        quality = [F() for _ in range(4)]
        for j, (counts, wj) in enumerate(zip(cols, ws)):
            for n, countrow in enumerate(counts):
                check('legal_d16_counts', len(countrow) == 5 and all(type(x) is int and x > 0 for x in countrow) and sum(countrow) == 16)
            if not wj:
                continue
            colmass = F()
            for i, (leaf, actual_leaf) in enumerate(zip(leaves, tree['leaves'])):
                path = leaf['path']
                check('leaf_original_identity', leaf['context'] == c and leaf['leaf'] == i and
                      path == actual_leaf['path'] and leaf['reward_q32_raw'] == actual_leaf['reward_q32_raw'])
                qs = [fraction(q) for q in leaf['quality']]
                actual_qs = [fraction(tree['payloads'][pid]['quality']) for pid in actual_leaf['payload_ids']]
                check('quality_from_saved_payload_records', qs == actual_qs and all(0 <= q <= 1 for q in qs))
                prob, node = direct_leaf_probability(path, counts)
                colmass += prob
                if scenario == 'incumbent':
                    check('baseline_leaf_mass', prob == F(actual_leaf['count'], 1024))
                joint = wj * prob
                mixed[i] += joint
                payoff = F(leaf['reward_q32_raw'], 2**32)
                check('terminal_net_q32_domain', 0 <= payoff <= 1)
                quality = [x + joint*q for x, q in zip(quality, qs)]
                if node is None:
                    stop.append((joint, payoff, payoff))
                else:
                    observation_id = hashlib.sha256(bytes.fromhex(observations[node])).hexdigest()
                    groups[observation_id, j if vis != 'hidden_J' else None].append((joint, payoff, payoff))
            check('column_complete_mass', colmass == 1)
        check('mixed_complete_mass', sum(mixed, F()) == 1)
        if scenario != 'incumbent':
            alias = scenario if scenario == 'successful_uniform_word' else 'arbitrary_preaction_reported_errors'
            oldlaw = root_audit['laws'][alias]
            check('independent_path_mass_matches_actual_audit', mixed == list(map(fraction, oldlaw['leaf_probabilities_in_original_order'])))
            check('quality_matches_actual_audit', quality == list(map(fraction, oldlaw['quality'])))
        floors = list(map(fraction, root_audit['original_kappa']))
        check('all_four_original_floors', len(floors) == 4 and all(q >= k for q, k in zip(quality, floors)))
        mean = sum((p*F(x['reward_q32_raw'], 2**32) for p, x in zip(mixed, leaves)), F())
        graphs[domain, c, scenario, vis] = {'stop': stop, 'groups': groups, 'quality': quality,
                                          'slack': [q-k for q, k in zip(quality, floors)], 'mean': mean}
    rows, values = [], {}
    for key in sorted(records):
        domain, c, scenario, vis, profile = key
        r = records[key]; graph = graphs[key[:4]]
        check('record_physical_quality', list(map(fraction, r['physical_quality'])) == graph['quality'])
        saved_nodes = {(x['public_key_sha256'], x['revealed_column']): x for x in r['continuations']}
        check('exact_continuation_namespace', len(saved_nodes) == len(r['continuations']) and set(saved_nodes) == set(graph['groups']))
        root_rows = list(graph['stop']); child_widths = []
        for nodekey, terminal_rows in graph['groups'].items():
            reach = sum((x[0] for x in terminal_rows), F())
            nd = saved_nodes[nodekey]
            check('actual_posterior_reach', fraction(nd['reach']) == reach > 0)
            weighted = [(p/reach, lo, hi) for p, lo, hi in terminal_rows]
            iv, residuals = verify_enclosure(weighted, nd['value'], profile, 'continuation')
            child_widths.append(iv[1]-iv[0]); root_rows.append((reach, *iv))
        value, residuals = verify_enclosure(root_rows, r['value'], profile, 'root')
        values[key] = value
        if profile == 'mean':
            check('independent_mean_tower', value == (graph['mean'], graph['mean']))
        rows.append({'domain':domain,'context':c,'scenario':scenario,'information':vis,'profile':profile,
                     'value':[pair(x) for x in value], 'value_width':pair(value[1]-value[0]),
                     'root_polynomial_endpoint_slacks':[pair(x) for x in residuals],
                     'continuations_checked':len(saved_nodes),
                     'max_continuation_width':pair(max(child_widths)),
                     'four_original_floor_slacks':[pair(x) for x in graph['slack']]})
    totals = {}
    for domain, scenario, vis, profile in product(domains, scenarios, visibility, PROFILES):
        vv = [values[domain, c, scenario, vis, profile] for c in range(8)]
        totals[domain, scenario, vis, profile] = (sum((x[0] for x in vv), F())/8,
                                               sum((x[1] for x in vv), F())/8)
    cohort_fields = ('domain','scenario','evaluator_information','profile')
    published = {tuple(r[k] for k in cohort_fields):r for r in result['cohort']}
    check('exact_36_cohort_records', len(result['cohort']) == len(published) == 36 and set(published) == set(totals))
    table = []
    for key, v in sorted(totals.items()):
        domain, scenario, vis, profile = key
        saved = published[key]; baseline = totals[domain,'incumbent',vis,profile]
        delta = subtract(v,baseline)
        check('cohort_exact_average', interval(saved['mean_of_eight_input_conditional_values']) == v)
        check('cohort_exact_difference', tuple(map(fraction,saved['difference_from_same_profile_incumbent'])) == delta)
        context_diffs = [subtract(values[domain,c,scenario,vis,profile], values[domain,c,'incumbent',vis,profile]) for c in range(8)]
        table.append({'domain':domain,'scenario':scenario,'information':vis,'profile':profile,
                      'mean_value':[pair(x) for x in v], 'delta':[pair(x) for x in delta],
                      'decimal_value':[decimal(x) for x in v], 'decimal_delta':[decimal(x) for x in delta],
                      'delta_sign':sign_of(delta),
                      'context_deltas':[{'context':c,'interval':[pair(x) for x in dd], 'sign':sign_of(dd)} for c,dd in enumerate(context_diffs)]})
    effects = []
    for domain, scenario, profile in product(domains, scenarios, PROFILES):
        hidden = totals[domain,scenario,'hidden_J',profile]
        visible = totals[domain,scenario,'J_visible_at_first_continuation',profile]
        diff = subtract(visible,hidden)
        if profile == 'mean':
            check('mean_information_invariance', visible == hidden and diff == (F(),F()))
        if scenario != 'successful_uniform_word':
            check('degenerate_J_same_saved_interval', visible == hidden)
        effects.append({'domain':domain,'scenario':scenario,'profile':profile,
                        'visible_minus_hidden':[pair(x) for x in diff],
                        'decimal_difference':[decimal(x) for x in diff],
                        'sign':sign_of(diff),'same_saved_interval':visible==hidden})
    fixture = result['fixture']
    check('fixture_exact_constants', fixture['same_terminal_law'] is True and
          tuple(map(fraction,fixture['early']))==(F(1,2),F(1,2)) and
          tuple(map(fraction,fixture['late']))==(F(7,16),F(7,16)) and
          F(1,2)-F(1,4)*(F(1,2)-F(1,2)**2)==F(7,16))
    report = {'schema':'hepta.recursive-public-event-ndu.saved-result-peer.v1',
              'all_checks_passed':True,'checks_total':sum(COUNTS.values()),'check_counts':dict(COUNTS),
              'actual_originals':[{'name':n,**identity(b)} for n,b in sorted(raw.items())],
              'total_actual_bytes':sum(map(len,raw.values())), 'input_read_identities':READS,
              'record_evidence':rows,'cohort_evidence':table,'information_effects':effects,
              'root_reported_normal_completion':{'session':22434,'chunk':'3c38c5','exit_code':0,
                 'stdout':{'complete':True,'records':288,'files':5,'checks':230261},
                 'independently_observed_by_this_reader':False},
              'saved_receipt':receipt,
              'reader_history':[{'operation':'exploratory schema print','error':'TypeError: int object is not subscriptable',
                 'cause':'leaf_scores is the count 73, not a list','corrected_by':'Read actual field value and use leaves/payloads',
                 'scientific_source_executed':False,'original_bytes_changed':False}],
              'scope':{'source_import_or_execution':False,'controller_model_codec':False,'ast':False,
                 'new_optimizer_or_dp':False,'new_inverse_or_bisection':False,'exp_log_sampling':False,
                 'remote_process_or_ref':False,'only_saved_endpoint_polynomial_and_fraction_checks':True,
                 'physical_quality_recomputed_from_saved_scores_not_media':True}}
    OUT.mkdir(exist_ok=True)
    b=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
    (OUT/'REPORT.json').write_bytes(b)
    print(json.dumps({'passed':True,'checks':sum(COUNTS.values()),'records':len(rows),
                      'cohort':len(table),'report':identity(b),'actual_bytes':sum(map(len,raw.values()))}))


if __name__ == '__main__':
    main()
