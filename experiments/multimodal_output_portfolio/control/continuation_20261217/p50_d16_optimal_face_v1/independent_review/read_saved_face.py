"""Independent integer/rational reader of the saved optimal-face certificate.
It never imports or runs face_search, a solver, a model, or an exp/log routine.
"""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time

ROOT = Path('/workspace/scratch/722d298732ac/.audit_tmp/p50_d16_optimal_face_v1')
OUT = Path(__file__).resolve().parent
COUNTS = Counter()
PINS = {}
START = time.monotonic()
F = Fraction


def check(value, group):
    COUNTS[group] += 1
    if not value:
        raise AssertionError(group)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def saved(path, expected=None):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        a = os.fstat(stream.fileno())
        check(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= 4 << 20, 'bounded_saved_regular')
        raw = stream.read(a.st_size+1)
        b = os.fstat(stream.fileno())
    check(stamp(a) == stamp(b) == stamp(path.stat()) and len(raw) == a.st_size, 'stable_saved_full_read')
    actual = pin(raw)
    if expected is not None:
        for key in ('bytes', 'sha256', 'git_blob'):
            check(actual[key] == expected[key], 'saved_identity_'+key)
    PINS[str(path)] = actual
    return raw


def decoded(raw):
    def pairs(rows):
        answer = {}
        for k, v in rows:
            check(k not in answer, 'unique_JSON_key')
            answer[k] = v
        return answer
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def rat(pair):
    check(isinstance(pair, list) and len(pair) == 2, 'rational_pair')
    n, d = map(int, pair)
    check(d > 0 and abs(n).bit_length() <= 4096 and d.bit_length() <= 4096, 'rational_integer_bounds')
    return F(n, d)


def pack(q):
    return [str(q.numerator), str(q.denominator)]


def inner(a, b):
    return sum((x*y for x, y in zip(a, b)), F(0))


def dense(row, context):
    a = [F(0)]*45
    for j, n, d in row['terms']:
        check(j//45 == context, 'matrix_root_support')
        a[j-context*45] += rat([n, d])
    return a, rat(row['rhs'])


def own_local_rows(context, original):
    minima = [dense(row, context) for row in original['greater_equal_inequalities']
        if row['kind'] == 'minmass' and row['terms'][0][0]//45 == context]
    check(len(minima) == 45, 'all_original_minmass_rows')
    caps, ordered = [], []
    for h in range(9):
        for i in range(5):
            a = [F(0)]*45
            a[5*h+i] = -1
            if h:
                a[(h-1)//2] += F(5, 16)
            caps.append((a, F(-5, 8) if h == 0 else F(0)))
        for i in range(5):
            for j in range(5):
                if i == j:
                    continue
                a = [F(0)]*45
                a[5*h+i], a[5*h+j] = -2, -1
                if h:
                    a[(h-1)//2] += F(11, 16)
                ordered.append((a, F(-11, 8) if h == 0 else F(0)))
    return minima+caps+ordered


def counts_to_u(table):
    root = [F(n, 16) for n in table[0]]
    answer = root[:]
    for h in range(1, 9):
        r = root[(h-1)//2]/2
        check(r > 0, 'strict_positive_child_reach')
        answer.extend(r*F(n, 16) for n in table[h])
    check(len(answer) == 45 and all((512*x).denominator == 1 for x in answer), 'D16_occupancy_512_lattice')
    return answer


spec_raw = saved(ROOT/'INPUT.json')
source_raw = saved(ROOT/'face_search.py')
proof_raw = saved(ROOT/'PROOF_ZH.md')
check(pin(spec_raw)['git_blob'] == 'b5389906439228dbac5326ffbb5a6822a2a70449', 'frozen_reader_input')
check(pin(source_raw)['git_blob'] == 'b67af3db97e1219501543b86943c84c730142fdb', 'frozen_source_read_as_data_only')
check(pin(proof_raw)['git_blob'] == '9d5edb77bc7effdd3e17ff7907cca4cf316ac8ea', 'frozen_proof')
spec = decoded(spec_raw)
data = {name: decoded(saved(p['path'], p)) for name, p in spec['files'].items()}
actual_raw = {p.name: saved(p) for p in sorted((ROOT/'actual').iterdir()) if p.is_file()}
check(set(actual_raw) == {'source.original.py', 'input.original.json', 'FACES.json', 'RESULT.json',
                        'RECEIPT.json', 'ARTIFACT_MANIFEST.json'}, 'exact_six_actual_names')
check(actual_raw['source.original.py'] == source_raw and actual_raw['input.original.json'] == spec_raw,
      'actual_source_and_input_originals')
actual = {n: decoded(raw) for n, raw in actual_raw.items() if n.endswith('.json')}
manifest = actual['ARTIFACT_MANIFEST.json']
check(manifest['complete_publication'] is True and manifest['manifest_excludes_itself'] is True,
      'complete_actual_manifest')
check(len(manifest['files']) == 5 and len({r['name'] for r in manifest['files']}) == 5, 'five_manifest_entries')
for row in manifest['files']:
    check(pin(actual_raw[row['name']]) == {k: row[k] for k in ('bytes', 'sha256', 'git_blob')}, 'actual_manifest_all_bytes')
receipt = actual['RECEIPT.json']
check(receipt['source'] == pin(source_raw) and receipt['input'] == pin(spec_raw), 'receipt_source_input')
for name, row in receipt['files_before_receipt'].items():
    check(pin(actual_raw[name]) == row, 'receipt_prepublication_bytes')
normal = decoded(saved(ROOT/'ROOT_NORMAL_EXECUTION.json'))
check(normal['terminal']['exit_code'] == 0 and normal['launch']['session_id'] == 9225, 'normal_exit_zero')
check(decoded(normal['terminal']['output'])['status'] == 'COMPLETE', 'normal_stdout_complete')

public = data['MAPPING_PUBLIC.original.json']
feature = data['MAPPING_FEATURE.original.json']
cache = data['EXP_CACHE.original.json']
certificates = data['CERTIFICATES.json']['complete_roots_only']
check(public['leaves'] == feature['leaves'] and public['variables'] == feature['variables'] and
      public['greater_equal_inequalities'] == feature['greater_equal_inequalities'], 'shared_saved_physical_tree_and_floors')
check(public['center_q32_raw'] == feature['center_q32_raw'] == cache['center_q32_raw'] == 2662452046,
      'common_saved_reward_center')
check(public['Q'] == feature['Q'] == 2**32 and cache['grid_bits'] == 192, 'fixed_numeric_grids')
check(rat(public['global_context_probability']) == rat(feature['global_context_probability']) == F(1, 8),
      'single_global_prior')
check(len(public['variables']) == 360 and len(public['leaves']) == 584, 'full_saved_dimensions')
for j, v in enumerate(public['variables']):
    check(v == {'index': j, 'context': j//45, 'node': (j%45)//5, 'action': j%5}, 'actual_variable_layout')
exp = {}
for row in cache['rows']:
    reward, lo, hi = row['reward_q32_raw'], int(row['lower_grid_integer']), int(row['upper_grid_integer'])
    check(reward not in exp and 0 < lo <= hi, 'unique_positive_saved_exp_endpoints')
    exp[reward] = (F(lo, 2**192), F(hi, 2**192))
check(len(exp) == 408, 'complete_saved_exp_cache')
c_lo, c_hi = [F(0)]*360, [F(0)]*360
Q_all = [[F(0)]*360 for _ in range(4)]
for leaf in public['leaves']:
    j = leaf['variable']
    chance = rat(leaf['chance'])
    check(j//45 == leaf['context'] and chance in (F(1), F(1, 2)), 'leaf_root_chance')
    check(leaf['shifted_exponent_numerator_q32'] == leaf['reward_q32_raw']-cache['center_q32_raw'],
          'unchanged_exp_center_shift')
    low, high = exp[leaf['reward_q32_raw']]
    c_lo[j] += chance*low
    c_hi[j] += chance*high
    for m in range(4):
        Q_all[m][j] += chance*rat(leaf['quality'][m])

# Independent stars-and-bars construction; no import/call of the search function.
compositions = []
for bars in combinations(range(1, 16), 4):
    cuts = (0,)+bars+(16,)
    compositions.append(tuple(cuts[i+1]-cuts[i] for i in range(5)))
check(len(compositions) == len(set(compositions)) == math.comb(15, 4) == 1365, 'stars_and_bars_complete')
P = set()
for table in compositions:
    hi = sorted(table, reverse=True)
    check((2*hi[0]+hi[1] <= 22) == all(2*table[i]+table[j] <= 22 for i in range(5) for j in range(5) if i != j),
          'top_two_guard_equivalence')
    if max(table) <= 10 and 2*hi[0]+hi[1] <= 22:
        P.add(table)
check(len(P) == 1320 and len(set(compositions)-P) == 45, 'P50_integer_membership_complete')
expected_roots = {(d, c) for d in ('public_history', 'actor_feature') for c in range(8)}
faces = {(r['domain'], r['context']): r for r in actual['FACES.json']}
summaries = {(r['domain'], r['context']): r for r in actual['RESULT.json']['roots']}
certs = {(r['domain'], r['context']): r for r in certificates}
check(len(faces) == len(summaries) == len(certs) == 16 and set(faces) == set(summaries) == set(certs) == expected_roots,
      'exact_sixteen_root_records')
roots = []
all_trials = 0
for key in sorted(expected_roots):
    domain, context = key
    original = public if domain == 'public_history' else feature
    face, result, cert = faces[key], summaries[key], certs[key]
    original_E_rows = [r for r in original['equalities'] if r['terms'][0][0]//45 == context]
    E = [dense(r, context) for r in original_E_rows if r['kind'] == 'flow']
    E += [dense(r, context) for r in original_E_rows if r['kind'] != 'flow']
    check(sorted(tuple(a)+tuple([b]) for a, b in E) ==
          sorted(tuple(a)+tuple([b]) for a, b in map(lambda r: dense(r, context), original_E_rows)),
          'certificate_order_preserves_complete_original_E_rows')
    G = own_local_rows(context, original)
    pi, mu, lam = [list(map(rat, cert['pricing'][name])) for name in ('equality_dual', 'local_dual', 'quality_dual')]
    check(len(E) == len(pi) == (14 if domain == 'public_history' else 29) and len(G) == len(mu) == 270 and len(lam) == 4,
          'full_matrix_dual_dimensions')
    check(all(x >= 0 for x in mu+lam), 'nonnegative_all_local_quality_duals')
    Q = [row[45*context:45*context+45] for row in Q_all]
    kappa = []
    for m in range(4):
        rows = [r for r in original['greater_equal_inequalities'] if r['kind'] == 'quality' and r['context'] == context and r['modality'] == m]
        check(len(rows) == 1, 'all_four_original_floors_present')
        a, b = dense(rows[0], context)
        check(a == Q[m], 'full_leaf_quality_matches_original_matrix')
        kappa.append(b)
    check(kappa == list(map(rat, cert['original_kappa'])), 'unchanged_original_kappa')
    cc, upper_coefficients = c_lo[45*context:45*context+45], c_hi[45*context:45*context+45]
    for j in range(45):
        check(sum((pi[i]*E[i][0][j] for i in range(len(E))), F(0))+
              sum((mu[i]*G[i][0][j] for i in range(270)), F(0))+
              sum((lam[m]*Q[m][j] for m in range(4)), F(0)) == cc[j], 'all_45_exact_dual_columns')
    L = inner(pi, [r[1] for r in E])+inner(mu, [r[1] for r in G])+inner(lam, kappa)
    x = list(map(rat, cert['primal_occupancy']))
    check(len(x) == 45 and all(v >= 0 for v in x), 'full_primal_nonnegative')
    for a, b in E:
        check(inner(a, x) == b, 'original_primal_flow_alias')
    for a, b in G:
        check(inner(a, x) >= b, 'original_primal_270_local_rows')
    for m in range(4):
        check(inner(Q[m], x) >= kappa[m], 'original_primal_four_floors')
    U = inner(upper_coefficients, x)
    check(L == inner(cc, x) == rat(cert['full_dual_value']) == rat(cert['cost_interval_same_primal'][0]) == rat(result['original_cost_lower']),
          'lower_primal_dual_saved_result_agreement')
    check(U == rat(cert['cost_interval_same_primal'][1]) and U >= L, 'same_primal_upper_rebuilt_from_saved_endpoints')
    check(cert['conditional_root_mass'] == 1 and rat(cert['global_prior']) == F(1, 8), 'root_one_and_global_eighth')
    baseline = list(map(rat, original['baseline_occupancy'][45*context:45*context+45]))
    for h in range(9):
        reach = F(1) if h == 0 else baseline[(h-1)//2]/2
        words = [16*baseline[5*h+i]/reach for i in range(5)]
        check(all(w.denominator == 1 for w in words) and tuple(map(int, words)) in P, 'saved_baseline_P50_D16_admitted')
    check(all(inner(a, baseline) == b for a, b in E) and all(inner(Q[m], baseline) >= kappa[m] for m in range(4)),
          'D16_feasible_class_nonempty_original_baseline')
    D = math.lcm(*(v.denominator for row in Q for v in row), *(k.denominator for k in kappa))
    check(str(D) == face['quality_lattice_D'] and D.bit_length() <= 72, 'exact_quality_lattice')
    check([[int(q*D) for q in row] for row in Q] == face['quality_integer_rows'] and
          [int(q*D) for q in kappa] == face['quality_floor_integer'], 'saved_integer_quality_rows')
    check(face['positive_quality_dual'] == [m for m in range(4) if lam[m] > 0], 'positive_lambda_exact_support')
    node_sets = []
    for h in range(9):
        constraints = []
        for i in range(5):
            if mu[5*h+i] > 0:
                constraints.append(('minimum', i, None))
            if mu[45+5*h+i] > 0:
                constraints.append(('maximum', i, None))
        pos = 90+20*h
        for i in range(5):
            for j in range(5):
                if i != j:
                    if mu[pos] > 0:
                        constraints.append(('ordered', i, j))
                    pos += 1
        allowed = set()
        for n in P:
            okay = True
            for mode, i, j in constraints:
                v = n[i]-1 if mode == 'minimum' else 10-n[i] if mode == 'maximum' else 22-2*n[i]-n[j]
                if v != 0:
                    okay = False
                    break
            if okay:
                allowed.add(n)
        check([list(n) for n in sorted(allowed)] == face['node_candidates'][h], 'all_positive_mu_node_face_candidates')
        node_sets.append(allowed)
    alias_rows = [r for r in original['equalities'] if r['kind'] != 'flow' and r['terms'][0][0]//45 == context]
    edges = set()
    for row in alias_rows:
        a, b = dense(row, context)
        nonzero = [(j, v) for j, v in enumerate(a) if v]
        check(len(nonzero) == 2 and b == 0 and {v for j, v in nonzero} == {-1, 1}, 'actual_pairwise_alias_row')
        u, v = nonzero[0][0], nonzero[1][0]
        check(u % 5 == v % 5 and u//5 > 0 and v//5 > 0 and (u//5-1)//2 == (v//5-1)//2,
              'alias_equal_action_equal_positive_reach')
        edges.add(tuple(sorted((u//5, v//5))))
    expected_edges = {(1, 2)} if domain == 'public_history' else {(1, 2), (3, 4), (5, 6), (7, 8)}
    check(edges == expected_edges and len(alias_rows) == 5*len(edges), 'actual_public_feature_alias_scope')
    parent = list(range(9))
    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i, j in edges:
        parent[find(j)] = find(i)
    groups = sorted(([h for h in range(9) if find(h) == r] for r in sorted({find(h) for h in range(9)})), key=lambda g: g[0])
    choice_sets = [set.intersection(*(node_sets[h] for h in group)) for group in groups]
    check(groups == face['groups'] and [[list(n) for n in sorted(s)] for s in choice_sets] == face['group_candidates'],
          'complete_alias_intersection_candidates')
    products = []
    for choice in product(*(sorted(s) for s in choice_sets)):
        table = [None]*9
        for group, counts in zip(groups, choice):
            for h in group:
                table[h] = counts
        products.append(tuple(table))
    recorded = [tuple(tuple(n) for n in row['counts']) for row in face['trials']]
    check(len(recorded) == len(set(recorded)) == len(products) == face['face_combinations'] == result['face_combinations'] and set(recorded) == set(products),
          'all_saved_face_combinations_exactly_once')
    check(len(products) <= spec['max_root_combinations'], 'actual_root_enumeration_budget')
    valid = 0
    trial_diagnostics = []
    for record, table in zip(face['trials'], recorded):
        xx = counts_to_u(table)
        for a, b in E:
            check(inner(a, xx) == b, 'trial_all_flow_alias')
        for mult, (a, b) in zip(mu, G):
            slack = inner(a, xx)-b
            check(slack >= 0 and (512*slack).denominator == 1, 'trial_local_slack_lattice')
            check(mult*slack == 0, 'trial_full_positive_mu_complementarity')
        margins = [inner(Q[m], xx)-kappa[m] for m in range(4)]
        for m in range(4):
            check((margins[m]*512*D).denominator == 1, 'trial_quality_slack_lattice')
        okay = all(v >= 0 for v in margins) and all(lam[m]*margins[m] == 0 for m in range(4))
        gap = inner(cc, xx)-L
        check(gap == inner(lam, margins) == rat(record['lower_cost_gap']), 'trial_exact_full_dual_defect_identity')
        check(record['quality_margin_numerators'] == [int(v*512*D) for v in margins] and
              record['quality_margin_denominator'] == str(512*D), 'trial_four_quality_margins_exact')
        check(record['all_quality_and_positive_dual_equalities'] is okay, 'trial_validity_and_positive_lambda_equalities')
        if okay:
            check(gap == 0, 'trial_feasible_equal_optimum')
            valid += 1
        trial_diagnostics.append({'counts': [list(n) for n in table], 'quality_feasible': all(v >= 0 for v in margins),
            'positive_lambda_equalities': all(lam[m]*margins[m] == 0 for m in range(4)), 'cost_gap': pack(gap)})
    all_trials += len(products)
    check(valid == result['feasible_optima'], 'saved_feasible_optima_count')
    delta = F(0)
    if valid:
        check(result['status'] == 'D16_OPTIMUM_EXISTS_ON_FIXED_ROOT' and rat(result['strict_cost_gap']) == 0,
              'positive_equal_optimum_status')
    else:
        positive = [v/512 for v in mu if v > 0]+[v/(512*D) for v in lam if v > 0]
        check(bool(positive), 'nonempty_positive_dual_support')
        delta = min(positive)
        check(delta > 0 and delta == rat(result['strict_cost_gap']), 'strict_positive_lattice_gap')
        check(result['status'] == 'NO_D16_ON_CMIN_OPTIMAL_FACE', 'complete_negative_face_status')
        check(L+delta == rat(result['D16_true_cost_lower']) and U == rat(result['same_LP_primal_true_cost_upper'])
              and L+delta-U == rat(result['separation_lower']), 'same_primal_true_exponent_separation_values')
        check(result['true_exponential_separation_proved'] is (L+delta > U), 'strict_true_exponent_separation_predicate')
    roots.append({'domain': domain, 'context': context, 'combinations': len(products), 'equal_optima': valid,
        'positive_local_duals': sum(v > 0 for v in mu), 'positive_quality_duals': [m for m in range(4) if lam[m] > 0],
        'quality_D': str(D), 'quality_D_bits': D.bit_length(), 'L': pack(L), 'U': pack(U), 'delta': pack(delta),
        'L_plus_delta_minus_U': pack(L+delta-U), 'trials': trial_diagnostics})

check(all_trials == actual['RESULT.json']['total_face_combinations'] == 34, 'all_34_stored_trial_records')
check(all_trials <= spec['max_total_combinations'], 'actual_total_enumeration_budget')
check(actual['RESULT.json']['status'] == 'COMPLETE' and actual['RESULT.json']['positive_compositions'] == 1365
      and actual['RESULT.json']['P50_integer_tables'] == 1320, 'complete_saved_result_summary')
global_bounds = []
for domain in ('public_history', 'actor_feature'):
    subset = [r for r in roots if r['domain'] == domain]
    L = sum((rat(r['L']) for r in subset), F(0))/8
    U = sum((rat(r['U']) for r in subset), F(0))/8
    d = sum((rat(r['delta']) for r in subset), F(0))/8
    check([r['context'] for r in subset if r['equal_optima'] == 0] == [1, 2, 3], 'six_actual_nonrealizable_roots')
    check(L+d > U, 'global_prior_once_true_exponent_separation')
    global_bounds.append({'domain': domain, 'root_prior': ['1', '8'], 'lower_LP': pack(L),
        'same_feasible_LP_primal_upper': pack(U), 'all_roots_D16_true_cost_lower': pack(L+d),
        'strict_separation_lower': pack(L+d-U), 'approximate_display_only': float(L+d-U),
        'depends_on_saved_exp_endpoint_enclosures': True, 'no_new_exp_or_log': True})

report = {'schema': 'hepta.p50.d16-face.independent-saved-data-peer.v1', 'passed': True,
    'check_count': sum(COUNTS.values()), 'check_groups': dict(sorted(COUNTS.items())),
    'all_inputs_and_six_actual_originals': PINS, 'positive_compositions': 1365, 'P50_integer_tables': 1320,
    'excluded_positive_tables': 45, 'saved_trials_checked': all_trials, 'roots': roots, 'global_conditional_bounds': global_bounds,
    'source_read_as_text_not_imported_or_executed': True, 'new_solver_pricing_DP_LP_model_exp_log_calls': 0,
    'baseline_P_counts_admitted_not_original_unguarded_F32_class': True, 'shared_NN_realization_claimed': False,
    'scope': 'Pure D16 conditional policies satisfying P50 and the original per-root four floors; whole-policy mixtures use a larger class.',
    'saved_exp_bounds_inherited_not_recomputed': True, 'wall_seconds': time.monotonic()-START}
raw = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
with (OUT/'INDEPENDENT_CHECKS.json').open('xb') as f:
    f.write(raw)
print(json.dumps({'passed': True, 'checks': report['check_count'], 'saved_trials': all_trials,
    'negative_roots': [[r['domain'], r['context']] for r in roots if r['equal_optima'] == 0],
    'report': pin(raw), 'new_solver_model_exp_log_calls': 0}))
