"""Portable public replay: hashes, retained native actions, both laws, exact DP."""
if not __debug__:
    raise RuntimeError('This verifier requires assertions; do not use -O or PYTHONOPTIMIZE.')

import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import lzma
from pathlib import Path
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
S = 1 << 32
ZERO = (F(0), F(0))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    raw = path.read_bytes()
    if path.suffix == '.gz':
        raw = gzip.decompress(raw)
    elif path.suffix == '.xz':
        raw = lzma.decompress(raw)
    return json.loads(raw)


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def interval(item):
    return F(item['lo']), F(item['hi'])


def counts(values):
    xs = list(values)
    return {'strict_positive': sum(x[0] > 0 for x in xs), 'exact_zero': sum(x == ZERO for x in xs),
        'strict_negative': sum(x[1] < 0 for x in xs), 'indeterminate': sum(x[0] <= 0 <= x[1] and x != ZERO for x in xs),
        'nonnegative': sum(x[0] >= 0 for x in xs), 'all_nonnegative': all(x[0] >= 0 for x in xs), 'total': len(xs)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Write a new replay receipt outside the package.')
    parser.add_argument('--owner-map', type=Path, help='Optional private SHA256-to-path map; performs exact head readback, never inference.')
    args = parser.parse_args()
    if args.report:
        args.report = args.report.expanduser().resolve()
        if args.report == ROOT or ROOT in args.report.parents:
            raise ValueError('The report must be outside the publication package.')
        if args.report.exists():
            raise FileExistsError('The report path must be new; existing files are never overwritten.')
        if not args.report.parent.is_dir():
            raise FileNotFoundError('Create the report parent directory before replay.')
    started = time.perf_counter()
    manifest = load(ROOT / 'MANIFEST.json')
    expected = set(manifest['files'])
    actual = {str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file()}
    assert actual - expected <= set(manifest['excluded_generated_receipts']) | {'MANIFEST.json'}
    for name, pin in manifest['files'].items():
        raw = (ROOT / name).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
        assert len(raw) <= 500 * 1024, name
    archive = load(ROOT / 'ARCHIVE_INDEX.json')
    transformed = 0
    with tempfile.TemporaryDirectory(prefix='hepta-ndu-public-replay-') as temporary:
        temp = Path(temporary)
        for entry in archive['archive_entries']:
            transform = entry['transform']
            if transform == 'byte_copy':
                assert sha((ROOT / entry['path']).read_bytes()) == entry['original_sha256']
            elif transform == 'gzip_to_xz_exact_raw':
                raw = lzma.decompress((ROOT / entry['path']).read_bytes())
                assert len(raw) == entry['raw_bytes'] and sha(raw) == entry['raw_sha256']
                (temp / ('raw_' + str(transformed) + '.json')).write_bytes(raw)
                transformed += 1
            elif transform == 'canonical_json_array_split_by_law_world':
                parts = []
                for part in entry['parts']:
                    packed = (ROOT / part['path']).read_bytes()
                    raw = lzma.decompress(packed)
                    assert sha(packed) == part['sha256'] and sha(raw) == part['raw_sha256']
                    assert len(raw) == part['raw_bytes']
                    parts.append(raw)
                raw = b'[' + b','.join(parts) + b']'
                assert len(raw) == entry['raw_bytes'] and sha(raw) == entry['raw_sha256']
                (temp / 'v2_details.json').write_bytes(raw)
                transformed += 1
            else:
                assert transform == 'json_public_view_omits_private_head'
                obj = load(ROOT / entry['path'])
                assert 'serialized_head_f64_le_hex' not in obj
                assert obj['public_view']['original_sha256'] == entry['original_sha256']
        details = load(temp / 'v2_details.json')
    u = module('frozen_exact_vertex_math', '01_v1_policy_proof/independent_audit.py')
    e = module('frozen_interval_environment', '03_independent_environment/evaluate_environment.py')
    paths = {k: '00_parent/inputs/' + k + '.response.json.gz' for k in ('original', 'belief_only', 'q_only', 'combined')}
    paths.update(v1='02_v1_weight_edit/native/response.json.gz', v2='04_v2_weight_edit/native/response.json.gz',
                 gradient='02_v1_weight_edit/gradient/native/response.json.gz')
    responses = {('joint' if k == 'combined' else k): load(ROOT / path) for k, path in paths.items()}
    actions = {}; action_checks = 0
    for name, response in responses.items():
        assert len(response['worlds']) == 2
        assert response['source_identity'] == responses['joint']['source_identity']
        assert response['original_sha256'] == responses['joint']['original_sha256']
        assert response['external_hidden_scores_or_graphs_accepted'] is False
        for wi in (0, 1):
            rows = response['worlds'][wi]['rows']; parent = responses['joint']['worlds'][wi]['rows']
            assert len(rows) == len(parent) == (442, 350)[wi]
            assert response['worlds'][wi]['public_sha256'] == responses['joint']['worlds'][wi]['public_sha256']
            selected = []
            for i, (row, baseline) in enumerate(zip(rows, parent)):
                assert set(row) == set(baseline)
                for key in row:
                    if key not in ('candidate_action', 'candidate_scores_f64_le_hex'):
                        assert row[key] == baseline[key], (name, wi, i, key)
                state_raw = bytes.fromhex(row['state_key_hex'])
                assert row['native_state_index'] == i and sha(state_raw) == row['state_sha256']
                assert json.loads(state_raw) == row['state']
                scores = u.exact_float_words(row['candidate_scores_f64_le_hex'])
                a = max((a for a, yes in enumerate(row['legal']) if yes), key=lambda a: (scores[a], -a))
                assert a == row['candidate_action']; selected.append(a); action_checks += 1
                if name in ('v1', 'v2', 'gradient'):
                    old = bytes.fromhex(baseline['candidate_scores_f64_le_hex'])
                    new = bytes.fromhex(row['candidate_scores_f64_le_hex'])
                    assert all(old[8*a:8*a+8] == new[8*a:8*a+8] for a in (0, 4, 5))
            actions[name, wi] = tuple(selected)
    expected_changes = {'v1': [(46, 4, 3), (67, 4, 3)],
        'v2': [(46, 4, 3), (67, 4, 3), (89, 4, 1), (136, 4, 1), (167, 4, 1)]}
    for name in ('v1', 'v2'):
        assert actions[name, 0] == actions['joint', 0]
        assert [(i, a, b) for i, (a, b) in enumerate(zip(actions['joint', 1], actions[name, 1])) if a != b] == expected_changes[name]
        receipt_path = ('02_v1_weight_edit' if name == 'v1' else '04_v2_weight_edit') + '/native/EXECUTION.json'
        receipt = load(ROOT / receipt_path); packed = (ROOT / paths[name]).read_bytes()
        assert sha(packed) == receipt['response_gzip_sha256'] and sha(gzip.decompress(packed)) == receipt['response_sha256']
        assert responses[name]['candidate_sha256'] == receipt['candidate_sha256']
        assert responses[name]['request_sha256'] == receipt['request_sha256'] and receipt['exit_code'] == 0
    assert all(actions['gradient', wi] == actions['v1', wi] for wi in (0, 1))
    assert responses['gradient']['cohort_quality'] == responses['v1']['cohort_quality']
    law = load(ROOT / '03_independent_environment/DERIVED_LAW.json.gz')
    ref = load(ROOT / 'reference/ENVIRONMENT_REFERENCE.json')
    domain_counts = []; value_checks = difference_checks = law_checks = 0; summaries = []
    for wi in (0, 1):
        public = load(ROOT / ('reference/world_' + ('0000', '0032')[wi] + '_PUBLIC.json'))
        env = e.Environment(ref, public)
        rows = responses['joint']['worlds'][wi]['rows']
        for i, (row, lr) in enumerate(zip(rows, law[wi]['rows'])):
            s = row['state']; history = tuple((v['observation_tick'], v['observation']) for v in s['history'])
            assert row['legal'] == e.legal(public, s)
            assert e.band(env.posterior(s['tick'], history)) == lr['endpoint_f64_le_hex']; law_checks += 1
            for b in lr['branches']:
                outcome = b['outcome']; due = e.due(public, s, b['action'])
                if due is None:
                    assert outcome is None; probability = e.ONE
                else:
                    fail = e.point(public['failure_probability'])
                    probability = fail if outcome == 'failure' else e.mul(e.comp(fail), env.predictive(s['tick'], history)[outcome])
                assert e.band(probability) == b['normalized_probability_f64_le_hex']
                assert e.successor(public, s, b['action'], outcome) == rows[b['child']]['state']; law_checks += 1
        for law_name in ('stored_native', 'normalized_CTMC_fitted_decoder'):
            recorded = next(d for d in details if d['world'] == wi and d['law'] == law_name)
            posterior = []; edges = []
            for i, row in enumerate(rows):
                lr = law[wi]['rows'][i]
                if law_name == 'stored_native':
                    word = row['verifier_endpoint_f64_le_hex']
                    branches = [(b['action'], b['next_native_state_index'], b['fee_f64_le_hex'], b['normalized_probability_f64_le_hex']) for b in row['branches']]
                else:
                    word = lr['endpoint_f64_le_hex']
                    branches = [(b['action'], b['child'], b['fee_f64_le_hex'], b['normalized_probability_f64_le_hex']) for b in lr['branches']]
                posterior.append(u.mass(word)); group = defaultdict(list)
                for a, j, fw, pw in branches:
                    fee, = u.exact_float_words(fw); p = u.mass(pw)
                    assert p[0] > 0 and 0 <= fee <= 1 and rows[j]['state']['tick'] > row['state']['tick']
                    group[a].append((j, round(fee*S), p))
                assert all(bool(group.get(a)) == row['legal'][a] for a in (1, 2, 3)); edges.append(group)
            domain = {(i, 0) for i in range(len(rows))}; frontier = list(domain)
            for i, c in frontier:
                for bs in edges[i].values():
                    for j, fee, _ in bs:
                        if (j, c+fee) not in domain:
                            domain.add((j, c+fee)); frontier.append((j, c+fee))
            assert len(domain) == (3010, 2209)[wi]
            assert domain == {(r['state'], r['cost_raw']) for r in recorded['rows']}
            ordered = sorted(domain, key=lambda x: (-rows[x[0]]['state']['tick'], x[0], x[1]))
            values = {}; delta = {}; names = ('original', 'belief_only', 'joint', 'v1', 'v2')
            for name in names:
                assert tuple(recorded['actions_from_native_scores'][name]) == actions[name, wi]
                for i, c in ordered:
                    a = actions[name, wi][i]
                    if a in (0, 4, 5):
                        v = u.affine(posterior[i], *u.coefficients(a, c))
                    else:
                        bs = edges[i][a]; v = u.mix([p for _, _, p in bs], [values[name, j, c+f] for j, f, _ in bs])
                    values[name, i, c] = v
            pairs = [('v2', old) for old in names[:-1]] + [('v1', 'belief_only')]
            for new, old in pairs:
                for i, c in ordered:
                    direct = u.minus(values[new, i, c], values[old, i, c]); a, b = actions[new, wi][i], actions[old, wi][i]
                    if a in (0, 4, 5) and b in (0, 4, 5):
                        x, y = u.coefficients(a, c); z, w = u.coefficients(b, c); coupled = u.affine(posterior[i], x-z, y-w)
                    elif a == b:
                        bs = edges[i][a]; coupled = u.mix([p for _, _, p in bs], [delta[new, old, j, c+f] for j, f, _ in bs])
                    else:
                        coupled = direct
                    delta[new, old, i, c] = (max(direct[0], coupled[0]), min(direct[1], coupled[1]))
            for r in recorded['rows']:
                i, c = r['state'], r['cost_raw']
                for name in names:
                    assert values[name, i, c] == interval(r['values'][name]); value_checks += 1
                for a, b in pairs:
                    assert delta[a, b, i, c] == interval(r['deltas'][a+'-'+b]); difference_checks += 1
            comparison = {a+'-'+b: counts(delta[a, b, i, c] for i, c in domain) for a, b in pairs}
            assert all(comparison['v2-'+name]['all_nonnegative'] for name in names[:-1])
            assert delta['v2', 'joint', 0, 0] == ZERO
            negatives = sorted({i for i, c in domain if delta['v1', 'belief_only', i, c][1] < 0})
            assert negatives == ([89, 136, 167] if wi == 1 and law_name != 'stored_native' else [])
            summaries.append({'law': law_name, 'world': wi, 'native_states': len(rows), 'augmented_states': len(domain),
                'comparisons': comparison, 'v2_minus_joint_root_exact_zero': True, 'preserved_v1_negative_states': negatives})
            domain_counts.append(len(domain))
    owner = {'performed': False, 'scope': 'Public replay verifies retained responses, not owner checkpoint inference or execution authenticity.'}
    if args.owner_map:
        owner = module('owner_weight_check', 'owner_check.py').check(args.owner_map, ROOT, responses, u)
    receipt = {'schema': 'hepta.ndu-portable-public-replay.v1', 'status': 'PASS', 'files_hashed': len(expected),
        'manifest_sha256': sha((ROOT/'MANIFEST.json').read_bytes()), 'transformed_raw_artifacts_verified': transformed,
        'native_score_argmax_checks': action_checks, 'endpoint_and_branch_regenerations': law_checks,
        'exact_value_checks': value_checks, 'exact_difference_checks': difference_checks, 'worlds': summaries,
        'gradient_v1_actions_and_native_quality_equal': True, 'owner_input_mode': owner,
        'new_training_steps': 0, 'new_solver_calls': 0, 'new_native_calls': 0, 'hidden_holdout': False,
        'wall_seconds': time.perf_counter()-started}
    output = json.dumps(receipt, sort_keys=True, indent=2) + '\n'
    if args.report:
        with args.report.open('x', encoding='utf-8') as destination:
            destination.write(output)
    print(output)


if __name__ == '__main__':
    main()
