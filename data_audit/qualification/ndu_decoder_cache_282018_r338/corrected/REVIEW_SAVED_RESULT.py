"""Independent arithmetic/layout review of the saved original cache qualifier."""
import base64
import hashlib
import json
import math
from pathlib import Path

BASE = Path('/tmp/ndu_cache_fixed_actual_r338_282018')
specifications = [
    ('RESULT.json', 4, 251998, '8bd8b21648bd3cb711d7d7e06a88cbdf1f9e0cd9801c9945ae51341160e9cfd8'),
    ('OUTER_RESULT.json', 1, 45119, 'f5d298cac2cb8807ff4d531997cf330e5fb4333c2cab5261c0241957e3cd58f4'),
    ('BOOTSTRAP_RESULT.json', 1, 2731, 'c544f53539f939be1d30986961c80b90738469c5c5b931e14f8285cc7e11374c'),
]
checks = []


def check(name, passed):
    checks.append({'name': name, 'pass': bool(passed)})


for index, (name, count, size, digest) in enumerate(specifications):
    data, version = bytearray(), None
    for page in range(count):
        raw = json.loads((BASE / f'page_{index}_{page}.raw.json').read_bytes())
        value = json.loads('\n'.join(c['text'] for c in raw['content'] if c['type'] == 'text'))
        chunk = base64.b64decode(value['data_base64'], validate=True)
        check(f'{name} page {page}', not raw.get('isError') and value['offset'] == len(data)
              and hashlib.sha256(chunk).hexdigest() == value['chunk_sha256']
              and value['next_offset'] == len(data) + len(chunk)
              and (version is None or version == value['version'])
              and value['size'] == size and value['eof'] == (page == count - 1))
        version = value['version']
        data.extend(chunk)
    check(name + ' full bytes', len(data) == size and hashlib.sha256(data).hexdigest() == digest)
    (BASE / name).write_bytes(data)

r = json.loads((BASE / 'RESULT.json').read_bytes())
outer = json.loads((BASE / 'OUTER_RESULT.json').read_bytes())
bootstrap = json.loads((BASE / 'BOOTSTRAP_RESULT.json').read_bytes())
assertions = list(r['checks'])
for c in r['cases']:
    assertions.extend(c['checks'])
    for p in c['passes']:
        assertions.extend(p['checks'])
check('307 original numeric assertions', len(assertions) == 307 and all(x['pass'] for x in assertions))
check('fixed six cases', [(c['seed'], c['arm']) for c in r['cases']] ==
      [(s, a) for s in (2801, 2802) for a in ('ndu', 'rn', 'fixed_mu')])
check('success and no update', r['complete'] and r['first_error'] is None
      and not r['cleanup_errors'] and r['updates'] == 0)
check('fixed tolerances', r['tolerances'] == {'atol': 2e-12, 'rtol': 2e-11})
expected_counts = {'backward_weight_mac_reserve': 203662272, 'backwards_attempted': 12,
    'backwards_completed': 12, 'comparison_cells': 4001854, 'forward_bias_adds': 4040160,
    'forward_weight_macs': 101831136, 'forwards_attempted': 12, 'forwards_completed': 12,
    'initializations_attempted': 4, 'initializations_completed': 4, 'linear_calls': 1056,
    'tensor_hash_bytes': 72494496}
check('exact aggregate counters', r['counts'] == expected_counts == outer['candidate_counts_observed'])
check('all limits respected', all(v <= r['limits'][k] for k, v in r['counts'].items()))
check('four exact initialization identities', len(r['initializations']) == 4 and
      [(i['seed'], i['implementation']) for i in r['initializations']] ==
      [(s, v) for s in (2801, 2802) for v in ('original', 'cached')])
for seed in (2801, 2802):
    initial = [i['pins'] for i in r['initializations'] if i['seed'] == seed]
    check(f'paired seed {seed} full parameter pins', initial[0] == initial[1]
          and len(initial[0]) == 29 and sum(x['bytes'] for x in initial[0].values()) == 126118 * 8)
    for name, pin in initial[0].items():
        check(f'parameter layout {seed} {name}', pin['bytes'] == math.prod(pin['shape']) * 8
              and pin['dtype'] == 'torch.float64')

case_summary, max_gradient_error, max_input_error = [], 0.0, 0.0
for c in r['cases']:
    tag = f"{c['seed']}/{c['arm']}"
    check(tag + ' complete exact passes', c['complete'] and len(c['checks']) == 35
          and [p['implementation'] for p in c['passes']] == ['original', 'cached'])
    grad_names = {x['name'][9:] for x in c['checks'] if x['name'].startswith('gradient:')}
    all_names = set(r['initializations'][0]['pins'])
    none = {'actor.weight', 'actor.bias'} if c['arm'] == 'fixed_mu' else set()
    check(tag + ' full gradient domain', grad_names == all_names - none)
    numerical = [x for x in c['checks'] if 'max_absolute_error' in x]
    for x in numerical:
        check(tag + ' recorded error ' + x['name'], x['finite'] and x['pass']
              and math.isfinite(x['max_absolute_error']) and x['max_absolute_error'] >= 0
              and x['max_absolute_error'] <= 2e-12 + 2e-11 * x['max_absolute_reference']
              and x['atol'] == 2e-12 and x['rtol'] == 2e-11
              and x['left']['shape'] == x['right']['shape'] == x['shape']
              and x['left']['bytes'] == x['right']['bytes'] == math.prod(x['shape']) * 8)
        if x['name'].startswith('gradient:'):
            max_gradient_error = max(max_gradient_error, x['max_absolute_error'])
        if x['name'] == 'input_gradient':
            max_input_error = max(max_input_error, x['max_absolute_error'])
        if x['name'] in ('predictions', 'paths', 'logits', 'value'):
            check(tag + ' bitwise ' + x['name'], x['left']['sha256'] == x['right']['sha256'])
    details = []
    for p in c['passes']:
        cached = p['implementation'] == 'cached'
        calls = p['linear_calls']
        by_name = {}
        for call in calls:
            by_name[call['name']] = by_name.get(call['name'], 0) + 1
            check(tag + '/' + p['implementation'] + ' linear arithmetic ' + str(len(checks)),
                  call['weight_macs'] == call['rows'] * call['in_features'] * call['out_features']
                  and call['bias_adds'] == call['rows'] * call['out_features'])
        check(tag + '/' + p['implementation'] + ' exact work', len(calls) == (58 if cached else 118)
              and sum(x['weight_macs'] for x in calls) == p['actual_weight_macs'] == (4062248 if cached else 12909608)
              and sum(x['bias_adds'] for x in calls) == p['actual_bias_adds'] == (152360 if cached else 521000)
              and sum(v for k, v in by_name.items() if k.startswith('readouts.')) == (24 if cached else 84)
              and sum(v for k, v in by_name.items() if k.startswith('rates.')) == 20
              and by_name['actor'] == 5 and set(p['none_gradients']) == none and not p['cleanup_errors'])
        details.append({k: p[k] for k in ('implementation', 'actual_weight_macs', 'actual_bias_adds',
                                        'forward_seconds', 'backward_seconds', 'none_gradients')})
    case_summary.append({'seed': c['seed'], 'arm': c['arm'], 'passes': details})

check('wrapper single entry complete', outer['complete'] and outer['first_error'] is None
      and not outer['cleanup_errors'] and outer['main_invocation_attempts'] == 1
      and outer['module_load_attempts'] == 1 and outer['main_returncode'] == 0
      and outer['main_returned'] and not outer['timer_fired'] and outer['automatic_retries'] == 0)
check('full source and runtime stable', outer['source_before'] == outer['source_after']
      and outer['runtime_before'] == outer['runtime_after'])
check('import correction observed', outer['source_import_cache_before']['cached_none'] is True
      and outer['source_import_origin_after_invalidation'].endswith('/source/support.py'))
check('bootstrap single successful workflow', bootstrap['complete'] and bootstrap['first_error'] is None
      and not bootstrap['cleanup_errors'] and bootstrap['workflow_main_attempts'] == 1
      and bootstrap['workflow_load_attempts'] == 1 and bootstrap['workflow_returncode'] == 0)
report = {'schema': 'ndu.decoder-cache.root-saved-result-review.v1', 'complete': all(x['pass'] for x in checks),
    'check_count': len(checks), 'checks': checks, 'original_assertion_count': len(assertions),
    'max_recorded_parameter_gradient_error': max_gradient_error,
    'max_recorded_input_gradient_error': max_input_error,
    'per_forward_weight_macs': {'original': 12909608, 'cached': 4062248},
    'weight_mac_reduction_fraction': 1 - 4062248 / 12909608,
    'case_summary': case_summary, 'new_model_or_reference_or_H_entries': 0,
    'scope': 'Independent report arithmetic, layout, full-domain and identity review. Original qualifier compared every coordinate; gradient coordinates are not stored, so this is not a second coordinate recomputation.',
    'timing_scope': 'Original always before cached; descriptive timings, no randomized speed benchmark.',
    'numeric_scope': 'Synthetic fixture, float64, two seeds, three objectives, unchanged original operator including branch semantics.'}
path = BASE / 'ROOT_SAVED_RESULT_REVIEW.json'
path.write_text(json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n')
print(json.dumps({'complete': report['complete'], 'check_count': len(checks),
    'failed': [x['name'] for x in checks if not x['pass']],
    'max_parameter_gradient_error': max_gradient_error, 'max_input_error': max_input_error,
    'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}))
if not report['complete']:
    raise SystemExit(1)
