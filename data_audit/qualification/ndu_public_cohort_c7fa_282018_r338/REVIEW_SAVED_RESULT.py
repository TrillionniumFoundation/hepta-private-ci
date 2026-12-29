"""Root review of saved cohort execution, identities, counts and summary arithmetic."""
import base64
import hashlib
import json
import math
from pathlib import Path

BASE = Path('/tmp/ndu_cohort_actual_r338_282018')
OWNER = Path('/tmp/public_cohort_owner_peer_t2l8afk9')
checks = []


def check(name, passed):
    checks.append({'name': name, 'pass': bool(passed)})


def near(a, b, eps=2e-12):
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= eps


specs = [
    ('OUTER_RESULT.json', 3, 132704, '3d2ba615e61cdc0250f76f5e8c67bbc188938a87e2146cc3bd2d9d27c1f0770b'),
    ('ARTIFACT_INDEX.json', 4, 200716, '2377b6357e93672994cd7a1ca8fd3954310a3c2e8119da9454de3214b1aaad62'),
    ('RUN_RESULT.json', 2, 124825, '22cd9af2f9520025f362f217736ad1d66bfdcbc95869159cb76244c3362bb43b'),
]
for name, pages, size, digest in specs:
    data, version = bytearray(), None
    for page in range(pages):
        raw = json.loads((BASE / f'{name}.page{page}.raw.json').read_bytes())
        value = json.loads('\n'.join(c['text'] for c in raw['content'] if c['type'] == 'text'))
        chunk = base64.b64decode(value['data_base64'], validate=True)
        check(f'{name} page {page}', not raw.get('isError') and value['offset'] == len(data)
              and value['next_offset'] == len(data) + len(chunk) and value['size'] == size
              and hashlib.sha256(chunk).hexdigest() == value['chunk_sha256']
              and (version is None or version == value['version']) and value['eof'] == (page == pages - 1))
        version = value['version']
        data.extend(chunk)
    check(name + ' whole original identity', len(data) == size and hashlib.sha256(data).hexdigest() == digest)
    (BASE / name).write_bytes(data)

r = json.loads((BASE / 'RUN_RESULT.json').read_bytes())
o = json.loads((BASE / 'OUTER_RESULT.json').read_bytes())
index = json.loads((BASE / 'ARTIFACT_INDEX.json').read_bytes())
cfg = json.loads((OWNER / 'WRAPPER_CONFIG.json').read_bytes())
files = {f['name']: f for f in index['files']}
check('scientific success', r['complete'] and r['scientific_entry_attempted']
      and r['first_error'] is None and not r['cleanup_errors']
      and r['budget']['first_error'] is None and not r['budget']['cleanup_errors'])
check('exact profile and source contract', r['profile'] == cfg['profile']
      and r['schema'] == cfg['profile']['schema'] and r['final_source_identity'] == cfg['source_identity']
      and r['final_feature_pins_unchanged'] is True)
for key, value in cfg['exact_counts'].items():
    check('actual counter ' + key, r['budget']['counts'][key] == r['exact_entry_counts'][key] == value)
check('frozen exact counter domain', r['exact_entry_counts'] == cfg['exact_counts'])
check('all other hard limits', all(v <= r['profile']['limits'][k] for k, v in r['budget']['counts'].items()))
check('outer single child success', o['complete'] and o['candidate_complete']
      and o['first_error'] is None and not o['cleanup_errors']
      and o['child_start_attempts'] == 1 and o['child_started'] and o['child_returned']
      and o['child_returncode'] == 0 and o['automatic_retries'] == 0)
check('child streams complete', set(o['streams']) == {'stdout', 'stderr'} and all(
      s['eof'] and s['close_complete'] and s['overflow_bytes'] == 0
      and s['read_bytes'] == s['written_bytes'] == s['file']['bytes'] for s in o['streams'].values()))
check('31 inputs physically unchanged', len(o['source_before']) == 31 and o['source_before'] == o['source_after'])
check('7 runtime identities original', len(o['runtime_before']) == 7 and o['runtime_before']
      == o['runtime_after'] == cfg['original_runtime_identity'])
check('16 original features physically unchanged', len(o['feature_source_before']) == 16
      and o['feature_source_before'] == o['feature_source_after']
      == [x['original_identity'] for x in cfg['feature_copies']])
check('feature copies complete', len(o['feature_copy_prefix']) == 16 and all(
      x['complete'] and x['stage'] == 'complete' and not x['first_error']
      and all(z['complete'] for z in x['reads']) for x in o['feature_copy_prefix'])
      and not o['feature_copy_unfinished'] and not o['deployment_unfinished'])
check('434 physical output identities', index['complete'] and index['candidate_complete']
      and index['first_error'] is None and len(files) == len(index['files']) == 434
      and sum(x['bytes'] for x in files.values()) == index['total_bytes'] == o['artifact_bytes'] == 42423906)
check('physical output scan complete', index['scan_prefix']['physical_complete']
      and index['scan_prefix']['listing_complete'] and index['scan_prefix']['verified_file_count'] == 434
      and not index['scan_prefix']['unverified_known_names'])
check('complete output prefix coverage', {x['name'] for x in r['output_prefix']} | {'RUN_RESULT.json'} == set(files)
      and len(r['output_prefix']) == 433)
for f in r['output_prefix']:
    actual = files[f['name']]
    check('output index join ' + f['name'], f['complete'] and f['first_error'] is None
          and f['bytes'] == f['written_bytes'] == actual['bytes'] and f['sha256'] == actual['sha256'])
check('normal output accounting and final receipt', r['budget']['counts']['normal_output_bytes'] == 42299081
      and r['budget']['counts']['normal_output_bytes'] + files['RUN_RESULT.json']['bytes'] == index['total_bytes'])
check('full f64 domain', {n for n in files if n.endswith('.f64le')} ==
      {c['name'] + '.f64le' for c in cfg['checkpoints']} | {'MEAN_FEATURE_BASELINE.f64le'}
      and sum(files[c['name'] + '.f64le']['bytes'] for c in cfg['checkpoints']) == 8071552
      and files['MEAN_FEATURE_BASELINE.f64le']['bytes'] == 24576)
check('six arm order and fixed updates', [[a['seed'], a['arm']] for a in r['arms']] == cfg['arm_order']
      and all(a['complete'] and a['steps'] == 32 for a in r['arms']))
for seed in (2801, 2802):
    arms = [a for a in r['arms'] if a['seed'] == seed]
    check(f'shared initial parameter digest {seed}', len({a['initial_parameter_digest'] for a in arms}) == 1)

snapshots = r['initial_evaluations'] + [a['final'] for a in r['arms']]
roots = r['initial_evaluations'][0]['public_roots']
check('8 complete public snapshots', len(snapshots) == 8 and len(roots) == len(set(roots)) == 4)
for snap in snapshots:
    tag, src = snap['label'], snap['source_attempt']
    check(tag + ' shared public graph and source identity', snap['same_public_graph_for_both_splits']
          and snap['public_roots'] == roots and snap['fresh_holdout'] is False
          and snap['independence_claim'] is False and src['complete']
          and src['bytes'] == src['written_bytes'] == files[src['name']]['bytes']
          and src['sha256'] == files[src['name']]['sha256'])
    for split, values in snap['splits'].items():
        check(tag + '/' + split + ' world/root law', values['cohort_weights'] == [0.25] * 4
              and values['world_weights'] == [0.125] * 8 and values['world_context_indices']
              == (list(range(8, 16)) if split == 'train' else list(range(8))))
        for arm in ('cohort_ndu', 'cohort_risk_neutral'):
            check(tag + '/' + split + '/' + arm + ' root mean', near(values['root_values'][arm],
                  sum(values[arm + '_values']) / 4))
        gaps = values['row_first_minus_cohort']
        check(tag + '/' + split + ' Jensen mean and bounds', near(values['mean_gap'], sum(gaps) / 4)
              and near(values['mean_gap'], values['root_values']['row_first_ndu'] - values['root_values']['cohort_ndu'])
              and all(lo >= 0 and lo - 2e-12 <= v <= hi + 2e-12 for lo, v, hi in
                      zip(values['gap_lower'], gaps, values['gap_upper'])))

baseline = r['mean_feature_baseline']
check('baseline train-only and model-free', baseline['fit_world_context_indices'] == list(range(8, 16))
      and baseline['model_entries'] == 0 and baseline['bounded_loss_proper_squared_estimand_claim'] is False)
max_baseline_error = 0.0
for split, values in baseline['splits'].items():
    expected_cues = []
    for cue, c in enumerate(values['cohorts']):
        terminals = []
        for row in values['world_modality_mse']:
            scaled = 768 * sum(row[m] for m in range(4) if m != cue) / 3
            terminals.append(-scaled / (1 + scaled))
        max_baseline_error = max(max_baseline_error, max(abs(a - b) for a, b in zip(terminals, c['world_terminal'])))
        expected_cues.append(sum(terminals) / 8)
        check(split + f' baseline cue {cue}', c['cue'] == cue
              and all(near(a, b) for a, b in zip(terminals, c['world_terminal']))
              and near(expected_cues[-1], c['cohort_value']))
    check(split + ' baseline root', near(sum(expected_cues) / 4, values['root_value']))

by_arm = {(a['seed'], a['arm']): a['final'] for a in r['arms']}
for i, c in enumerate(r['comparisons']):
    arm, split = c.get('arm', 'cohort_ndu'), c['split']
    left = by_arm[c['seed'], arm]['splits'][split]['root_values']['cohort_ndu']
    right = (baseline['splits'][split]['root_value'] if c['baseline'] == 'train_mean_stop' else
             by_arm[c['seed'], c['baseline']]['splits'][split]['root_values']['cohort_ndu'])
    check(f'comparison {i}', near(left - right, c['correct_cohort_ndu_difference'])
          and not c['fresh_holdout'] and not c['gain_required_for_success'] and not c['independence_claim'])
    if 'per_public_cue_difference' in c:
        l = by_arm[c['seed'], arm]['splits'][split]['cohort_ndu_values']
        rr = by_arm[c['seed'], c['baseline']]['splits'][split]['cohort_ndu_values']
        check(f'comparison cue arithmetic {i}', all(near(a - b, d) for a, b, d in zip(l, rr, c['per_public_cue_difference'])))

report = {'schema': 'ndu.public-cohort.root-saved-summary-review.v1',
    'complete': all(x['pass'] for x in checks), 'check_count': len(checks), 'checks': checks,
    'max_baseline_reconstruction_error': max_baseline_error,
    'original_work': {k: r['budget']['counts'][k] for k in ('initializations', 'forwards', 'backwards', 'updates')},
    'all_final_comparisons': r['comparisons'],
    'new_model_reference_H_entries': 0,
    'scope': 'Full original RUN/OUTER/INDEX, recorded execution/source/runtime/physical-output identities and summary arithmetic. The original owner fully read 434 outputs; this root review has not locally recovered all 434 output bodies or weights. Eight source-attempt bodies remain for separately frozen saved-data DP.'}
path = BASE / 'ROOT_SAVED_RESULT_REVIEW.json'
path.write_text(json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n')
print(json.dumps({'complete': report['complete'], 'check_count': len(checks),
    'failed': [x['name'] for x in checks if not x['pass']],
    'max_baseline_reconstruction_error': max_baseline_error,
    'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}))
if not report['complete']:
    raise SystemExit(1)
