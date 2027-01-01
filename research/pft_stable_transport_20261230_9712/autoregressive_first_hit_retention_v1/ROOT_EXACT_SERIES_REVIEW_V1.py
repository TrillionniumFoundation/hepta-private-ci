"""Independently check the appendix's finite rational bounds and saved reference identities."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import resource
import time

BASE = Path(__file__).resolve().parent
start = time.perf_counter()
checks = []
bounds = []


def check(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})


def neg_log_bounds(x, m):
    term = x
    total = F(0)
    for j in range(1, m + 1):
        total += term / j
        term *= x
    return total, total + term / ((m + 1) * (1 - x))


def log_ratio_bounds(t, m=16):
    term = t
    total = F(0)
    square = t * t
    for j in range(m):
        total += 2 * term / (2 * j + 1)
        term *= square
    return total, total + 2 * term / ((2 * m + 1) * (1 - square))


def bracket(name, exact, lo, hi):
    a, b = exact
    lo, hi = F(lo), F(hi)
    check(name + ':strict_lower', lo < a)
    check(name + ':strict_upper', b < hi)
    bounds.append({'name': name, 'rational_series_lower': str(a),
                   'rational_series_upper': str(b), 'declared_lower': str(lo),
                   'declared_upper': str(hi)})
    return lo, hi


h = {
    100: bracket('h100', neg_log_bounds(F(1, 100), 4), '0.010050335', '0.010050336'),
    5000: bracket('h5000', neg_log_bounds(F(1, 5000), 3), '0.0002000200026', '0.0002000200027')
}
l2 = bracket('log2', log_ratio_bounds(F(1, 3)), '0.69314718055', '0.69314718057')
l54 = bracket('log_5_over_4', log_ratio_bounds(F(1, 9)), '0.22314355131', '0.22314355132')
l525 = bracket('log_525_over_512', log_ratio_bounds(F(13, 1037)), '0.02507363755', '0.02507363756')
logd = {20: (F('2.995732'), F('2.995733')), 40: (F('3.688879'), F('3.688880')),
        8400: (F('9.035986'), F('9.035987'))}
for d, power, extra in [(20, 4, l54), (40, 5, l54), (8400, 13, l525)]:
    check('log%d:composed_lower' % d, logd[d][0] < power * l2[0] + extra[0])
    check('log%d:composed_upper' % d, power * l2[1] + extra[1] < logd[d][1])

rows = [(100, 20, 299, '2.995000128', '3.005050165'),
        (5000, 20, 14978, '2.9956995804379', '2.9958995989428'),
        (100, 40, 368, '3.688473312', '3.698523280'),
        (5000, 40, 18443, '3.6887688897934', '3.6889689079518'),
        (5000, 8400, 45176, '9.0359036219725', '9.0361036374576')]
for b, d, n, old_product, new_product in rows:
    lo, hi = h[b]
    lowlog, highlog = logd[d]
    tag = '%d_%d_%d' % (b, d, n)
    check(tag + ':displayed_n_minus_one_product', (n - 1) * hi == F(old_product))
    check(tag + ':displayed_n_product', n * lo == F(new_product))
    check(tag + ':strict_minimality', (n - 1) * hi < lowlog < highlog < n * lo)

u = bracket('fresh64_lower_log', neg_log_bounds(F(457, 10000), 4), '0.0467771', '0.0467773')
v = bracket('fresh64_upper_log', neg_log_bounds(F(229, 5000), 4), '0.0468818', '0.0468822')
check('fresh64:lower_direction', 64 * u[1] < logd[20][0])
check('fresh64:upper_direction', 64 * v[0] > logd[20][1])

actual = BASE / 'actual_v1'
raw = (actual / 'stdout.json').read_bytes()
result = json.loads(raw)
outer = json.loads((actual / 'OUTER_RESULT.json').read_text())
node = json.loads((actual / 'NODE_OBSERVATION.json').read_text())
check('stdout_exact_identity', len(raw) == 4505 and hashlib.sha256(raw).hexdigest() == '8e958c2f92de1c452fe4951f8fbef98e13030c10b956ca5c2ad54cf4d14d16d6')
check('outer_stdout_identity', outer['stdout'] == {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
check('node_stdout_identity', node['reference_output_bytes'] == len(raw) and node['reference_output_sha256'] == hashlib.sha256(raw).hexdigest())
check('normal_owned_terminal', outer['status'] == 'completed_passed' and outer['reaped'] and outer['exit_code'] == 0 and not outer['terminal_unknown'] and not outer['timeout'] and not outer['kill_sent'])
check('eight_sources_and_runtime_unchanged', outer['sources_unchanged'] and len(outer['source_before']) == 8 and outer['source_before'] == outer['source_after'] and outer['node_before'] == outer['node_after'])
check('single_entry', node['entry_attempted'] and node['entry_returned'] and node['entry_invocation_cap'] == 1)
check('literal_count_roster', result['counts'] == {'claims_attempted': 7, 'claims_returned': 7, 'claims_validated': 7, 'power_attempted': 24, 'power_returned': 24, 'exponent_iterations': 280, 'multiplication_attempted': 386, 'multiplication_returned': 386, 'relation_attempted': 12, 'relation_returned': 12, 'bit_inspections': 1230, 'max_integer_bits': 555110, 'plan_checks_attempted': 1, 'plan_checks_validated': 1})
check('seven_claims_twelve_relations', len(result['claims']) == 7 and sum(len(x['inequalities']) for x in result['claims']) == 12)
for index, (b, d, n, _, _) in enumerate(rows):
    x = result['claims'][index]
    expected = [(n, '<=', 'n_suffices'), (n - 1, '>', 'n_minus_one_fails')]
    check('saved_minimum_%d:parameters' % index, x['epsilon'] == {'numerator': 1, 'denominator': b} and x['delta'] == {'numerator': 1, 'denominator': d} and x['proposed_n'] == n)
    for y, (power, direction, label) in zip(x['inequalities'], expected):
        check('saved_minimum_%d:%s' % (index, label), y['left'] == {'scale': d, 'base': b - 1, 'exponent': power} and y['right'] == {'scale': 1, 'base': b, 'exponent': power} and y['relation'] == direction and y['holds'] is True)
for index, a, b, direction in [(5, 9543, 10000, '>'), (6, 4771, 5000, '<')]:
    y = result['claims'][index]['inequalities'][0]
    check('saved_64_bracket_%d' % index, y['left'] == {'scale': 20, 'base': a, 'exponent': 64} and y['right'] == {'scale': 1, 'base': b, 'exponent': 64} and y['relation'] == direction and y['holds'] is True)
check('all_stored_relations_true', all(x['validated'] and all(y['holds'] is True for y in x['inequalities']) for x in result['claims']))
check('no_new_model_samples', outer['model_calls'] == outer['samples_drawn'] == node['model_calls'] == node['samples_drawn'] == 0)

usage = resource.getrusage(resource.RUSAGE_SELF)
report = {'schema': 'pft.first_hit.root-exact-series-review.v1',
          'status': 'passed' if all(x['passed'] for x in checks) else 'failed',
          'checks': checks, 'exact_rational_bounds': bounds,
          'method': 'Independent small finite rational series and cross-multiplication; no JS core import, large integer power rerun or model execution.',
          'scope': 'Appendix numerical inequalities and saved reference identities. This is not a trajectory validation or general CP solver.',
          'observed_before_output': {'wall_seconds': time.perf_counter() - start,
              'self_cpu_user_seconds': usage.ru_utime, 'self_cpu_system_seconds': usage.ru_stime,
              'self_maxrss_kib': usage.ru_maxrss,
              'cutoff': 'Before JSON serialization/write and final stdout, not a whole-process terminal measurement.'},
          'reference_function_reexecutions': 0, 'model_calls': 0, 'samples_drawn': 0}
with (BASE / 'ROOT_EXACT_SERIES_REVIEW_V1.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'status': report['status'], 'checks': len(checks), 'failed': [x for x in checks if not x['passed']], 'cost': report['observed_before_output']}))
raise SystemExit(0 if report['status'] == 'passed' else 1)
