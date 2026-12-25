"""Read-only saved-PMF and interval certificate audit; no optimizer invocation."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import struct
import time
import zipfile

Q = 1 << 48
LABELS = ('learned_exact', 'archived_independent')
ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack_fraction(raw, at=0):
    sign, n, d = struct.unpack_from('>BII', raw, at)
    at += 9
    assert sign in (0, 1) and 0 < n <= 8192 and 0 < d <= 8192
    assert at + n + d <= len(raw)
    a = int.from_bytes(raw[at:at+n], 'big')
    b = int.from_bytes(raw[at+n:at+n+d], 'big')
    assert b > 0 and math.gcd(a, b) == 1 and not (a == 0 and sign)
    return F(-a if sign else a, b), at+n+d


def fraction_body(x):
    n, d = abs(x.numerator), x.denominator
    n = n.to_bytes(max(1, (n.bit_length()+7)//8), 'big')
    d = d.to_bytes((d.bit_length()+7)//8, 'big')
    return struct.pack('>BII', int(x < 0), len(n), len(d))+n+d


def record(x):
    q = x * Q
    return {'display': float(x), 'Q48': [q.numerator//q.denominator,
            -((-q.numerator)//q.denominator)], 'sha256': sha(fraction_body(x)),
            'numerator_bits': abs(x.numerator).bit_length(),
            'denominator_bits': x.denominator.bit_length()}


def decode_joint(raw):
    magic, count, n = struct.unpack_from('<8sII', raw)
    assert magic in (b'HPTGPM1\0', b'HPTSPM1\0') and count == 2
    assert 0 < n <= 8192 and len(raw) >= 16+n
    den = int.from_bytes(raw[16:16+n], 'big')
    at = 16+n
    rows = []
    for _ in range(count):
        reward, at = unpack_fraction(raw, at)
        calls, size = struct.unpack_from('<BI', raw, at)
        at += 5
        assert 1 <= calls <= 7 and 0 < size <= 8192 and at+size <= len(raw)
        numerator = int.from_bytes(raw[at:at+size], 'big')
        at += size
        assert 0 < numerator <= den
        rows.append((reward, calls, F(numerator, den)))
    assert at == len(raw) and sum(x[2] for x in rows) == 1
    return rows


def mix(left, right, t):
    rows = {}
    for scale, endpoint in ((1-t, left), (t, right)):
        for reward, calls, mass in endpoint:
            if scale:
                rows[reward, calls] = rows.get((reward, calls), F(0))+scale*mass
    return [(r, n, p) for (r, n), p in sorted(rows.items())]


def tail_stats(rows):
    assert sum(p for r, n, p in rows) == 1
    mean = sum(r*p for r, n, p in rows)
    calls = sum(n*p for r, n, p in rows)
    remaining = F(1, 20)
    tail = F(0)
    for r, n, p in sorted(rows, key=lambda row: row[0]):
        take = min(remaining, p)
        tail -= r*take
        remaining -= take
        if remaining == 0:
            break
    assert remaining == 0
    risk = 20*tail
    return dict(mean=mean, CVaR=risk, calls=calls,
                J=mean-risk/4-calls/100)


def affine_threshold(rows, eta):
    return eta+20*sum(p*max(-r-eta, F(0)) for r, n, p in rows)


def audit():
    start = time.process_time()
    audit_protocol = json.loads((ROOT/'AUDIT_PROTOCOL.json').read_text())
    for name, pin in audit_protocol['inputs'].items():
        raw = (ROOT/name).read_bytes()
        assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], name
    protocol = json.loads((ROOT/'PROTOCOL.json').read_text())
    result = json.loads((ROOT/'run/RESULT.json').read_text())
    assert result['completed'] and (ROOT/'run/RESULT.json').read_bytes() == (ROOT/'run/SUMMARY.json').read_bytes()
    candidate = json.loads((ROOT/'run/CANDIDATE.private.json').read_text())
    k = candidate['integer_k']; t = F(k, Q)
    assert type(k) is int and 0 <= k <= Q and candidate['scale_bits'] == 48
    assert candidate['policy_hashes'] == protocol['policy_hashes']
    raw_param = (ROOT/'run/MIX_Q48.f64le').read_bytes()
    assert len(raw_param) == 8 and F(struct.unpack('<d', raw_param)[0]) == k
    assert sha(raw_param) == candidate['parameter']['sha256']
    assert sha(fraction_body(t)) == result['exact_probability_sha256']
    data = {}
    with zipfile.ZipFile(ROOT/'INPUT.private.zip') as z:
        assert set(z.namelist()) == set(protocol['PMFS'])
        for name, pin in protocol['PMFS'].items():
            raw = z.read(name)
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
            data[name] = decode_joint(raw)
    stats = {}; lines = {}; common = []
    for law in LABELS:
        base = {label: tail_stats(data[law+'_'+label+'.bin']) for label in ('e6', 'safe', 'global')}
        stats[law] = base
        left, right = data[law+'_safe.bin'], data[law+'_global.bin']
        knots = sorted({-r for r, n, p in left+right})
        lines[law] = [(eta, affine_threshold(left, eta), affine_threshold(right, eta)) for eta in knots]
        common += [(base['safe']['mean']-base['global']['mean'],
                    base['e6']['mean']-base['safe']['mean']),
                   (base['global']['calls']-base['safe']['calls'],
                    base['safe']['calls']-base['e6']['calls'])]
        for label, key in (('e6', 'parent'), ('safe', 'safe'), ('global', 'global')):
            assert {name: record(x) for name, x in base[label].items()} == result['metrics'][law][key]
    certificates = json.loads((ROOT/'run/INTERVAL_CERTIFICATE.private.json').read_text())
    assert [r['eta_indices'] for r in certificates] == [[i,j] for i in range(len(lines[LABELS[0]])) for j in range(len(lines[LABELS[1]]))]
    lattice = set(); endpoints = set(); feasible = 0; inequalities_checked = 0
    for row in certificates:
        constraints = list(common)
        for law, index in zip(LABELS, row['eta_indices']):
            eta, left, right = lines[law][index]
            constraints.append((right-left, left-stats[law]['e6']['CVaR']))
        inequalities_checked += len(constraints)
        impossible = any(a == 0 and b > 0 for a, b in constraints)
        low = max([F(0)]+[-b/a for a,b in constraints if a < 0])
        high = min([F(1)]+[-b/a for a,b in constraints if a > 0])
        is_feasible = not impossible and low <= high
        assert is_feasible == row['feasible']
        if is_feasible:
            feasible += 1
            decoded = []
            for h in row['bounds_fraction_hex']:
                raw = bytes.fromhex(h); x, at = unpack_fraction(raw)
                assert at == len(raw); decoded.append(x)
            assert decoded == [low, high]
            endpoints.update(decoded)
            low_grid = math.ceil(low*Q); high_grid = math.floor(high*Q)
            expected = [low_grid, high_grid] if low_grid <= high_grid else []
            assert row['grid_endpoints'] == expected
            lattice.update(expected)
    selected = {}; gates = {}; critical_next = {}
    for law in LABELS:
        v = tail_stats(mix(data[law+'_safe.bin'], data[law+'_global.bin'], t))
        selected[law] = v
        assert {name: record(x) for name,x in v.items()} == result['metrics'][law]['selected']
        parent, safe = stats[law]['e6'], stats[law]['safe']
        gates[law] = dict(mean_not_lower=v['mean'] >= parent['mean'],
                         CVaR_not_higher=v['CVaR'] <= parent['CVaR'],
                         calls_not_higher=v['calls'] <= parent['calls'],
                         J_strictly_higher=v['J'] > parent['J'])
        assert all(gates[law].values())
        assert record(parent['CVaR']-v['CVaR']) == result['metrics'][law]['risk_budget_slack']
        for name in v:
            assert record(v[name]-parent[name]) == result['metrics'][law]['deltas_vs_E6'][name]
            assert record(v[name]-safe[name]) == result['metrics'][law]['deltas_vs_safe'][name]
        if k < Q:
            nxt = tail_stats(mix(data[law+'_safe.bin'], data[law+'_global.bin'], F(k+1,Q)))
            critical_next[law] = {'risk_budget_slack': record(parent['CVaR']-nxt['CVaR']),
                                 'risk_feasible': nxt['CVaR'] <= parent['CVaR']}
    endpoint_comparisons = 0
    for grid_k in sorted(lattice):
        v = tail_stats(mix(data[LABELS[0]+'_safe.bin'], data[LABELS[0]+'_global.bin'], F(grid_k,Q)))
        assert selected[LABELS[0]]['J'] >= v['J']
        if selected[LABELS[0]]['J'] == v['J']: assert k <= grid_k
        endpoint_comparisons += 1
    upper = max(tail_stats(mix(data[LABELS[0]+'_safe.bin'], data[LABELS[0]+'_global.bin'], x))['J'] for x in endpoints)
    assert record(upper-selected[LABELS[0]]['J']) == result['continuous_minus_Q48_primary_J']
    assert feasible == result['feasible_threshold_pairs'] and len(lattice) == result['unique_Q48_endpoints']
    return {'schema':'hepta-root-mixture-independent-scalar-audit-v1', 'passed':True,
            'audit_protocol_sha256':sha((ROOT/'AUDIT_PROTOCOL.json').read_bytes()),
            'source_sha256':sha(Path(__file__).read_bytes()),
            'source_RESULT_sha256':sha((ROOT/'run/RESULT.json').read_bytes()),
            'saved_joint_PMFS_redecoded':6, 'saved_joint_atoms':12,
            'threshold_pairs_checked':len(certificates), 'halfspaces_checked':inequalities_checked,
            'feasible_segments':feasible, 'Q48_endpoint_dominance_checks':endpoint_comparisons,
            'continuous_endpoint_checks':len(endpoints), 'candidate_integer_k':k,
            'binary64_parameter_exact':True, 'four_gates':gates,
            'next_lattice_point':critical_next,
            'independent_tail_fill':True, 'optimizer_calls':0,
            'new_Actor_DP_worlds_gradients_random_draws':0,
            'new_policy_selection':False, 'shared_raw_evidence_not_independent_data':True,
            'CPU_seconds':time.process_time()-start}


if __name__ == '__main__':
    value = audit()
    output = ROOT/'INDEPENDENT_AUDIT.json'
    with output.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2); stream.write('\n')
    print(json.dumps({'passed':value['passed'], 'CPU_seconds':value['CPU_seconds'],
                      'bytes':output.stat().st_size,'sha256':sha(output.read_bytes())}))
