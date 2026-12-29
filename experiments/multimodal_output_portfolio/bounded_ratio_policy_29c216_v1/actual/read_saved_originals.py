"""Independent saved-value and primal/dual checks; no solver or model calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
RUN = ROOT / 'run'


def restore(x):
    if isinstance(x, list):
        return [restore(v) for v in x]
    if isinstance(x, dict):
        if set(x) == {'$fraction'}:
            return F(int(x['$fraction'][0]), int(x['$fraction'][1]))
        if set(x) == {'$tuple'}:
            return tuple(restore(v) for v in x['$tuple'])
        if set(x) == {'$f64le'}:
            return struct.unpack('<d', bytes.fromhex(x['$f64le']))[0]
        return {k: restore(v) for k, v in x.items()}
    return x


def read(path):
    return restore(json.loads(path.read_bytes()))


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def dot(a, b):
    assert len(a) == len(b)
    return sum((x*y for x, y in zip(a, b)), F())


def check_witness(problem, ratios, value):
    w, costs, gates = problem['weights'], problem['costs'], problem['constraints']
    r, k = len(w), len(costs[0])
    x = value['x']
    assert len(x) == r*k and all(v > 0 for v in x)
    for i in range(r):
        row = x[i*k:(i+1)*k]
        assert sum(row) == w[i] and max(row) <= ratios[i]*min(row)
        assert value['policy'][i] == tuple(v/w[i] for v in row)
    for g in gates:
        assert dot(g['coefficients'], x) <= g['upper']
    c = tuple(v for row in costs for v in row)
    primal = dot(c, x)
    assert value['value'] == primal and value['ratios'] == ratios
    var_rows = tuple(i for i in range(r) if k > 1 and ratios[i] > 1)
    columns = tuple(i*k+a for i in var_rows for a in range(k))
    fixed = tuple(j for j in range(r*k) if j not in columns)
    fixed_cost = sum((c[j]*x[j] for j in fixed), F())
    dual = value['dual']
    if not columns:
        assert dual['kind'] == 'all_rows_fixed' and fixed_cost == primal == dual['lower_bound']
        return
    rows = [tuple(F(int(j//k == i)) for j in columns) for i in var_rows]
    rhs = [w[i] for i in var_rows]
    for chosen in dual['selected']:
        if chosen['kind'] == 'quality':
            original = gates[chosen['index']]
            assert dot(original['coefficients'], x) == original['upper']
            coefficients = tuple(original['coefficients'][j] for j in columns)
            upper = original['upper'] - sum((original['coefficients'][j]*x[j] for j in fixed), F())
        else:
            assert chosen['kind'] == 'ratio'
            i, a, b = chosen['row'], chosen['high'], chosen['low']
            assert i in var_rows and a != b and 0 <= a < k and 0 <= b < k
            assert x[i*k+a] == ratios[i]*x[i*k+b]
            coefficients = tuple(F(int(j == i*k+a))-ratios[i]*int(j == i*k+b) for j in columns)
            upper = F()
        assert chosen['coefficients'] == coefficients and chosen['upper'] == upper
        rows.append(coefficients)
        rhs.append(upper)
    m = dual['multipliers']
    assert len(m) == len(rows) and all(v >= 0 for v in m[len(var_rows):])
    for column, j in zip(zip(*rows), columns):
        assert dot(m, column) == -c[j]
    assert fixed_cost-dot(m, rhs) == dual['lower_bound'] == primal


def main():
    terminal = read(ROOT / 'NORMAL_TERMINAL.original.json')
    assert terminal['exit_code'] == 0 and not terminal.get('session_id')
    receipt = read(RUN / 'RECEIPT.original.json')
    result = read(RUN / 'RESULT.original.json')
    assert receipt['passed'] is True and receipt['primary'] is None and not receipt['closing_errors']
    assert result['passed'] is True and result['group_count'] == 9 and result['assertions'] == 28
    archive = RUN / 'ORIGINALS.zip'
    expected = receipt['archive']
    assert pin(archive.read_bytes()) == {k: expected[k] for k in ('bytes', 'sha256')}
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist())) == len(expected['members'])
        assert set(z.namelist()) == set(expected['members']) and z.testzip() is None
        for name, identity in expected['members'].items():
            raw = z.read(name)
            assert raw == (RUN / name).read_bytes() and pin(raw) == identity
    assert (RUN / 'SOURCE_BEFORE.json').read_bytes() == (RUN / 'SOURCE_AFTER.json').read_bytes()
    frames = [restore(json.loads(line)) for line in (RUN / 'CALLS.original.jsonl').read_bytes().splitlines()]
    assert len(frames) == 52
    witnesses, failures, groups = 0, 0, []
    for i in range(26):
        request, returned = frames[2*i:2*i+2]
        assert request['phase'] == 'request' and request['id'] == returned['id'] == i+1
        assert request['label'] == returned['label']
        if returned['phase'] == 'failure':
            assert request['label'].startswith('B09.')
            assert returned['exception'] in ('ValueError', 'TypeError')
            failures += 1
            continue
        assert returned['phase'] == 'return'
        q, v = request['value'], returned['value']
        if isinstance(v, dict) and v.get('status') == 'OPTIMAL':
            check_witness(q['problem'], q['ratios'], v)
            witnesses += 1
        if request['label'] == 'B07.bounds':
            for side, cost, ratio, coefficient_index, bound_index in (
                ('relaxed', 'cost_lower', 'ratio_upper', 1, 4),
                ('conservative', 'cost_upper', 'ratio_lower', 2, 3)):
                problem = {'weights': q['weights'], 'costs': q[cost], 'constraints': tuple(
                    {'name': g[0], 'coefficients': g[coefficient_index], 'upper': g[bound_index]}
                    for g in q['constraint_intervals'])}
                check_witness(problem, q[ratio], v[side])
                witnesses += 1
        if request['label'].endswith('.complete'):
            assert all(v['checks'].values())
            groups.append(v['name'])
    assert witnesses == 9 and failures == 4 and groups == [f'B{i:02d}' for i in range(1, 10)]
    assert result['complete_primal_systems'] == 113703
    report = {'schema': 'ndu.root.ratio-saved-originals-readback.v1', 'passed': True,
              'normal_exit_code': 0, 'frames': len(frames), 'groups': len(groups),
              'expected_failures': failures, 'independent_primal_dual_witnesses': witnesses,
              'candidate_solver_replays': 0, 'model_native_target_calls': 0,
              'source_before_after_equal': True, 'archive': pin(archive.read_bytes()),
              'actual_primal_systems': result['complete_primal_systems'],
              'actual_dual_systems': result['dual_systems_visited'],
              'actual_elapsed_seconds': receipt['elapsed_seconds']}
    with (ROOT / 'READBACK.original.json').open('x') as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write('\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
