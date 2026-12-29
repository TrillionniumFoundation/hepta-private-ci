"""Read-only independent binary/exact-dual audit; imports no experiment code."""
from fractions import Fraction as Q
from pathlib import Path
import gzip
import hashlib
import json
import math
import os
import resource
import signal
import struct
import time
import zipfile

BASE = Path('/tmp/hepta-wsp-3b67-two-law-q1-download/unpacked')
OUT = BASE / 'results_q1'
DEST = Path(__file__).with_name('ROOT_INDEPENDENT_AUDIT.private.json')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_json(p):
    return json.loads(p.read_bytes())


class Reader:
    def __init__(self, b): self.b, self.pos = b, 0
    def take(self, n):
        assert 0 <= n and self.pos + n <= len(self.b)
        v = self.b[self.pos:self.pos+n]; self.pos += n; return v
    def unpack(self, fmt): return struct.unpack(fmt, self.take(struct.calcsize(fmt)))
    def rat(self):
        neg, nl, dl = self.unpack('>BII')
        assert neg in (0, 1) and 1 <= nl <= 8192 and 1 <= dl <= 8192
        nb, db = self.take(nl), self.take(dl)
        assert (nl == 1 or nb[0]) and db[0]
        n, d = int.from_bytes(nb, 'big'), int.from_bytes(db, 'big')
        assert d > 0 and math.gcd(n, d) == 1 and not (neg and n == 0)
        return Q(-n if neg else n, d)
    def end(self): assert self.pos == len(self.b)


def rat_bytes(q):
    n, d = abs(q.numerator), q.denominator
    nb = n.to_bytes(max(1, (n.bit_length()+7)//8), 'big')
    db = d.to_bytes(max(1, (d.bit_length()+7)//8), 'big')
    return struct.pack('>BII', int(q < 0), len(nb), len(db)) + nb + db


def decode_reference(ref, dictionary):
    r = dictionary[ref['sha256']]
    n, d = int(r['numerator_hex'], 16), int(r['denominator_hex'], 16)
    assert d > 0 and math.gcd(n, d) == 1 and not (n == 0 and r['negative'])
    q = Q(-n if r['negative'] else n, d)
    assert hashlib.sha256(rat_bytes(q)).hexdigest() == ref['sha256']
    t = q * 2**64
    assert ref['Q64'] == [t.numerator // t.denominator, -((-t.numerator) // t.denominator)]
    return q


def report(q):
    return {'numerator_hex': format(abs(q.numerator), 'x'), 'negative': q < 0,
            'denominator_hex': format(q.denominator, 'x'), 'approximate': float(q)}


def matrix(data):
    r = Reader(data)
    magic = b'HEPTA-JOINT-ETA1-LP-V1\0'
    assert r.take(len(magic)) == magic
    n, tau, neq, nub = r.unpack('>4I')
    assert (n, tau, neq, nub) == (1469, 1468, 401, 39)
    groups = []
    for count in (neq, nub):
        rows = []
        for _ in range(count):
            length, = r.unpack('>I'); assert 1 <= length <= 100
            label, rhs = r.take(length).decode('ascii'), r.rat()
            size, = r.unpack('>I'); assert 0 <= size <= n
            coefficients, previous = {}, -1
            for _ in range(size):
                column, = r.unpack('>I'); assert previous < column < n
                value = r.rat(); assert value != 0
                coefficients[column] = value; previous = column
            rows.append((label, coefficients, rhs))
        assert len({row[0] for row in rows}) == len(rows)
        groups.append(rows)
    r.end()
    return n, tau, groups[0], groups[1]


def new_pmf(prefix):
    result, common_den, total = {}, None, None
    for part in range(4):
        r = Reader((OUT / (prefix + str(part) + '.private.bin')).read_bytes())
        magic, first, size, count, nd = r.unpack('<8sIIII')
        assert magic == b'HPTLPM1\0' and first == part*300 and count == max(0, min(300, size-first))
        assert 1 <= size <= 1188 and 1 <= nd <= 8192
        db = r.take(nd); assert db[0]
        denominator = int.from_bytes(db, 'big')
        if common_den is None: common_den, total = denominator, size
        assert denominator == common_den and total == size
        previous = None
        for _ in range(count):
            reward = r.rat(); calls, width = r.unpack('<BI')
            assert 1 <= calls <= 7 and 1 <= width <= 8192
            word = r.take(width); assert word[0]
            numerator = int.from_bytes(word, 'big'); assert 0 < numerator <= denominator
            key = reward, calls
            assert key not in result and (previous is None or previous < key)
            result[key] = Q(numerator, denominator); previous = key
        r.end()
    assert len(result) == total and sum(result.values()) == 1
    return result


def old_pmf(data):
    r = Reader(data)
    magic, count, nd = r.unpack('<8sII')
    assert magic in (b'HPTGPM1\0', b'HPTSPM1\0') and 1 <= count <= 108 and 1 <= nd <= 8192
    db = r.take(nd); assert db[0]; denominator = int.from_bytes(db, 'big')
    result = {}
    for _ in range(count):
        reward = r.rat(); calls, width = r.unpack('<BI'); word = r.take(width)
        assert 1 <= calls <= 7 and 1 <= width <= 8192 and word[0]
        key = reward, calls; assert key not in result
        result[key] = Q(int.from_bytes(word, 'big'), denominator)
    r.end(); assert sum(result.values()) == 1 and all(p > 0 for p in result.values())
    return result


def metrics(pmf):
    assert sum(pmf.values()) == 1
    mean = sum((r*p for (r, _), p in pmf.items()), Q(0))
    calls = sum((c*p for (_, c), p in pmf.items()), Q(0))
    remaining, tail = Q(1, 20), Q(0)
    for (reward, _), probability in sorted(pmf.items()):
        take = min(remaining, probability)
        tail -= reward * take; remaining -= take
        if remaining == 0: break
    assert remaining == 0
    cvar = 20 * tail
    hinge = 1 + 20 * sum((max(-r-1, Q(0))*p for (r, _), p in pmf.items()), Q(0))
    return {'mean': mean, 'calls': calls, 'CVaR': cvar, 'J': mean-cvar/4-calls/100,
            'hinge1': hinge, 'hinge_J': mean-hinge/4-calls/100}


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (90,95))
    signal.alarm(120)
    source_pin = pin(Path(__file__).read_bytes())
    protocol_path = Path(__file__).with_name('ROOT_INDEPENDENT_AUDIT_PROTOCOL.json')
    protocol = read_json(protocol_path)
    assert protocol['source'] == source_pin
    result_raw = (OUT/'RESULT.json').read_bytes()
    assert pin(result_raw) == protocol['original_result']
    result = json.loads(result_raw)
    artifact = read_json(OUT/'ARTIFACTS.json')
    for name, expected in artifact['files'].items():
        assert pin((OUT/name).read_bytes()) == expected, name
    dictionary = read_json(OUT/'FRACTIONS.private.json')['fractions']
    def q(ref): return decode_reference(ref, dictionary)
    dual = read_json(OUT/'U11_EXACT_DUAL.json')
    decoded = {}
    baseline_rows_checked = 0
    for label in ('U11', 'L11'):
        raw = (OUT/(label+'_MATRIX.private.bin')).read_bytes()
        expected = result['matrices'][label]['identity']
        assert pin(raw) == {k: expected[k] for k in ('bytes','sha256')}
        decoded[label] = matrix(raw)
    n, tau, eq, ub = decoded['U11']
    # Original layout lists root legal actions [0,1,2,4,5]; column3 is SUBMIT0.
    support_path = BASE/'input/SUPPORT_INPUT.private.zip'
    assert pin(support_path.read_bytes()) == protocol['support_archive']
    with zipfile.ZipFile(support_path) as z:
        layout = json.loads(z.read('CLOSURE_LAYOUT.private.json'))
        assert layout['nodes'][0]['legal'] == [0, 1, 2, 4, 5] and layout['nodes'][0]['fee'] == '0'
        probabilities = []
        for part in layout['parts']:
            raw = z.read(part['file']); assert pin(raw) == {k: part[k] for k in ('bytes','sha256')}
            r = Reader(raw); magic, first, count, width = r.unpack('<8sIII')
            assert magic == b'HPTGEV1\0' and first == len(probabilities) and width == 1 and count == part['rows']
            probabilities.extend(r.rat() for _ in range(count)); r.end()
        assert len(probabilities) == 833
        primary_p = probabilities[layout['nodes'][0]['positive_index']]
        world = json.loads(gzip.decompress(z.read('world.json.gz')))
        secondary_p = Q(world['raw_laws']['independent']['posterior'][0])
        e6 = [old_pmf(z.read('PMF_'+law+'_e6.private.bin')) for law in ('learned_exact','archived_independent')]
    for _, (_, _, eqs, ubs) in decoded.items():
        for _, row, rhs in eqs:
            assert row.get(3, Q(0)) == rhs
            baseline_rows_checked += 1
        for _, row, rhs in ubs:
            assert row.get(3, Q(0)) <= rhs
            baseline_rows_checked += 1
    assert decoded['U11'][:2] == decoded['L11'][:2] and eq == decoded['L11'][2]
    changed_rows = []
    differences = {}
    for a, b in zip(ub, decoded['L11'][3]):
        assert a[0] == b[0] and a[2] == b[2]
        delta = {k: b[1].get(k,Q(0))-a[1].get(k,Q(0)) for k in set(a[1])|set(b[1])}
        delta = {k:v for k,v in delta.items() if v}
        if delta: changed_rows.append(a[0]); differences[a[0]] = delta
    assert set(changed_rows) == {'mean_budget_1','risk_budget_1','fixed_hinge_gain_1'}
    D = {k: v/2 for k,v in differences['mean_budget_1'].items()}
    assert len(D) == 5 and all(v > 0 for v in D.values())
    assert differences['risk_budget_1'] == {k:40*v for k,v in D.items()}
    assert differences['fixed_hinge_gain_1'] == {k:12*v for k,v in D.items()}
    y, v = list(map(q,dual['equality_duals'])), list(map(q,dual['inequality_duals']))
    assert len(y) == len(eq) and len(v) == len(ub) and min(v) >= 0
    columns, bound = [Q(0)]*n, Q(0)
    for weight, (_, row, rhs) in list(zip(y,eq))+list(zip(v,ub)):
        bound += weight*rhs
        for j,a in row.items(): columns[j] += weight*a
    assert columns[tau] == 1 and min(columns[:tau]) >= 0
    assert bound == q(dual['bound']) and bound == q(result['fixed_eta_joint_upper'])
    assert min(columns[:tau]) == q(dual['minimum_nonnegative_column_after'])
    repair = q(dual['mass_dual_added'])
    mass = next(i for i,row in enumerate(ub) if row[0]=='proved_nonnegative_mass_at_most8')
    assert ub[mass][1] == {i:Q(1) for i in range(tau)} and ub[mass][2] == 8 and v[mass] >= repair
    before_min = min(columns[:tau]) - repair
    assert before_min == q(dual['minimum_nonnegative_column_before'])
    assert repair == max(Q(0), -before_min) and 8*repair == q(dual['upper_bound_added'])
    assert q(dual['free_tau_column']) == 1
    policies = [read_json(OUT/(name+'_POLICY.private.json')) for name in ('PROPOSAL','FINAL')]
    for policy in policies:
        assert len(policy['rows']) == 396 and policy['law_observable_to_policy'] is False
        for i,row in enumerate(policy['rows']):
            assert row['node'] == i and len({a['action'] for a in row['actions']}) == len(row['actions'])
            assert all(a['action'] in layout['nodes'][i]['legal'] and q(a['probability']) > 0 for a in row['actions'])
            assert sum(q(a['probability']) for a in row['actions']) == 1
        assert [(a['action'],q(a['probability'])) for a in policy['rows'][0]['actions']] == [(4,Q(1))]
    assert policies[0]['rows'] == policies[1]['rows'] and q(result['candidate']['root_budget_repair']['lambda']) == 1
    pmf_rows = []
    for law, positive in enumerate((primary_p,secondary_p)):
        expected = {(Q(-1),1):positive, (Q(1),1):1-positive}
        proposal, final = new_pmf('PROPOSAL_LAW'+str(law)+'_'), new_pmf('FINAL_LAW'+str(law)+'_')
        assert proposal == final == expected
        values, budgets = metrics(final), metrics(e6[law])
        for key,ref in result['baselines'][law]['root_SUBMIT0'].items(): assert values[key] == q(ref)
        for key,ref in result['baselines'][law]['E6_budgets'].items(): assert budgets[key] == q(ref)
        assert values['mean'] >= budgets['mean'] and values['hinge1'] <= budgets['CVaR'] and values['CVaR'] <= budgets['CVaR'] and values['calls'] <= budgets['calls']
        saved = result['candidate']['final_metrics'][law]
        for key in values: assert values[key] == q(saved[key])
        assert q(saved['fixed_hinge_gain']) == q(saved['actual_CVaR_gain']) == 0
        pmf_rows.append({'law':law,'atoms':len(final),'root_probability':report(positive),
                         'metrics':{k:report(qv) for k,qv in values.items()},'all_exact_budgets_pass':True})
    assert q(result['certified_lower']) == 0 and q(result['fixed_eta_interval_gap']) == bound
    audit = {'schema':'hepta-two-law-root-independent-audit-v1','passed':True,'source':source_pin,
             'original_result':pin(result_raw),'protocol':pin(protocol_path.read_bytes()),
             'all_artifact_identities_checked':len(artifact['files']), 'matrix_columns_checked':n,
             'baseline_rows_checked':baseline_rows_checked,'matrix_tightening_rows':changed_rows,
             'unrepaired_minimum_column':report(before_min),'repair_cost':report(8*repair),
             'exact_upper':report(bound),'root_policies_and_pmfs':pmf_rows,
             'new_solver_calls':0,'new_graph_pmf_evaluations':0,'new_model_calls':0,
             'scope':'Independent saved-matrix dual and source-root PMF verification. Fixed eta1 only; original outer-relaxation derivation separately statically reviewed.',
             'wall_seconds':time.perf_counter()-wall,'CPU_seconds':time.process_time()-cpu}
    raw=(json.dumps(audit,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with DEST.open('xb') as f:f.write(raw)
    print(json.dumps({'passed':True,'result':pin(raw),'CPU_seconds':audit['CPU_seconds'],'wall_seconds':audit['wall_seconds']}))


if __name__ == '__main__': main()
