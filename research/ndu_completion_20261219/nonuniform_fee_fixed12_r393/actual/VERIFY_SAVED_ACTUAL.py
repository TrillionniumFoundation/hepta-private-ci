"""Read-only qualification join with independent LP dual bounds; no candidate import."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'physical'
KEY = 'ndu-nonuniform-fees-fixed12-282018-r393-local-v1'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(name):
    raw = (DATA / name).read_bytes()
    assert len(raw) <= 2 << 20
    return json.loads(raw)


def frac(value):
    assert type(value) is list and len(value) == 2
    assert all(type(x) is str for x in value)
    numerator, denominator = map(int, value)
    result = F(numerator, denominator)
    assert denominator > 0 and (result.numerator, result.denominator) == (numerator, denominator)
    return result


def vector(values):
    return tuple(map(frac, values))


def band(value):
    assert set(value) == {'lo', 'hi'}
    result = frac(value['lo']), frac(value['hi'])
    assert result[0] <= result[1]
    return result


def fixed(value):
    lo, hi = band(value)
    assert lo == hi
    return lo


def dot(a, b):
    assert len(a) == len(b)
    return sum((x*y for x, y in zip(a, b)), F(0))


def dual_bound(coefficients, boxes, maximize):
    """Lagrange bounds for sum(w)=1; no greedy fill or vertex enumeration."""
    candidates = []
    for lam in set(coefficients):
        total = lam
        for c, (lo, hi) in zip(coefficients, boxes):
            endpoint = (hi if c >= lam else lo) if maximize else (lo if c >= lam else hi)
            total += (c-lam)*endpoint
        candidates.append(total)
    return min(candidates) if maximize else max(candidates)


manifest = json.loads((ROOT / 'PHYSICAL_RETENTION.json').read_bytes())
before = {m['path']: pin((DATA/m['path']).read_bytes()) for m in manifest}
assert len(before) == 13
assert before == {m['path']: {k: m[k] for k in ('bytes', 'sha256')} for m in manifest}
assert before['actual_v1/RESULT.json'] == dict(bytes=109981, sha256='464db0f1b9f04922a4b9627d59df47a55156d1de1613a370c012debab3cc38aa')
assert before['RUN_FREEZE.json'] == dict(bytes=2433, sha256='a74bf899916fa05543ce3dc4961176d1401dd5aef09fe0ebb1c042373ce1ce65')
freeze, start, actual = read('RUN_FREEZE.json'), read('actual_v1/START.json'), read('actual_v1/RESULT.json')
transport, request = read('transport_v1/RESULT.json'), read('transport_v1/REQUEST.json')
owner_summary = read('transport_v1/STDOUT.original')
outer = json.loads((ROOT / 'LAUNCH_EXEC.original.json').read_bytes())
assert outer['exit_code'] == 0 and json.loads(outer['output']) == transport
assert transport['launch_attempted'] and transport['launch_returned'] and transport['terminal_known']
assert transport['exit_code'] == 0 and not transport['timed_out'] and not transport['termination_requested']
assert transport['first_error'] is None and transport['secondary_errors'] == transport['io_errors'] == []
for name, field in [('STDOUT.original', 'stdout'), ('STDERR.original', 'stderr')]:
    assert transport[field]['complete_after_terminal']
    assert {k: transport[field][k] for k in ('bytes', 'sha256')} == before['transport_v1/' + name]
assert before['transport_v1/STDERR.original']['bytes'] == 0
assert owner_summary['status'] == owner_summary['scientific_status'] == 'PASS'
assert owner_summary['complete_result_retained'] and owner_summary['result'] == before['actual_v1/RESULT.json']
assert owner_summary['first_error'] is owner_summary['retention_error'] is None
assert owner_summary['secondary_errors'] == []
assert all(x['operation_key'] == KEY for x in (freeze, start, actual, request))
assert start['freeze'] == before['RUN_FREEZE.json']
assert request['argv'] == [freeze['interpreter']['path'], '-I', '-S', '-B', freeze['execution_root']+'/RUN_OWNER.py', before['RUN_FREEZE.json']['sha256']]
assert request['cwd'] == freeze['execution_root'] and (request['wall_seconds'], request['cleanup_wait_seconds']) == (45, 5)
assert actual['sources_before'] == actual['sources_used'] == actual['sources_after'] == start['sources_before'] == freeze['files']
assert all(before[n] == p for n, p in freeze['files'].items()) and len(freeze['files']) == 6
assert actual['interpreter_before'] == actual['interpreter_after'] == start['interpreter_before'] == freeze['interpreter']['pin']
assert pin(Path(freeze['interpreter']['path']).read_bytes()) == freeze['interpreter']['pin']
assert actual['environment'] == start['environment']
env = actual['environment']
assert len(env['affinity']) == 1 and env['nice'] >= 15
assert env['executable'] == freeze['interpreter']['path'] and env['python'].startswith('3.12.16 ')
assert env['limits'] == {'RLIMIT_AS': [268435456]*2, 'RLIMIT_CORE': [0, 0], 'RLIMIT_CPU': [10, 15], 'RLIMIT_FSIZE': [67108864]*2, 'RLIMIT_NOFILE': [64]*2}
assert actual['status'] == 'PASS' and actual['first_error'] is None and actual['secondary_errors'] == []
assert actual['module_imports_entered'] == actual['module_imports_returned'] == 3
assert actual['qualifier_entered'] == actual['qualifier_returned'] == 1
assert all(actual[k] == 0 for k in ('h_service_calls', 'old_qualification_replays', 'new_model_calls', 'provider_calls'))
assert all(actual[k] is False for k in ('HIA_execution', 'actual_generator_admitted', 'physical_fee_calibration_established', 'global_optimum_claimed'))
q = actual['qualification']
assert q['status'] == 'PASS' and q['first_error'] is q['current_case'] is None
assert q['calls_entered'] == q['calls_returned'] == q['reference_vertices_entered'] == q['reference_vertices_returned'] == 12
assert q['exact_risk_entered'] == q['exact_risk_returned'] == 24
assert all(q[k] == 0 for k in ('expected_refusals', 'h_calls', 'model_calls', 'provider_calls'))
assert len(q['rows']) == len(q['reference_vertices']) == len(q['exact_risk_pairs']) == 12
expected = [('-5/16','-3/16','-19/72',2),('-5/16','-3/16','-17/72',2),('11/64','13/64','215/1152',2),('0','0','0',2),('-5/24','-1/8','-29/162',6),('-5/24','-1/8','-29/162',4),('-39/128','3/32','-17/162',3),('-5/32','-3/32','-13/96',6),('-15/64','-9/64','-227/1152',6),('-19/64','3/64','-59/432',12),('-1/16','-1/16','-1/16',4),('-1/4','1/4','-1/18',6)]
attempt_count = vertex_count = lp_count = risk_count = checked_operations = 0
max_bits = 0
results = []
for index, (row, ref, pair, wanted) in enumerate(zip(q['rows'], q['reference_vertices'], q['exact_risk_pairs'], expected), 1):
    case = 'N' + str(index).zfill(2)
    assert row['id'] == ref['case'] == pair['case'] == case
    assert row['status'] == pair['status'] == 'PASS' and ref['status'] == 'COMPLETE' and ref['current'] is None
    lo_expected, hi_expected, exact_expected = map(F, wanted[:3])
    assert band(row['expected']) == (lo_expected, hi_expected) and frac(row['expected_exact_gain']) == exact_expected
    assert row['expected_vertices'] == wanted[3]
    inputs = row['input']; p = vector(row['probability']); y0 = vector(row['baseline']); y1 = vector(row['candidate']); n = len(p)
    events = inputs['events']; beta = frac(inputs['beta']); delta = frac(row['delta']); domain = band(inputs['payoff'])
    assert 2 <= n <= 4 and len(events) == len(y0) == len(y1) == n
    assert all(x >= 0 for x in p) and sum(p) == 1 and beta >= 0 and delta > 0
    assert vector(inputs['slopes']) == (F(2), F(2)) and fixed(inputs['local_advantage']) == 0
    radius = beta * (domain[1] - domain[0])
    assert 0 <= radius <= 1 and all(domain[0] <= y <= domain[1] for y in y0+y1)
    boxes, increments = [], []
    for i, event in enumerate(events):
        assert event['label'] == 'event-' + str(i) and fixed(event['discount']) == 1
        pl, ph = band(event['probability']); assert 0 <= pl <= p[i] <= ph <= 1
        boxes.append(((1-radius)*pl, min(F(1), (1+radius)*ph)))
        inc = fixed(event['child_gain']) - fixed(event['extra_fee'])
        assert y1[i] - y0[i] == inc
        increments.append(inc)
    assert len(row['calls']) == 1 and row['calls'][0]['mode'] == 'CONTINUE' and row['calls'][0]['input'] == inputs
    journal = row['calls'][0]['journal']
    assert journal['status'] == 'COMPLETE' and journal['first_error'] is None
    assert journal['calls_entered'] == journal['calls_returned'] == 1 and journal['mode'] == 'CONTINUE'
    assert all(journal[k] == 0 for k in ('isqrt_started','isqrt_returned','h_calls','model_calls','provider_calls','budget_mutations'))
    assert frac(journal['density_radius']) == radius and [band(w['interval']) for w in journal['weights']] == boxes
    assert journal['events'] == events and vector(journal['inverse_denominators']) == (F(2), F(2))
    assert band(journal['result']) == band(journal['inverse_difference']) == (lo_expected, hi_expected)
    assert journal['conditional_positive'] == (lo_expected > 0) and journal['conditional_negative'] == (hi_expected < 0)
    assert len(journal['lp']) == 2
    for lp, maximize in zip(journal['lp'], (False, True)):
        assert lp['status'] == 'COMPLETE' and lp['maximize'] is maximize
        coefficients = vector(lp['coefficients']); point = vector(lp['point'])
        assert coefficients == tuple(increments) and len(point) == n and sum(point) == 1
        assert all(a <= w <= b for w, (a,b) in zip(point, boxes))
        primal = dot(coefficients, point); dual = dual_bound(coefficients, boxes, maximize)
        assert frac(lp['value']) == primal == dual
        assert primal == 2*(hi_expected if maximize else lo_expected)
        lp_count += 1
    assert band(journal['F_difference']) == (2*lo_expected, 2*hi_expected)
    checked_operations += journal['checked_operations']; max_bits = max(max_bits, journal['maximum_integer_bits'])
    assert ref['input'] == inputs and [tuple(map(frac,b)) for b in ref['weights']] == boxes
    assert vector(ref['increments']) == tuple(increments)
    seen, feasible_points = set(), set()
    for attempt in ref['attempts']:
        free, sides = attempt['free'], attempt['sides']; point = vector(attempt['point'])
        assert type(free) is int and 0 <= free < n and len(sides) == n-1 and all(type(s) is int and s in (0,1) for s in sides)
        token = (free, tuple(sides)); assert token not in seen; seen.add(token)
        assert attempt['status'] == 'COMPLETE' and len(point) == n
        others = [i for i in range(n) if i != free]
        assert all(point[i] == boxes[i][side] for i, side in zip(others, sides))
        assert point[free] == 1-sum(point[i] for i in others)
        feasible = all(a <= w <= b for w, (a,b) in zip(point, boxes))
        assert attempt['feasible'] is feasible
        if feasible: feasible_points.add(point)
    assert len(seen) == ref['attempted_vertices'] == n*2**(n-1)
    vertices = list(map(vector, ref['vertices']))
    assert len(vertices) == len(set(vertices)) == len(feasible_points) == wanted[3]
    assert set(vertices) == feasible_points
    assert band(ref['total_gain']) == (lo_expected, hi_expected) and band(ref['F_difference']) == (2*lo_expected, 2*hi_expected)
    assert min(dot(v,increments) for v in vertices) == 2*lo_expected
    assert max(dot(v,increments) for v in vertices) == 2*hi_expected
    attempt_count += len(seen); vertex_count += len(vertices)
    arms = []
    for label, payoff in (('baseline',y0),('candidate',y1)):
        arm = pair[label]
        assert arm['status'] == 'COMPLETE' and arm['root_identity_checked']
        assert vector(arm['probability']) == p and vector(arm['payoff']) == payoff
        assert frac(arm['beta']) == beta and frac(arm['delta']) == delta
        mean = dot(p,payoff); variance = dot(p,tuple((x-mean)**2 for x in payoff)); root = frac(arm['root'])
        assert frac(arm['mean']) == mean and frac(arm['variance']) == variance
        assert root >= 1 and root**2 == 1+variance/delta
        risk = mean-beta*delta*(root-1); assert frac(arm['value']) == risk
        arms.append((mean,variance,risk)); risk_count += 1
    (mu0,v0,f0),(mu1,v1,f1) = arms
    d = tuple(increments); mud = dot(p,d); vd = dot(p,tuple((x-mud)**2 for x in d)); covariance = dot(p,tuple((y-mu0)*(x-mud) for y,x in zip(y0,d)))
    assert mu1-mu0 == mud and v1-v0 == vd+2*covariance
    assert frac(pair['mean_difference']) == mud and frac(pair['variance_difference']) == v1-v0
    assert frac(pair['increment_variance']) == vd and frac(pair['baseline_increment_covariance']) == covariance
    gain = (f1-f0)/2
    assert frac(pair['exact_affine_H_difference']) == exact_expected == gain
    assert lo_expected <= gain <= hi_expected and frac(pair['mean_only_H_difference']) == mud/2
    if case == 'N01': assert (v0,v1,gain-mud/2) == (F(0),F(1,4),F(-1,72))
    if case == 'N02': assert (v0,v1,gain-mud/2) == (F(1,4),F(0),F(1,72))
    results.append(dict(case=case, bound=[str(lo_expected),str(hi_expected)], exact_gain=str(gain), variance_before=str(v0), variance_after=str(v1), mean_only_error=str(mud/2-gain), vertices=len(vertices)))
assert (attempt_count, vertex_count, lp_count, risk_count) == (220,55,24,24)
assert {m['path']: pin((DATA/m['path']).read_bytes()) for m in manifest} == before
result = dict(status='PASS', operation_key=KEY, outer_chunk=outer['chunk_id'], actual_result=before['actual_v1/RESULT.json'], source_files_verified=6, physical_files_verified=13, module_imports_actual=3, qualifier_calls_actual=1, candidate_calls_actual=12, independent_candidate_LP_dual_checks=lp_count, saved_vertex_attempts_verified=attempt_count, saved_unique_vertices_verified=vertex_count, independent_exact_risk_checks=risk_count, checked_operations_actual=checked_operations, maximum_integer_bits_actual=max_bits, original_terminal_known=True, complete_dual_streams=True, verifier_candidate_imports=0, verifier_candidate_calls=0, verifier_H_model_provider_calls=0, actual_generator_admitted=False, physical_fee_calibration_established=False, global_optimum_claimed=False, results=results)
raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
with (ROOT/'ROOT_ACTUAL_JOIN.json').open('xb') as f: assert f.write(raw) == len(raw)
print(json.dumps(result, ensure_ascii=False, sort_keys=True))
