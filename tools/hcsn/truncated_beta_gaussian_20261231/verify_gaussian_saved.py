"""Independent read-only checks of the original frozen Gaussian archive.

Recompute literal moments from saved F64 values with Fraction arithmetic.
Do not import or execute the constructor, its auditor, a filter, or HIA.
"""
from fractions import Fraction
from pathlib import Path, PurePosixPath
from math import comb, isfinite
import hashlib
import json
import sys
import time
import zipfile


ARCHIVE_SHA = '023df9adcea1861da9b65e507a5638352203be18bc57d342e90ff4195513fb31'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(pair):
    assert type(pair) is list and len(pair) == 2
    a, b = (int(v, 16) for v in pair)
    assert b > 0
    value = Fraction(a, b)
    assert (value.numerator, value.denominator) == (a, b)
    return value


def encoded(value):
    return [format(value.numerator, 'x'), format(value.denominator, 'x')]


def integral_monomial(alpha, beta, side, degree):
    lo, hi = (Fraction(0), Fraction(1, 2)) if side == 'lower' else (Fraction(1, 2), Fraction(1))
    return sum((Fraction((-1) ** j * comb(beta - 1, j), alpha + degree + j)
                * (hi ** (alpha + degree + j) - lo ** (alpha + degree + j))
                for j in range(beta)), Fraction(0))


def verify(path):
    start = time.monotonic()
    raw = Path(path).read_bytes()
    assert len(raw) == 2074673 and digest(raw) == ARCHIVE_SHA
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 40 and z.testzip() is None
        assert all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts for n in names)
        data = {n: z.read(n) for n in names}
    manifest = json.loads(data['CUSTODY_MANIFEST.json'])['files']
    assert len(manifest) == 39 and {r['path'] for r in manifest} == set(data) - {'CUSTODY_MANIFEST.json'}
    for r in manifest:
        assert len(data[r['path']]) == r['bytes'] and digest(data[r['path']]) == r['sha256']
    result = json.loads(data['raw/RESULT.json'])
    child = json.loads(data['CHILD_EXIT.json'])
    assert result['accepted'] is True and child['child_returncode'] == 0 and child['child_reaped'] is True
    assert data['DRIVER_STDERR.bin'] == b'' and data['raw/SOURCES_BEFORE.json'] == data['raw/SOURCES_AFTER.json']
    assert result['F64_filter_qualified'] is False and result['native_calls'] == result['owner_calls'] == 0
    raw_manifest = json.loads(data['raw/MANIFEST.json'])
    if type(raw_manifest) is dict:
        raw_manifest = raw_manifest['files']
    assert len(raw_manifest) == 27
    assert {r['path'] for r in raw_manifest} == {n[4:] for n in data if n.startswith('raw/')} - {'MANIFEST.json'}
    for r in raw_manifest:
        value = data['raw/' + r['path']]
        assert len(value) == r['bytes'] and digest(value) == r['sha256']
    totals = {k: 0 for k in result['actual_totals']}
    rows, maximum_error, projections, moments = [], Fraction(0), 0, 0
    for name in sorted(n for n in data if n.startswith('raw/RULE_')):
        assert time.monotonic() - start < 30
        rule = json.loads(data[name])
        audit = json.loads(data[name.replace('RULE_', 'AUDIT_')])
        cfg = rule['config']
        assert audit['accepted'] is True and audit['config'] == cfg
        assert rule['float_weights_renormalized'] is False and cfg['root_bits'] == 256
        n = cfg['nodes']
        assert len(rule['nodes']) == n and len(rule['moments']) == len(audit['projected_literal_moment_errors']) == 2 * n
        nodes, weights = [], []
        last = Fraction(0)
        for ordinal, item in enumerate(rule['nodes'], 1):
            x, w = float.fromhex(item['f64_node_hex']), float.fromhex(item['f64_weight_hex'])
            assert isfinite(x) and isfinite(w) and 0 < x < 1 and w > 0
            x, w = Fraction.from_float(x), Fraction.from_float(w)
            root_lo, root_hi = map(rational, item['root'])
            weight_lo, weight_hi = map(rational, item['weight'])
            assert item['ordinal'] == ordinal and 0 < root_lo <= root_hi < 1 and root_lo > last
            assert 0 < weight_lo <= weight_hi and root_hi - root_lo <= Fraction(1, 2 ** 256)
            assert weight_hi - weight_lo <= Fraction(1, 2 ** 128)
            assert max(abs(x - root_lo), abs(x - root_hi)) <= rational(item['node_error_bound']) <= Fraction(1, 2 ** 48)
            assert max(abs(w - weight_lo), abs(w - weight_hi)) <= rational(item['weight_error_bound']) <= Fraction(1, 2 ** 48)
            nodes.append(x); weights.append(w); last = root_hi; projections += 2
        norm = integral_monomial(cfg['alpha'], cfg['beta'], cfg['side'], 0)
        powers = [Fraction(1)] * n
        errors = []
        for degree in range(2 * n):
            exact = integral_monomial(cfg['alpha'], cfg['beta'], cfg['side'], degree) / norm
            assert exact == rational(rule['moments'][degree])
            observed = sum((w * power for w, power in zip(weights, powers)), Fraction(0))
            error = abs(observed - exact)
            assert error == rational(audit['projected_literal_moment_errors'][degree])
            assert error <= Fraction(1, 2 ** 40)
            errors.append(error); moments += 1
            powers = [power * x for power, x in zip(powers, nodes)]
        assert max(errors) == rational(audit['maximum_projected_literal_moment_error'])
        maximum_error = max(maximum_error, *errors)
        for key in totals:
            assert type(audit[key]) is int and audit[key] >= 0
            totals[key] += audit[key]
        rows.append({'rule': name[9:-5], 'nodes': n, 'moments_recomputed': 2 * n,
                     'maximum_literal_moment_error_approx': float(max(errors)),
                     'raw_rule_sha256': digest(data[name]), 'original_audit_sha256': digest(data[name.replace('RULE_', 'AUDIT_')])})
    assert len(rows) == result['rules_completed'] == 10 and totals == result['actual_totals']
    assert maximum_error == rational(result['maximum_projected_literal_moment_error'])
    rejections = json.loads(data['raw/REJECTIONS.json'])
    inputs = json.loads(data['raw/INPUT_REJECTIONS.json'])
    assert len(rejections) == result['actual_rejections'] == 20 and len(inputs) == 6
    assert len({r['name'] for r in rejections}) == 20 and all(r['rejected'] is True for r in rejections)
    assert rejections[:6] == inputs
    mirrors = json.loads(data['raw/MIRROR_CHECKS.json'])
    assert len(mirrors) == 69 and sum(r['checks'] for r in mirrors) == result['reflection_scalar_checks'] == 276
    return {'schema': 'hepta.gaussian-rule.root-saved-review.v1', 'accepted': True,
            'archive_bytes': len(raw), 'archive_sha256': ARCHIVE_SHA,
            'all_members_read': len(data), 'outer_member_hashes_checked': len(manifest),
            'raw_member_hashes_checked': len(raw_manifest), 'rules': rows,
            'literal_moments_independently_recomputed': moments,
            'node_and_weight_projection_bounds_rechecked': projections,
            'maximum_literal_moment_error_exact_hex': encoded(maximum_error),
            'maximum_literal_moment_error_approx': float(maximum_error),
            'original_audit_totals_reaggregated': totals,
            'original_rejections_inspected': 20, 'original_reflection_records_inspected': 69,
            'constructor_or_auditor_reexecution': 0, 'candidate_filter_calls': 0,
            'HIA_calls': 0, 'native_calls': 0, 'owner_calls': 0,
            'elapsed_seconds': time.monotonic() - start,
            'scope': 'Saved artifact identity, original result consistency, exact literal moments and projection bounds. Original root isolation and orthogonality are retained audited results, not rerun here. No F64 recurrence, task, owner or RSI qualification.'}


if __name__ == '__main__':
    result = verify(sys.argv[1])
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write('\n')
    print(json.dumps({'accepted': result['accepted'], 'rules': len(result['rules']),
                      'moments': result['literal_moments_independently_recomputed'],
                      'elapsed_seconds': result['elapsed_seconds']}))
