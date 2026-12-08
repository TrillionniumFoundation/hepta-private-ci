"""Recount saved rational certificates; no root, interval-function, or BVP solve."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import time


EXPECTED = {
    'PROTOCOL.json': '28237aceaf11dd719733a89972db1f900e4ea9c6ea066dee80224da5705b9a55',
    'CERTIFICATION_SCHEME.md': '5d67c876eaf574b7365530698b50dda83a9c25145dddb036f8f25e561ad9156b',
    'certify_spectrum.py': 'f5fe7870a2e58ae9c6137dd5c6d3d8878e3a982c27f34f18c33f2e5b5a7ab1ec',
    'RESULTS.json': '5ebe16591591669592d147b6e71082be457dbc83de1be903a53c7474983f709c',
}
Q = 10**30


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pair(value):
    return F(value['lower']), F(value['upper'])


def ceil30(value):
    return F(-((-value.numerator*Q)//value.denominator), Q)


def sqrt_lower(value):
    # Exact integer arithmetic, not a transcendental interval re-evaluation.
    return F(math.isqrt(value.numerator*Q*Q//value.denominator), Q)


def recount(home):
    counts = Counter()

    def check(group, name, condition):
        counts[group] += 1
        if not condition:
            raise AssertionError(group+': '+name)

    for name, identity in EXPECTED.items():
        check('identity', name, sha(home/name) == identity)
    protocol = json.loads((home/'PROTOCOL.json').read_text())
    result = json.loads((home/'RESULTS.json').read_text())
    check('identity', 'producer roles', result['source_sha256'] == {k: v for k, v in EXPECTED.items() if k != 'RESULTS.json'})
    for role in ('manifest', 'analytic_core', 'theory'):
        ref = protocol['frozen_parent']
        check('identity', 'parent '+role, sha(home/ref[role]) == ref[role+'_sha256'])

    def saved_ranges(value):
        if isinstance(value, dict):
            if set(value) == {'lower', 'upper'}:
                lo, hi = pair(value)
                check('saved_endpoint_encoding', 'ordered', lo <= hi)
                check('saved_endpoint_encoding', 'directed export grid', Q % lo.denominator == Q % hi.denominator == 0)
                check('saved_endpoint_encoding', 'canonical rational text', str(lo) == value['lower'] and str(hi) == value['upper'])
            for child in value.values():
                saved_ranges(child)
        elif isinstance(value, list):
            for child in value:
                saved_ranges(child)
        elif isinstance(value, float):
            check('saved_finite_values', 'finite float', math.isfinite(value))
    saved_ranges(result)
    p = {k: F(v) for k, v in protocol['parameters_exact_rational'].items()}
    rspec = protocol['stationary_roots']
    target_width = F(rspec['target_enclosure_width_exact_rational'])
    check('root_identity', 'fixed order', [r['index'] for r in result['roots']] == [0, 1, 2])
    root_reports = []
    for root in result['roots']:
        index = root['index']
        group = 'root_'+str(index)
        initial = list(map(F, rspec['ordered_initial_brackets_exact_rational'][index]))
        lo, hi = initial
        signs = rspec['required_endpoint_signs'][index]
        check(group, 'fixed bracket', list(map(F, root['initial_bracket'])) == initial)
        check(group, 'guard and reset', p['ell'] < lo < hi < p['u'] < p['a'])
        endpoints = root['initial_residual_enclosures'].copy()
        for sign, residual in zip(signs, endpoints):
            rl, ru = pair(residual)
            check(group, 'prescribed initial strict sign', rl > 0 if sign == 1 else ru < 0)
        trace = root['bisection_trace']
        check(group, 'finite trace budget', len(trace) <= rspec['maximum_bisections_per_root'])
        for iteration, row in enumerate(trace):
            check(group, 'iteration order', row['iteration'] == iteration)
            check(group, 'stopping rule not bypassed', hi-lo > target_width)
            mid = (lo+hi)/2
            check(group, 'exact midpoint', F(row['midpoint']) == mid)
            rl, ru = pair(row['residual'])
            sign = 1 if rl > 0 else -1 if ru < 0 else 0
            check(group, 'saved strict midpoint sign', sign != 0 and sign == row['sign'])
            if sign == signs[0]:
                lo, endpoints[0] = mid, row['residual']
            else:
                hi, endpoints[1] = mid, row['residual']
        check(group, 'retained final bracket', root['bracket'] == root['retained_bracket'] == [str(lo), str(hi)])
        check(group, 'width and target', F(root['width']) == hi-lo <= target_width)
        check(group, 'completed root state', root['certified'] is True and root['current_midpoint'] is None and 'failure' not in root)
        check(group, 'BVP midpoint identity', root['binary64_midpoint_for_BVP_only'] == float((lo+hi)/2))
        stat = {k: pair(v) for k, v in root['stationary'].items()}
        check(group, 'positive stationary quantities', all(v[0] > 0 for v in stat.values()))
        check(group, 'mean cycle interval arithmetic', stat['B0'] == (p['d']+stat['Ta'][0], p['d']+stat['Ta'][1]))
        check(group, 'top mean exceeds reset mean', stat['TL'][0] > stat['Ta'][1])
        gain_lo = p['w']*stat['J'][0]**2*stat['Q0'][0]
        gain_hi = p['w']*stat['J'][1]**2*stat['Q0'][1]
        dc = gain_hi < 1 if index != 1 else gain_lo > 1
        check(group, 'independent DC threshold from saved J and Q', dc)
        check(group, 'stored DC threshold', stat['gain'][1] < 1 if index != 1 else stat['gain'][0] > 1)
        check(group, 'DC flag', root['dc_gate'] is True)
        check(group, 'positive bounded mobility', 0 < stat['mobility'][0] <= stat['mobility'][1] <= F(7, 10))
        root_reports.append(dict(index=index, bracket=root['bracket'], binary64_display=float((lo+hi)/2),
                                 width=str(hi-lo), bisections=len(trace), retained_endpoint_sign_enclosures=endpoints,
                                 gain_saved=root['stationary']['gain'], dc_gate=True))
    for a, b in zip(result['roots'], result['roots'][1:]):
        check('root_identity', 'disjoint ordered final boxes', F(a['bracket'][1]) < F(b['bracket'][0]))

    cspec = protocol['outer_branch_certificate']
    epsilon, radius = F(cspec['low_frequency_endpoint_exact_rational']), F(cspec['high_frequency_radius_exact_rational'])
    tau, target = F(cspec['comparison_controller_time_exact_rational']), F(cspec['target_strict_upper_bound_exact_rational'])
    check('outer_identity', 'fixed outer order', [c['root_index'] for c in result['outer_certificates']] == [0, 2])
    certificate_reports = []
    for certificate in result['outer_certificates']:
        index = certificate['root_index']; group = 'outer_'+str(index)
        root = result['roots'][index]
        stat = {k: pair(v) for k, v in root['stationary'].items()}
        numerator = p['w']*stat['J'][1]*stat['Q0'][1]
        check(group, 'full root box identity', certificate['root_bracket'] == root['bracket'])
        check(group, 'fixed frequency parameters', [F(certificate[k]) for k in ('epsilon', 'radius', 'target')] == [epsilon, radius, target])
        check(group, 'complete traversal state', certificate['unprocessed_intervals'] == [] and certificate['current_segment'] is None and certificate['middle_failure'] is None)
        lowden = stat['B0'][0]-epsilon*stat['M2'][1]/2
        check(group, 'low positive denominator', lowden > 0 and pair(certificate['low_denominator'])[0] > 0)
        low_safe = ceil30(numerator/lowden)
        check(group, 'low conservative recount strict target', low_safe < target)
        check(group, 'stored low strict target', 0 < pair(certificate['low_frequency_bound'])[1] < target and certificate['low_frequency_pass'] is True)
        cursor = epsilon; safe_uppers = []; leaf_depths = []
        rows = certificate['intervals']
        for row in rows:
            left, right, midpoint = (F(row[k]) for k in ('left', 'right', 'midpoint'))
            depth = row['depth']; half = (right-left)/2
            check(group, 'no gap or overlap', left == cursor and left < right <= radius)
            check(group, 'exact segment midpoint', midpoint == (left+right)/2)
            check(group, 'dyadic leaf depth', isinstance(depth, int) and 0 <= depth <= cspec['maximum_subdivision_depth'])
            width = (radius-epsilon)/2**depth
            check(group, 'exact dyadic width', right-left == width)
            check(group, 'exact dyadic address', ((left-epsilon)/width).denominator == 1)
            abs_lo, abs_hi = pair(row['midpoint_abs_B'])
            lip = F(row['B_lipschitz_upper_exact'])
            lip_lo = min(stat['M2'][0]/2, stat['B0'][0]/left+2/left**2)
            lip_safe = min(stat['M2'][1]/2, stat['B0'][1]/left+2/left**2)
            check(group, 'recorded Lipschitz arithmetic', 0 < lip_lo <= lip <= lip_safe)
            den_safe = abs_lo-lip_safe*half
            check(group, 'independent whole-segment denominator positive', den_safe > 0)
            den_lo, den_hi = pair(row['B_whole_interval_lower'])
            check(group, 'saved positive denominator', den_lo > 0)
            check(group, 'saved denominator consistency', abs_lo-lip*half-F(1,Q) <= den_lo <= den_hi <= abs_hi-lip*half+F(1,Q))
            controller_squared = 1+(tau*left)**2
            check(group, 'independent rational squared target', numerator**2 < target**2*den_safe**2*controller_squared)
            safe = ceil30(numerator/(den_safe*sqrt_lower(controller_squared)))
            check(group, 'independent rational upper target', safe < target)
            check(group, 'saved segment target', 0 < pair(row['loop_bound'])[1] < target)
            safe_uppers.append(safe); leaf_depths.append(depth); cursor = right
        check(group, 'complete exact cover', cursor == radius and certificate['exact_coverage_verified'] is True)
        check(group, 'accepted count', len(rows) == certificate['accepted_segments'] <= cspec['maximum_accepted_segments_per_outer_root'])
        check(group, 'full binary tree node count', certificate['processed_segments'] == 2*len(rows)-1 <= cspec['maximum_processed_segments_per_outer_root'])
        check(group, 'depth maximum', max(leaf_depths) == certificate['maximum_depth_used'])
        hitting_lo, hitting_hi = pair(certificate['high_frequency_hitting_bound'])
        check(group, 'tail hitting bound positive below one', 0 <= hitting_lo <= hitting_hi < 1)
        check(group, 'tail radius premise', radius >= 4*p['D']*abs(p['alpha']))
        # A looser algebraic tail using the saved hitting bound. No exp/cosh is
        # evaluated: coth(x)<=1+1/x and |a_H|<=alpha*Z, for this positive alpha.
        xR = F(4)
        check(group, 'fixed xR exactly four', xR*xR == radius/(4*p['D']))
        Zmin, Zmax = p['L']-F(root['bracket'][1]), p['L']-F(root['bracket'][0])
        check(group, 'positive span and reset gap', Zmin > 0 and p['a'] > F(root['bracket'][1]))
        radicand = radius/p['D']+abs(p['alpha'])
        sqrt_up = sqrt_lower(radicand)+F(1,Q)
        tail_safe = ceil30(p['w']*stat['J'][1]*(sqrt_up*(1+1/(xR*Zmin))+p['alpha']*Zmax)/(tau*radius*(1-hitting_hi)))
        check(group, 'coarse saved-bound tail strict target', tail_safe < target)
        check(group, 'stored tail strict target', 0 < pair(certificate['high_frequency_bound'])[1] < target and certificate['high_frequency_pass'] is True)
        middle = max(pair(row['loop_bound'])[1] for row in rows)
        whole = max(middle, pair(certificate['low_frequency_bound'])[1], pair(certificate['high_frequency_bound'])[1])
        check(group, 'stored middle maximum', F(certificate['middle_frequency_rational_upper']) == middle)
        check(group, 'stored whole maximum and gap', F(certificate['whole_loop_rational_upper']) == whole and F(certificate['certified_gap_to_one_exact_rational']) == 1-whole)
        check(group, 'certification flag', certificate['certified'] is True and whole < target)
        safe_whole = max(low_safe, max(safe_uppers), tail_safe)
        certificate_reports.append(dict(root_index=index, accepted_segments=len(rows), processed_segments=certificate['processed_segments'],
            maximum_depth=max(leaf_depths), exact_cover=[str(epsilon),str(radius)], minimum_saved_segment_denominator=str(min(pair(row['B_whole_interval_lower'])[0] for row in rows)),
            saved_whole_upper=str(whole), saved_whole_upper_decimal=float(whole), saved_gap_to_one=str(1-whole),
            conservative_recount_low_upper=str(low_safe), conservative_recount_middle_upper=str(max(safe_uppers)),
            conservative_recount_tail_upper=str(tail_safe), conservative_recount_whole_upper=str(safe_whole),
            conservative_recount_whole_upper_decimal=float(safe_whole), all_strict_targets_pass=True))

    middle = result['middle_instability']
    check('middle', 'fixed bracket', middle['bracket'] == protocol['middle_branch_instability']['positive_real_root_bracket_exact_rational'] and middle['root_index'] == 1)
    gain = pair(result['roots'][1]['stationary']['gain'])
    check('middle', 'DC subtraction exact from saved gain', pair(middle['characteristic_at_zero']) == (1-gain[1], 1-gain[0]))
    check('middle', 'strict characteristic signs', pair(middle['characteristic_at_zero'])[1] < 0 < pair(middle['characteristic_at_right'])[0])
    check('middle', 'instability flag', middle['certified_positive_real_root'] is True)
    bs = protocol['independent_response_bvp']; bvp_reports = []
    check('BVP', 'fixed branch order', [b['root_index'] for b in result['independent_response_bvp']] == [0,1,2])
    for record in result['independent_response_bvp']:
        index = record['root_index']
        check('BVP', 'midpoint role', record['boundary_binary64'] == result['roots'][index]['binary64_midpoint_for_BVP_only'])
        check('BVP', 'all fixed frequencies retained', [r['frequency_exact'] for r in record['frequencies']] == bs['frequencies_exact_rational'])
        check('BVP', 'no unfinished frequency', record['current_frequency'] is None)
        for row in record['frequencies']:
            analytic = complex(*row['analytic_response']); actual = complex(*row['physical_bvp_response'])
            error = abs(actual-analytic)/(1+abs(analytic))
            check('BVP', 'saved response error arithmetic', error == row['scaled_response_error'])
            gate = row['status'] == 0 and error <= bs['maximum_scaled_response_error']
            check('BVP', 'prescribed numerical gate', row['passed'] is gate)
            check('BVP', 'fixed node limit', bs['initial_nodes_per_piece'] <= row['nodes'] <= bs['maximum_nodes'])
            check('BVP', 'failure message retained', row['failure'] is None if gate else isinstance(row['failure'],str) and bool(row['failure']))
            bvp_reports.append(dict(root_index=index, frequency_exact=row['frequency_exact'], status=row['status'], nodes=row['nodes'],
                scaled_response_error=error, recorded_boundary_residual=row['boundary_residual'], passed=gate, message=row['message'], failure=row['failure']))
        check('BVP', 'per-branch aggregate', record['all_pass'] is all(row['passed'] for row in record['frequencies']))
    gates = dict(three_isolated_roots_and_dc=all(r['certified'] and r['dc_gate'] for r in result['roots']),
        both_outer_full_RHP_certificates=all(c['certified'] for c in result['outer_certificates']),
        middle_positive_real_root=middle['certified_positive_real_root'], all_fixed_physical_response_bvps=all(r['passed'] for r in bvp_reports))
    check('aggregate', 'gate map', result['gates'] == gates)
    check('aggregate', 'overall gate', result['all_gates_pass'] is all(gates.values()))
    check('aggregate', 'completed with retained failure', result['complete'] is True and result['exception'] is None and result['current_phase'] == 'complete')
    check('aggregate', 'no omitted prescribed work', result['not_attempted_root_indices'] == result['not_attempted_BVP_root_indices'] == [])
    check('aggregate', 'clock finite positive', result['cpu_seconds'] > 0 and result['wall_seconds'] > 0)
    for name, identity in EXPECTED.items():
        check('identity_after', name, sha(home/name) == identity)
    return dict(schema='hcsn-saved-spectrum-independent-recount-v1', input_sha256=EXPECTED,
        check_counts=dict(counts), total_checks=sum(counts.values()), all_recount_checks_passed=True,
        roots=root_reports, outer_certificates=certificate_reports, middle=middle, bvp=bvp_reports,
        bvp_pass_count=sum(r['passed'] for r in bvp_reports), bvp_total_count=len(bvp_reports),
        independently_recounted_scientific_gates=gates, scientific_all_gates_pass=all(gates.values()),
        original_scientific_clock={'cpu_seconds':result['cpu_seconds'],'wall_seconds':result['wall_seconds']},
        original_libraries=result['libraries'],
        limitations=[
            'Saved rational interval endpoints are trusted under the separately reviewed producer/outward-rounding contract; transcendental intervals are not re-evaluated.',
            'The recount verifies signed root-bisection logs, exact dyadic coverage, conservative algebraic inequalities and saved complex-response error arithmetic only.',
            'Raw binary interval endpoints and collocation states were not stored; original endpoint rounding and BVP boundary residuals cannot be independently reconstructed from RESULTS.json alone.',
            'The conservative tail recount uses the saved hitting bound and elementary coth/score inequalities; no new spectral parameter or model evaluation occurs.',
            'Passing the recount means faithful evidence/aggregation, not that the scientific all-gates criterion passed.',
            'Spectrum conclusions concern the fixed normalized linear characteristic problem; no nonlinear attraction or audio/training claim follows.',
        ])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('Retain the first independent recount; use a new output name.')
    cpu, wall = time.process_time(), time.perf_counter()
    output = recount(args.directory)
    output['recount_source_sha256'] = sha(Path(__file__))
    output['recount_clock'] = {'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}
    with args.output.open('x') as handle:
        json.dump(output,handle,indent=2,allow_nan=False); handle.write('\n')
    print(json.dumps({'all_recount_checks_passed':True,'scientific_all_gates_pass':output['scientific_all_gates_pass'],
                      'checks':output['total_checks'],'bvp_pass_count':output['bvp_pass_count'],'output_sha256':sha(args.output)}))


if __name__ == '__main__':
    main()
