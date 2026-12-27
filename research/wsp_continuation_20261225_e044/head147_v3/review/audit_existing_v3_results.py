"""Independent read-only artifact/numeric audit. No Actor, fit, or world sampling."""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
signal.setitimer(signal.ITIMER_REAL, 60)
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument('--run-root', type=Path, required=True)
parser.add_argument('--packet-parent', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
started, cpu = time.monotonic(), time.process_time()
run_root = args.run_root
root = run_root / 'evaluate/work-head147-v3-evaluate/experiment'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def rational_identity(number):
    numerator = abs(number.numerator).to_bytes((abs(number.numerator).bit_length()+7)//8, 'big')
    denominator = number.denominator.to_bytes((number.denominator.bit_length()+7)//8, 'big')
    encoded = bytes([number < 0]) + len(numerator).to_bytes(8, 'big') + numerator
    encoded += len(denominator).to_bytes(8, 'big') + denominator
    return hashlib.sha256(encoded).hexdigest()


def words(values):
    array = np.asarray(values, dtype='<f8')
    assert np.isfinite(array).all()
    return array.tobytes()


def checkpoint_values(raw):
    obj = json.loads(gzip.decompress(raw))
    network = obj['network']
    assert set(network) == {'w1', 'b1', 'w2', 'b2'}
    assert np.asarray(network['w1']).shape == (48, 85)
    assert np.asarray(network['b1']).shape == (48,)
    assert np.asarray(network['w2']).shape == (4, 48)
    assert np.asarray(network['b2']).shape == (4,)
    head = [list(map(float, network['w2'][a])) + [float(network['b2'][a])] for a in range(3)]
    protected = (words(network['w1']) + words(network['b1'])
                 + words(network['w2'][3:]) + words(network['b2'][3:]))
    semantic = dict(obj)
    semantic.pop('network')
    return obj, head, protected, canonical(semantic)


protocol = load(root / 'PROTOCOL.json')
result = load(root / 'RESULT.json')
statistics = load(root / 'STATISTICS.json')
seal = load(root / 'CANDIDATES_SEALED.json')
materialization = load(root / 'FULL_MATERIALIZATION.json')
fit = load(root / 'FIT_COMPLETE.json')
details = load(root / 'FIT_DETAILS.private.json.gz')
labels = protocol['report_all']
assert len(labels) == 14 and len(set(labels)) == 14 and labels[0] == 'e6'
assert protocol['primary_comparison'] == ['selected_direct', 'selected_adam']
assert len(protocol['shadow_prices']) == 4
protocol_pin = pin((root / 'PROTOCOL.json').read_bytes())
entry_pin = protocol['sources']['cloud_entry.py']
phase_audits = {}
prior_wrapper = None

for phase in ('fit', 'select', 'materialize', 'evaluate'):
    folder = run_root / phase
    experiment = folder / ('work-head147-v3-' + phase) / 'experiment'
    packet = args.packet_parent / ('cloud_head147_v3_' + phase)
    local = load(folder / 'LOCAL_STAGE_COMPLETE.json')
    wrapper = load(folder / 'results' / ('head147_' + phase + '_receipt.json'))
    request = load(packet / 'REQUEST.json')
    assert request['phase'] == local['phase'] == wrapper['phase'] == phase
    assert request['protocol'] == protocol_pin == pin((experiment / 'PROTOCOL.json').read_bytes())
    assert local['completed'] and wrapper['completed']
    assert local['provider'] == 'local_explicit_fallback' and not local['cloud_scientific_execution']
    assert local['source_entry'] == wrapper['source_entry'] == entry_pin == pin((packet / 'cloud_entry.py').read_bytes())
    assert local['limits'] == {'RLIMIT_CPU': [45, 46], 'RLIMIT_AS': [1 << 30, 1 << 30],
                               'RLIMIT_FSIZE': [4 << 20, 4 << 20], 'RLIMIT_CORE': [0, 0], 'RLIMIT_NOFILE': [64, 64]}
    assert local['wall_timer_seconds'] == 60 and len(local['affinity']) == 1 and local['nice'] >= 15
    assert 0 < local['CPU_seconds'] < 45 and 0 < local['wall_seconds'] < 60
    assert wrapper['runtime'] == fit['runtime'] == seal['runtime'] == materialization['runtime'] == result['runtime']
    with zipfile.ZipFile(packet / 'sources.zip') as archive:
        assert set(archive.namelist()) == set(protocol['sources'])
        for name, identity in protocol['sources'].items():
            assert pin(archive.read(name)) == identity
            assert pin((folder / ('work-head147-v3-' + phase) / 'source' / name).read_bytes()) == identity
    files = {p.relative_to(experiment).as_posix(): p for p in experiment.rglob('*') if p.is_file()}
    bundled = set()
    for kind in ('core', 'checkpoints'):
        archive_path = folder / 'results' / ('head147_' + phase + '_' + kind + '.zip')
        wrapper_key = 'checkpoint_bundle' if kind == 'checkpoints' else 'core_bundle'
        assert pin(archive_path.read_bytes()) == wrapper[wrapper_key]
        assert archive_path.stat().st_size <= 4 << 20
        with zipfile.ZipFile(archive_path) as archive:
            assert len(archive.namelist()) == len(set(archive.namelist()))
            for name in archive.namelist():
                assert name not in bundled and name in files
                assert archive.read(name) == files[name].read_bytes()
                bundled.add(name)
    assert bundled == set(files)
    if prior_wrapper is not None:
        for input_entry, kind in zip(request['bundles'], ('core_bundle', 'checkpoint_bundle')):
            assert {k: input_entry[k] for k in ('bytes', 'sha256')} == prior_wrapper[kind]
            assert pin((packet / input_entry['name']).read_bytes()) == prior_wrapper[kind]
    if phase in ('fit', 'select'):
        assert 'nominal_raw' not in load(experiment / 'MODEL.private.json.gz')
        assert not (packet / 'ORIGINAL_CHECKPOINT.private.json.gz').exists()
        assert not (experiment / 'FULL_BASE.private.json.gz').exists()
        assert not (experiment / 'EVALUATION_LAW.private.json').exists()
    if phase != 'evaluate':
        assert not any(name.startswith('TEST_') for name in files)
    if phase == 'fit':
        assert wrapper['fit_receipt'] == pin((experiment / 'FIT_COMPLETE.json').read_bytes())
    elif phase == 'select':
        assert request['fit_sha256'] == pin((experiment / 'FIT_COMPLETE.json').read_bytes())['sha256']
        assert wrapper['seal'] == pin((experiment / 'CANDIDATES_SEALED.json').read_bytes())
    elif phase == 'materialize':
        assert request['seal_sha256'] == wrapper['seal_sha256'] == result['seal_sha256']
        assert wrapper['materialization'] == pin((experiment / 'FULL_MATERIALIZATION.json').read_bytes())
        assert pin((packet / 'ORIGINAL_CHECKPOINT.private.json.gz').read_bytes()) == protocol['checkpoint']
    else:
        assert request['seal_sha256'] == result['seal_sha256'] == pin((experiment / 'CANDIDATES_SEALED.json').read_bytes())['sha256']
        assert request['materialization_sha256'] == result['materialization_sha256'] == pin((experiment / 'FULL_MATERIALIZATION.json').read_bytes())['sha256']
        assert wrapper['result'] == pin((experiment / 'RESULT.json').read_bytes())
        assert wrapper['statistics'] == pin((experiment / 'STATISTICS.json').read_bytes())
    phase_audits[phase] = {'bundled_files_verified': len(files), 'local_receipt': pin((folder / 'LOCAL_STAGE_COMPLETE.json').read_bytes()),
                           'CPU_seconds': local['CPU_seconds'], 'wall_seconds': local['wall_seconds'],
                           'peak_RSS_KiB': local['peak_RSS_KiB'], 'resource_limits_recorded': True}
    prior_wrapper = wrapper

for recorded in (fit, seal, materialization, result):
    assert recorded['source_pins'] == protocol['sources']
    assert not recorded['production_adoption']
assert not fit['independent_law_loaded'] and not seal['independent_law_loaded']
assert fit['test_worlds_generated'] == seal['test_worlds_generated'] == materialization['test_worlds_generated'] == 0
randomness = load(root / 'TEST_RANDOMNESS_AFTER_SEAL.json')
assert randomness['seal_sha256'] == result['seal_sha256']
assert randomness['materialization_sha256'] == result['materialization_sha256']
assert len({protocol['train_seed'], protocol['selection_seed'], randomness['seed']}) == 3
assert [len(load(root / name)) for name in ('TRAIN_PUBLICS.json', 'SELECTION_PUBLICS.json', 'TEST_PUBLICS.json')] == [32, 16, 64]
assert pin((root / 'COMPILED_QUADRATICS.npz').read_bytes()) == fit['quadratics']
assert pin((root / 'FIT_DETAILS.private.json.gz').read_bytes()) == fit['fit_details']

base_raw = (root / 'MODEL.private.json.gz').read_bytes()
base, old, protected, semantic = checkpoint_values(base_raw)
assert pin(base_raw) == protocol['model']
assert len(protected) == 4177 * 8
radius = F(protocol['radius'])
edits = {}
for label, entry in seal['candidate_files'].items():
    raw = (root / entry['file']).read_bytes()
    assert pin(raw) == {k: entry[k] for k in ('bytes', 'sha256')}
    candidate, new, unedited, fields = checkpoint_values(raw)
    assert protected == unedited and semantic == fields
    recipe = (root / entry['recipe']['file']).read_bytes()
    assert pin(recipe) == {k: entry['recipe'][k] for k in ('bytes', 'sha256')}
    requested = np.frombuffer(recipe, dtype='<f8').reshape(3, 49)
    realized = [[F(new[a][j]) - F(old[a][j]) for j in range(49)] for a in range(3)]
    requested_exact = [[F(float(requested[a, j])) for j in range(49)] for a in range(3)]
    norm = sum((x*x for row in realized for x in row), F(0))
    request_norm = sum((x*x for row in requested_exact for x in row), F(0))
    for a in range(3):
        for j in range(49):
            want = old[a][j] if requested[a, j] == 0 else old[a][j] + float(requested[a, j])
            assert struct.pack('<d', want) == struct.pack('<d', new[a][j])
    assert norm <= radius**2 and norm == F(entry['edit']['actual_norm_squared'])
    assert request_norm == F(entry['edit']['requested_norm_squared'])
    assert pin(words(new)) == entry['saved_head']
    changed = sum(struct.pack('<d', old[a][j]) != struct.pack('<d', new[a][j]) for a in range(3) for j in range(49))
    assert changed == entry['edit']['changed_saved_coordinates']
    edits[label] = {'realized': realized, 'requested': requested_exact, 'changed': changed, 'norm': norm,
                    'realized_equals_requested': realized == requested_exact}

quad = np.load(root / 'COMPILED_QUADRATICS.npz', allow_pickle=False)
g, b, c = quad['gram'], quad['rhs'], quad['constant']
assert g.shape == (3, 49, 49) and b.shape == (4, 3, 49) and c.shape == (4,)
assert np.array_equal(g, g.transpose(0, 2, 1))
G = [[[F(float(g[a, i, j])) for j in range(49)] for i in range(49)] for a in range(3)]
margin = F(protocol['ridge']) / 2
ldl_checked = 0
for a in range(3):
    L = [[F(0)]*49 for _ in range(49)]
    D = []
    for i in range(49):
        pivot = G[a][i][i] - margin - sum((L[i][k]**2 * D[k] for k in range(i)), F(0))
        assert pivot > 0 and pivot == F(details['exact_LDL_pivots'][a][i])
        D.append(pivot)
        L[i][i] = 1
        for j in range(i+1, 49):
            L[j][i] = (G[a][j][i] - sum((L[j][k]*L[i][k]*D[k] for k in range(i)), F(0))) / pivot
        ldl_checked += 1

proofs = {}
for k, price in enumerate(protocol['shadow_prices']):
    family = details['prices'][price]
    shared = max(F(family['direct'][kind]['lower_bound']) for kind in ('planned_certificate', 'realized_certificate'))
    for method in ('direct', 'adam'):
        label = method + '_l' + str(k) + '_raw'
        row = family[method]
        audited = {}
        for kind, key in (('planned_certificate', 'requested'), ('realized_certificate', 'realized')):
            cert = row[kind]
            x = edits[label][key]
            mu = F(cert['multiplier'])
            assert mu >= 0
            objective, residual, norm = F(float(c[k])), F(0), F(0)
            for a in range(3):
                for i in range(49):
                    product = sum((G[a][i][j]*x[a][j] for j in range(49)), F(0))
                    target = F(float(b[k, a, i]))
                    objective += x[a][i]*(product - 2*target)
                    residual += (product + mu*x[a][i] - target)**2
                    norm += x[a][i]**2
            lower = objective + mu*(norm-radius**2) - residual/(margin+mu)
            assert norm <= radius**2
            for field, actual in [('objective', objective), ('lower_bound', lower), ('norm_squared', norm),
                                  ('residual_squared', residual), ('gap', objective-lower), ('gap_to_shared_lower_bound', objective-shared)]:
                assert F(cert[field]) == actual, (label, kind, field)
            audited[kind] = {'objective': float(objective), 'gap_to_shared_lower_bound': float(objective-shared)}
        proofs[label] = audited

full_base_raw = (root / 'FULL_BASE.private.json.gz').read_bytes()
full_base, _, full_protected, _ = checkpoint_values(full_base_raw)
assert pin(full_base_raw) == protocol['checkpoint'] == materialization['base']
reduced_base = dict(full_base)
reduced_base.pop('nominal_raw')
assert canonical(reduced_base) == canonical(base)
assert full_protected == protected
assert set(materialization['full_checkpoints']) == set(labels)
unique = set()
for label, entry in materialization['full_checkpoints'].items():
    raw = (root / entry['file']).read_bytes()
    assert pin(raw) == {k: entry[k] for k in ('bytes', 'sha256')}
    full, head, unedited, _ = checkpoint_values(raw)
    assert unedited == protected and pin(words(head)) == entry['saved_head']
    unique.add(pin(raw)['sha256'])
    if label in ('e6', 'zero147'):
        assert raw == full_base_raw
    else:
        reduced = dict(full)
        assert reduced.pop('nominal_raw') == full_base['nominal_raw']
        learner = json.loads(gzip.decompress((root / seal['candidate_files'][label]['file']).read_bytes()))
        assert canonical(reduced) == canonical(learner)

restored = {}
pre_root = run_root / 'materialize/work-head147-v3-materialize/experiment'
for label, entry in materialization['staging'].items():
    before_stage = (pre_root / entry['file']).read_bytes()
    after_stage = (root / entry['file']).read_bytes()
    full_entry = materialization['full_checkpoints'][label]
    immutable = (root / full_entry['file']).read_bytes()
    receipt = result['rollback'][label]
    assert before_stage == immutable and before_stage != full_base_raw
    assert pin(before_stage) == {k: entry[k] for k in ('bytes', 'sha256')} == receipt['staged_candidate']
    assert after_stage == full_base_raw
    assert receipt['status'] == 'rejected_and_restored_before_bytes'
    assert receipt['before'] == receipt['after'] == pin(full_base_raw)
    assert (pre_root / full_entry['file']).read_bytes() == immutable
    restored[label] = {'before_candidate': pin(before_stage), 'after_exact_original': pin(after_stage), 'immutable_candidate_retained': True}


def ge(left, right):
    if left['exact_rational_identity_sha256'] == right['exact_rational_identity_sha256']:
        return True
    if left['lower'] >= right['upper']:
        return True
    if left['upper'] < right['lower']:
        return False
    if 'exact' in left and 'exact' in right:
        return F(left['exact']) >= F(right['exact'])
    raise AssertionError('selection comparison not decidable from retained exact/outward summaries')


def gt(left, right):
    if left['exact_rational_identity_sha256'] == right['exact_rational_identity_sha256']:
        return False
    if left['lower'] > right['upper']:
        return True
    if left['upper'] <= right['lower']:
        return False
    if 'exact' in left and 'exact' in right:
        return F(left['exact']) > F(right['exact'])
    raise AssertionError('selection strict comparison unresolved')


metrics = seal['selection_metrics']
menu = [label.removesuffix('_raw') + '_a' + str(alpha) for label in fit['candidate_files'] for alpha in protocol['alpha_menu']]
for label in menu:
    value, base_metric = metrics[label], metrics['e6']
    gates = {'mean': ge(value['mean'], base_metric['mean']), 'risk': ge(base_metric['pooled_CVaR95'], value['pooled_CVaR95']),
             'calls': ge(base_metric['calls'], value['calls'])}
    assert gates == seal['decisions'][label]
for method in ('direct', 'adam'):
    for only_zero in (False, True):
        chosen = 'e6'
        for label in menu:
            if not label.startswith(method + '_') or only_zero and not label.startswith(method + '_l0_'):
                continue
            if all(seal['decisions'][label].values()) and gt(metrics[label]['J'], metrics[chosen]['J']):
                chosen = label
        output_label = ('noprice_' if only_zero else 'selected_') + method
        assert seal['selected'][output_label] == chosen
        raw_label, alpha_text = chosen.rsplit('_a', 1)
        raw_recipe = np.frombuffer((root / fit['candidate_files'][raw_label + '_raw']['recipe']['file']).read_bytes(), dtype='<f8')
        recipe = (root / seal['candidate_files'][output_label]['recipe']['file']).read_bytes()
        assert (raw_recipe * float(alpha_text)).astype('<f8').tobytes() == recipe

records = load(root / 'TEST_PMF_RECORDS.private.json.gz')
n = len(records)
assert n == protocol['test_worlds'] == 64 and len(result['world_audits']) == n
physical = sum(x['physical_states'] for x in result['world_audits'])
augmented = sum(x['augmented_states'] for x in result['world_audits'])
count = result['counts']
assert count['worlds_prepared'] == n and count['original_encoder_forward_rows'] == physical
assert count['augmented_states'] == augmented
assert count['logical_candidate_world_evaluations'] == n*len(labels)
assert count['checkpoint_world_evaluations'] == n*len(unique)
assert count['identical_checkpoint_action_reuses'] == n*(len(labels)-len(unique))
assert count['representation_cache_hits'] == physical*len(unique)
assert count['uncached_predict_qualifications'] == 3*n*len(unique)
assert count['actual_original_predict_calls'] == count['representation_cache_hits'] + count['uncached_predict_qualifications']
assert count['original_actor_bit_qualifications'] == 3*n
assert count['zero_edit_score_word_checks'] == physical
assert materialization['actual_original_predict_calls'] == 6*len(seal['candidate_files'])
for case, world in zip(records, result['world_audits']):
    assert set(case['actions']) == set(labels)
    assert all(v['bytes'] == world['augmented_states'] for v in case['actions'].values())
    assert case['actions']['zero147'] == case['actions']['e6']
    assert case['actions']['selected_adam'] == case['actions']['noprice_adam']
    assert set(case['laws']) == {'learned', 'independent'}

bootstrap_config = protocol['statistics']
weight = np.random.default_rng(bootstrap_config['bootstrap_seed']).multinomial(n, np.full(n, 1/n), size=bootstrap_config['bootstrap_replicates'])/n
assert hashlib.sha256(weight.astype('<f8').tobytes()).hexdigest() == statistics['resample_weights_sha256']
quality = {}
statistics_checked = 0
for law in ('learned', 'independent'):
    exact_metrics, boot, means, calls = {}, {}, {}, {}
    for label in labels:
        rows = [case['laws'][law][label] for case in records]
        pooled = defaultdict(F)
        for row in rows:
            pmf = [(F(x), F(p)) for x, p in row['payoff']]
            assert sum((p for _, p in pmf), F(0)) == 1
            assert all(-3 <= x <= 1 and p >= 0 for x, p in pmf)
            assert sum((x*p for x, p in pmf), F(0)) == F(row['mean'])
            assert 1 <= F(row['calls']) <= 7
            for x, mass in pmf:
                pooled[x] += mass/n
        mean = sum((x*p for x, p in pooled.items()), F(0))
        average_calls = sum((F(row['calls']) for row in rows), F(0))/n
        tail_left, tail_loss = F(1, 20), F(0)
        for x, mass in sorted(pooled.items()):
            take = min(tail_left, mass)
            tail_loss -= x*take
            tail_left -= take
            if not tail_left:
                break
        assert not tail_left
        cvar = tail_loss*20
        actual = {'mean': mean, 'calls': average_calls, 'pooled_CVaR95': cvar, 'J': mean-cvar/4-average_calls/100}
        eta_fixed = F(protocol['eta'])
        hinge = sum((mass*max(-reward-eta_fixed, F(0)) for reward, mass in pooled.items()), F(0))
        actual['F_eta'] = mean - 5*hinge - average_calls/100 - eta_fixed/4
        actual['eta_gap'] = actual['J'] - actual['F_eta']
        for key, number in actual.items():
            recorded = result['metrics'][law][label][key]
            assert recorded['exact_rational_identity_sha256'] == rational_identity(number), (law, label, key)
            assert F(recorded['lower']) <= number <= F(recorded['upper'])
            if 'exact' in recorded:
                assert F(recorded['exact']) == number
        exact_metrics[label] = actual
        support = sorted(pooled)
        positions = {x: i for i, x in enumerate(support)}
        mass = np.zeros((n, len(support)))
        for i, row in enumerate(rows):
            for x, p in row['payoff']:
                mass[i, positions[F(x)]] += float(F(p))
        rewards = np.asarray([float(x) for x in support])
        means[label] = np.asarray([float(F(row['mean'])) for row in rows])
        calls[label] = np.asarray([float(F(row['calls'])) for row in rows])
        mixed = weight @ mass
        crossing = np.argmax(np.cumsum(mixed, axis=1) >= .05, axis=1)
        eta = -rewards[crossing]
        # Alternative CVaR support expression, distinct from fractional-tail implementation.
        tail = eta + 20*np.sum(mixed*np.maximum(-rewards[None, :]-eta[:, None], 0), axis=1)
        mean_boot, calls_boot = weight @ means[label], weight @ calls[label]
        boot[label] = {'mean': mean_boot, 'calls': calls_boot, 'pooled_CVaR95': tail, 'J': mean_boot-tail/4-calls_boot/100}
    assert exact_metrics['e6'] == exact_metrics['zero147']
    for label in ('selected_direct', 'selected_adam'):
        x, y = exact_metrics[label], exact_metrics['e6']
        gates = {'mean': x['mean'] >= y['mean'], 'risk': x['pooled_CVaR95'] <= y['pooled_CVaR95'], 'calls': x['calls'] <= y['calls']}
        assert gates == result['finite_test_gates'][law][label]
        failures = [key for key in ('mean', 'risk', 'calls') if not gates[key]]
        assert failures == result['rollback'][label]['finite_test_failed_gates'][law]
    for first, second in bootstrap_config['contrasts']:
        recorded = statistics['laws'][law]['contrasts'][first+' minus '+second]
        for key in ('mean', 'pooled_CVaR95', 'calls', 'J'):
            exact_point = exact_metrics[first][key]-exact_metrics[second][key]
            interval = np.quantile(boot[first][key]-boot[second][key], [.025, .975])
            assert abs(recorded[key]['point']-float(exact_point)) < 1e-11
            assert np.max(abs(np.asarray(recorded[key]['pointwise_percentile95'])-interval)) < 1e-11
            statistics_checked += 1
        for key, array, width in [('mean', means[first]-means[second], 8), ('calls', calls[first]-calls[second], 12)]:
            half = width*math.sqrt(math.log(40)/(2*n))
            point = float(np.mean(array))
            expected = [max(-width/2, point-half), min(width/2, point+half)]
            assert np.max(abs(np.asarray(recorded[key]['Hoeffding95'])-expected)) < 1e-11
    quality[law] = {'exact_pooled_metrics': {label: {key: float(v) for key, v in values.items()} for label, values in exact_metrics.items()},
                    'primary': statistics['laws'][law]['contrasts']['selected_direct minus selected_adam'],
                    'selected_minus_baseline': {label: {key: float(exact_metrics[label][key]-exact_metrics['e6'][key]) for key in ('mean', 'pooled_CVaR95', 'calls', 'J')} for label in ('selected_direct', 'selected_adam')}}

report = {'schema': 'independent-existing-head147-v3-result-audit-v1', 'passed': True,
          'scope': {'new_worlds': 0, 'new_fits': 0, 'Actor_forwards': 0, 'candidate_mutations': 0,
                    'uses_existing_test_records_only': True, 'new_test_evaluation': False,
                    'recomputed': 'artifact identities, exact saved-word norms and quadratic certificates, exact pooled PMFs, declared paired bootstrap'},
          'protocol': protocol_pin, 'result': pin((root/'RESULT.json').read_bytes()), 'statistics': pin((root/'STATISTICS.json').read_bytes()),
          'phases': phase_audits, 'selection_recomputed_from_outward_summaries': seal['selected'],
          'checkpoint_edits_verified': {label: {'changed_coordinates': entry['changed'], 'actual_norm_squared': str(entry['norm']),
                                                'actual_norm': math.sqrt(float(entry['norm'])), 'realized_equals_requested': entry['realized_equals_requested']} for label, entry in edits.items()},
          'exact_LDL_pivots_recomputed': ldl_checked, 'quadratic_certificates': proofs,
          'unique_test_checkpoint_files': len(unique), 'evaluation_count_identities_verified': count,
          'rollback': restored, 'statistic_contrast_metric_checks': statistics_checked, 'quality': quality,
          'limitations': ['No independent Actor rerun; forward claims are audited source and receipt/counter consistency.',
                         'No independent regeneration of worlds; fresh-test ordering is audited through frozen code and stage artifact chain.',
                         'Bootstrap intervals are pointwise approximate conditional-model intervals, not simultaneous selection guarantees.',
                         'Proxy certificate does not establish Actor or NDU global optimality.'],
          'CPU_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-started,
          'peak_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          'auditor_source': pin(Path(__file__).read_bytes())}
signal.setitimer(signal.ITIMER_REAL, 0)
with args.output.open('x') as stream:
    json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write('\n')
print(json.dumps({'passed': True, 'exact_LDL_pivots': ldl_checked, 'candidate_edits': len(edits),
                  'statistics_checks': statistics_checked, 'CPU_seconds': report['CPU_seconds'], 'output': str(args.output)}))
