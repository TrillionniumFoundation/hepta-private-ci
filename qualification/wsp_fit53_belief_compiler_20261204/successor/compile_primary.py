"""One numerical-safety successor: solver 2delta, exact final acceptance delta."""
import fractions
import hashlib
import json
import math
import pathlib
import platform
import struct
import sys
import time

import numpy as np
import scipy
from scipy.optimize import linprog

ROOT = pathlib.Path(__file__).resolve().parent
WORK = ROOT.parents[1]
F = fractions.Fraction
MARGIN = F(1, 2**20)
SOLVER_MARGIN = 2 * MARGIN
L1 = F(128)
LINF = F(16)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def write(name, data):
    with (ROOT / name).open('x') as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write('\n')

def unpack(text):
    b = bytes.fromhex(text)
    return list(struct.unpack('<' + 'd' * (len(b) // 8), b))

def bits_value(bits):
    return struct.unpack('>d', bytes.fromhex(bits))[0]

def rational(x):
    return format(x.numerator, 'd') + '/' + format(x.denominator, 'd')

def round_down(x):
    f = float(x)
    assert math.isfinite(f)
    if F(f) > x:
        f = math.nextafter(f, -math.inf)
    assert F(f) <= x
    return f

def round_up(x):
    f = float(x)
    assert math.isfinite(f)
    if F(f) < x:
        f = math.nextafter(f, math.inf)
    assert F(f) >= x
    return f

def verify_seal():
    seal = json.loads((ROOT / 'PRIMARY_SEAL.json').read_bytes())
    for name, meta in seal['files'].items():
        raw = (ROOT / name).read_bytes()
        assert len(raw) == meta['bytes'] and sha(raw) == meta['sha256'], name
    binding = json.loads((ROOT / 'PLAN_INPUTS.json').read_bytes())
    for path, meta in binding['files'].items():
        raw = (WORK / path).read_bytes()
        assert len(raw) == meta['bytes'] and sha(raw) == meta['sha256'], path
    assert sha((ROOT / 'PLAN.md').read_bytes()) == binding['plan_sha256']
    probe = json.loads((ROOT / 'THRESHOLD_PROBE.json').read_bytes())
    assert probe['plan_sha256'] == binding['threshold_origin_plan_sha256']
    assert probe['source_sha256'] == sha((ROOT / 'native_thresholds.rs').read_bytes())
    assert probe['m_inputs_sha256'] == sha((ROOT / 'threshold_m_bits.txt').read_bytes())
    assert probe['thresholds_sha256'] == sha((ROOT / 'thresholds.jsonl').read_bytes())
    assert probe['all_boundary_adjacencies_verified']
    return seal, binding

def build_system(data, table):
    original = unpack(data['original_head_f64_le_hex'])
    original_q = list(map(F, original))
    rows, rhs, records, equalities, eq_rhs = [], [], [], [], []
    constraints = []
    geometric_rejections = []
    for item in data['rows']:
        h = unpack(item['hidden_f64_le_hex'])
        hq = list(map(F, h))
        old = sum((a * b for a, b in zip(hq, original_q)), F(0))
        target = item['target_action']
        m = item['m']
        lo = hi = None
        if m >= 1:
            if target >= 4:
                geometric_rejections.append({'world': item['world'],
                    'index': item['native_state_index'], 'reason': 'terminal_cannot_strictly_exceed_m_at_least_1'})
        else:
            t = table[item['m_bits']]
            assert t['adjacent_predicates_verified']
            if target < 4:
                assert target == item['early_winner']
                if m == 0:
                    lo = hi = F(0)
                else:
                    lo = F(round_up(F(bits_value(t['early_lo_bits'])) + MARGIN))
                    hi = F(round_down(F(bits_value(t['early_hi_bits'])) - MARGIN))
            elif target == 4:
                hi = F(round_down(F(bits_value(t['put_hi_bits'])) - MARGIN))
            elif target == 5:
                lo = F(round_up(F(bits_value(t['call_lo_bits'])) + MARGIN))
        domain = {'world': item['world'], 'index': item['native_state_index'],
            'target_action': target, 'hidden_f64_le_hex': item['hidden_f64_le_hex'],
            'lower': rational(lo) if lo is not None else None,
            'upper': rational(hi) if hi is not None else None}
        solver_lo, solver_hi = lo, hi
        if m < 1 and m > 0:
            if target < 4:
                solver_lo = F(round_up(F(bits_value(t['early_lo_bits'])) + SOLVER_MARGIN))
                solver_hi = F(round_down(F(bits_value(t['early_hi_bits'])) - SOLVER_MARGIN))
            elif target == 4:
                solver_hi = F(round_down(F(bits_value(t['put_hi_bits'])) - SOLVER_MARGIN))
            elif target == 5:
                solver_lo = F(round_up(F(bits_value(t['call_lo_bits'])) + SOLVER_MARGIN))
        elif m == 0 and target >= 4:
            if target == 4:
                solver_hi = F(round_down(F(bits_value(t['put_hi_bits'])) - SOLVER_MARGIN))
            else:
                solver_lo = F(round_up(F(bits_value(t['call_lo_bits'])) + SOLVER_MARGIN))
        domain['solver_lower'] = rational(solver_lo) if solver_lo is not None else None
        domain['solver_upper'] = rational(solver_hi) if solver_hi is not None else None
        constraints.append(domain)
        lo, hi = solver_lo, solver_hi
        if lo is not None and hi is not None and lo > hi:
            geometric_rejections.append({'world': item['world'], 'index': item['native_state_index'],
                'reason': 'fixed_positive_margin_collapses_early_interval'})
        if lo is not None and hi is not None and lo == hi:
            # Actual sealed input contains no equality rows. Retain exact domain
            # for a verifier; the numeric solver can only propose represented words.
            equalities.append(h + [0.0] * 49)
            eq_rhs.append(float(lo - old))
        else:
            if lo is not None:
                b = old - lo
                rows.append([-x for x in h] + [0.0] * 49)
                rhs.append(round_down(b))
                records.append({'kind': 'action_lower', 'domain_index': len(constraints) - 1,
                    'exact_rhs': rational(b)})
            if hi is not None:
                b = hi - old
                rows.append(h + [0.0] * 49)
                rhs.append(round_down(b))
                records.append({'kind': 'action_upper', 'domain_index': len(constraints) - 1,
                    'exact_rhs': rational(b)})
    for j in range(49):
        a = [0.0] * 98
        a[j], a[49 + j] = 1.0, -1.0
        rows.append(a); rhs.append(0.0)
        records.append({'kind': 'delta_le_abs', 'coordinate': j, 'exact_rhs': '0/1'})
        a = [0.0] * 98
        a[j], a[49 + j] = -1.0, -1.0
        rows.append(a); rhs.append(0.0)
        records.append({'kind': 'negative_delta_le_abs', 'coordinate': j, 'exact_rhs': '0/1'})
    rows.append([0.0] * 49 + [1.0] * 49); rhs.append(128.0)
    records.append({'kind': 'l1_budget', 'exact_rhs': '128/1'})
    A = np.array(rows, dtype=np.float64)
    b = np.array(rhs, dtype=np.float64)
    assert len(A) == len(records)
    return original, constraints, A, b, records, equalities, eq_rhs, geometric_rejections

def main():
    total_start = time.perf_counter()
    seal, binding = verify_seal()
    write('PRIMARY_STARTED.json', {'plan_sha256': binding['plan_sha256'],
        'seal_sha256': sha((ROOT / 'PRIMARY_SEAL.json').read_bytes()),
        'started_unix_ns': time.time_ns(), 'single_successor_candidate_solve_only': True})
    result = {'schema': 'hepta.fit53-b49-numerical-safety-successor-result.v1',
        'plan_sha256': binding['plan_sha256'],
        'seal_sha256': sha((ROOT / 'PRIMARY_SEAL.json').read_bytes()),
        'python': sys.version, 'platform': platform.platform(),
        'numpy_version': np.__version__, 'scipy_version': scipy.__version__,
        'lp_solve_count': 0, 'candidate_created': False, 'native_quality_runs': 0}
    try:
        t0 = time.perf_counter()
        data = json.loads((ROOT / 'CONSTRAINT_INPUTS.json').read_bytes())
        threshold_rows = [json.loads(s) for s in (ROOT / 'thresholds.jsonl').read_text().splitlines()]
        table = {x['m_bits']: x for x in threshold_rows}
        assert len(table) == len(threshold_rows)
        original, domains, A, b, rows, eq, eq_rhs, rejections = build_system(data, table)
        assert len(eq) == 0, 'This sealed finite-domain successor admits no equality rows'
        bounds = [(-16., 16.)] * 49 + [(0., 16.)] * 49
        c = np.array([0.] * 49 + [1.] * 49)
        write('LINEAR_SYSTEM.json', {
            'schema': 'hepta.fit53-b49-exact-constraints.v1',
            'variables': 'delta49 followed by absolute-value auxiliary49',
            'original_head_f64_le_hex': data['original_head_f64_le_hex'],
            'domains': domains, 'inequality_rows': rows,
            'bounds': bounds, 'margin': rational(MARGIN),
            'l1_budget': rational(L1), 'linf_budget': rational(LINF),
            'internal_solver_margin': rational(SOLVER_MARGIN),
            'equality_count': len(eq), 'geometric_rejections': rejections,
            'float_rhs_rule': 'round exact right hand side downward; exact domain retained separately',
        })
        with (ROOT / 'LP_FLOAT_MATRICES.npz').open('xb') as f:
            np.savez(f, A_ub=A, b_ub=b, c=c,
                     A_eq=np.array(eq).reshape((-1, 98)), b_eq=np.array(eq_rhs),
                     bounds=np.array(bounds))
        result['construction_seconds'] = time.perf_counter() - t0
        result['linear_system_sha256'] = sha((ROOT / 'LINEAR_SYSTEM.json').read_bytes())
        result['float_matrices_sha256'] = sha((ROOT / 'LP_FLOAT_MATRICES.npz').read_bytes())
        result['inequality_count'] = len(A)
        result['equality_count'] = len(eq)
        result['geometric_rejections'] = rejections
        if rejections:
            result['status'] = 'fixed_class_geometric_infeasibility_before_solver'
            return
        options = {'primal_feasibility_tolerance': 1e-9,
                   'dual_feasibility_tolerance': 1e-9, 'time_limit': 60.}
        result['solver_options'] = options
        t0 = time.perf_counter()
        result['lp_solve_count'] = 1
        solved = linprog(c, A_ub=A, b_ub=b,
            A_eq=np.array(eq) if eq else None, b_eq=np.array(eq_rhs) if eq else None,
            bounds=bounds, method='highs', options=options)
        result['lp_seconds'] = time.perf_counter() - t0
        result['solver'] = {'status': int(solved.status), 'success': bool(solved.success),
            'message': solved.message, 'nit': int(solved.nit),
            'objective': float(solved.fun) if solved.fun is not None else None}
        if not solved.success:
            result['status'] = 'numeric_solver_report_only_no_exact_infeasibility_claim'
            return
        t0 = time.perf_counter()
        write('LP_PROPOSAL.json', {'delta': solved.x[:49].tolist(),
            'abs_auxiliary': solved.x[49:].tolist(),
            'reported_objective': float(solved.fun),
            'numeric_inequality_max_violation': float(np.max(A @ solved.x - b))})
        proposed = [float(a + d) for a, d in zip(original, solved.x[:49])]
        raw = struct.pack('<49d', *proposed)
        (ROOT / 'PROPOSED_HEAD.f64le').open('xb').write(raw)
        proposed = list(struct.unpack('<49d', (ROOT / 'PROPOSED_HEAD.f64le').read_bytes()))
        diff = [F(v) - F(o) for v, o in zip(proposed, original)]
        l1 = sum(map(abs, diff), F(0)); linf = max(map(abs, diff))
        violations = []
        for domain in domains:
            h = unpack(domain['hidden_f64_le_hex'])
            value = sum((F(a) * F(w) for a, w in zip(h, proposed)), F(0))
            lo = F(domain['lower']) if domain['lower'] is not None else None
            hi = F(domain['upper']) if domain['upper'] is not None else None
            if (lo is not None and value < lo) or (hi is not None and value > hi):
                violations.append({'world': domain['world'], 'index': domain['index'],
                    'actual_logit_exact': rational(value), 'lower': domain['lower'], 'upper': domain['upper']})
        verification = {'head_sha256': sha(raw), 'head_words': 49,
            'delta_l1_exact': rational(l1), 'delta_linf_exact': rational(linf),
            'delta_l1': float(l1), 'delta_linf': float(linf),
            'budget_verified': l1 <= L1 and linf <= LINF,
            'exact_domain_violation_count': len(violations), 'violations': violations}
        write('EXACT_PROPOSAL_CHECK.json', verification)
        result['serialization_and_exact_check_seconds'] = time.perf_counter() - t0
        result['proposal_check'] = {k: v for k, v in verification.items() if k != 'violations'}
        if not verification['budget_verified'] or violations:
            result['status'] = 'proposal_rejected_by_exact_represented_word_check'
            return
        model_path = WORK / 'runtime_wsp/native08-source-recovery/actual-run-20261204-v1/inputs/BASELINE_MODEL.json'
        model = json.loads(model_path.read_bytes())
        model['network']['w2'][3] = proposed[:48]
        model['network']['b2'][3] = proposed[48]
        write('CANDIDATE_MODEL.json', model)
        result['candidate_sha256'] = sha((ROOT / 'CANDIDATE_MODEL.json').read_bytes())
        result['candidate_created'] = True
        result['status'] = 'exact_linear_candidate_requires_actual_native_full_domain_validation'
    finally:
        result['total_local_primary_seconds'] = time.perf_counter() - total_start
        verify_seal()
        write('PRIMARY_RESULT.json', result)
        print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
