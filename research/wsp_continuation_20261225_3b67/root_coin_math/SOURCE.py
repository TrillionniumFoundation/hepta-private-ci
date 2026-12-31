#!/usr/bin/env python3
"""Exact root-coin qualification of an already evaluated, source-bound policy.

No LP, DP, neural forward, training, dependency installation, or new random draws.
The two conditional laws are recovered algebraically from archived PMFs.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile
from fractions import Fraction as F

Z, O = F(0), F(1)
TAIL, GAMMA, PRICE = F(1, 20), F(1, 4), F(1, 100)
EXACT = {}
COUNTS = dict(LP=0, DP=0, neural_forward=0, gradient=0, random_draw=0,
              decoded_PMFS=0, exact_metric_evaluations=0, candidate_probability_rows=0,
              float_grid_probability_rows=0, one_dimensional_CVaR_segments=0)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_pin(path, expected):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), 'regular source-bound file')
    need(path.stat().st_size <= 4 * 1024**2, 'input extent')
    raw = path.read_bytes()
    need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'input pin: '+path.name)
    return raw


def fbytes(q):
    need(type(q) is F, 'Fraction required')
    need(max(abs(q.numerator).bit_length(), q.denominator.bit_length()) <= 65536, 'rational extent')
    a, b = abs(q.numerator), q.denominator
    x = a.to_bytes(max(1, (a.bit_length()+7)//8), 'big')
    y = b.to_bytes(max(1, (b.bit_length()+7)//8), 'big')
    return struct.pack('>BII', int(q < 0), len(x), len(y))+x+y


def rec(q):
    raw = fbytes(q)
    sha = hashlib.sha256(raw).hexdigest()
    EXACT[sha] = dict(negative=q < 0, numerator_hex=hex(abs(q.numerator))[2:],
                      denominator_hex=hex(q.denominator)[2:])
    lo = q.numerator*(1 << 64)//q.denominator
    hi = -((-q.numerator*(1 << 64))//q.denominator)
    return dict(display=float(q), Q64=[lo, hi], sha256=sha)


def read_fraction(raw, offset):
    need(offset+9 <= len(raw), 'fraction header')
    sign, n, d = struct.unpack_from('>BII', raw, offset)
    offset += 9
    need(sign in (0, 1) and 1 <= n <= 8192 and 1 <= d <= 8192, 'fraction widths')
    need(offset+n+d <= len(raw), 'fraction extent')
    left, right = raw[offset:offset+n], raw[offset+n:offset+n+d]
    need((n == 1 or left[0] != 0) and right[0] != 0, 'canonical integer')
    a, b = int.from_bytes(left, 'big'), int.from_bytes(right, 'big')
    need(math.gcd(a, b) == 1 and not (a == 0 and sign), 'canonical fraction')
    return F(-a if sign else a, b), offset+n+d


def read_atoms(raw, count, offset, denominator):
    result, previous = {}, None
    for _ in range(count):
        reward, offset = read_fraction(raw, offset)
        need(offset+5 <= len(raw), 'atom header')
        calls, size = struct.unpack_from('<BI', raw, offset)
        offset += 5
        need(1 <= calls <= 7 and 1 <= size <= 8192 and offset+size <= len(raw), 'atom extent')
        body = raw[offset:offset+size]
        offset += size
        need(body[0] != 0, 'canonical atom mass')
        numerator = int.from_bytes(body, 'big')
        need(0 < numerator <= denominator, 'atom mass')
        key = reward, calls
        need(previous is None or previous < key, 'strict atom ordering')
        result[key], previous = F(numerator, denominator), key
    need(offset == len(raw), 'trailing PMF bytes')
    return result


def read_old(raw):
    need(len(raw) >= 16, 'old PMF header')
    magic, count, size = struct.unpack_from('<8sII', raw)
    need(magic in (b'HPTSPM1\0', b'HPTGPM1\0') and 1 <= count <= 108, 'old codec')
    need(1 <= size <= 8192 and 16+size <= len(raw) and raw[16] != 0, 'old denominator')
    result = read_atoms(raw, count, 16+size, int.from_bytes(raw[16:16+size], 'big'))
    need(sum(result.values(), Z) == 1, 'old PMF mass one')
    COUNTS['decoded_PMFS'] += 1
    return result


def read_new(directory, spec):
    result, count_seen, denominator_seen = {}, None, None
    need(len(spec['parts']) == 4, 'exact four-part PMF')
    for part, entry in enumerate(spec['parts']):
        raw = read_pin(directory/entry['file'], entry)
        need(len(raw) >= 24, 'new PMF header')
        magic, first, count, subset, size = struct.unpack_from('<8sIIII', raw)
        need(magic == b'HPTLPM1\0' and first == 300*part and 1 <= count <= 1188, 'new codec')
        need(subset == max(0, min(300, count-first)), 'new part extent')
        need(1 <= size <= 8192 and 24+size <= len(raw) and raw[24] != 0, 'new denominator')
        den = int.from_bytes(raw[24:24+size], 'big')
        if count_seen is None:
            count_seen, denominator_seen = count, den
        need(count == count_seen and den == denominator_seen, 'consistent parts')
        rows = read_atoms(raw, subset, 24+size, den)
        need(not (result.keys() & rows.keys()), 'disjoint parts')
        result.update(rows)
    need(len(result) == spec['atoms'] == count_seen and sum(result.values(), Z) == 1, 'new PMF mass one')
    need(denominator_seen.bit_length() == spec['denominator_bits'], 'new denominator identity')
    common = denominator_seen
    for q in result.values():
        common = math.gcd(common, q.numerator*(denominator_seen//q.denominator))
    need(common == 1, 'canonical common denominator')
    COUNTS['decoded_PMFS'] += 1
    return result


def metrics(pmf):
    need(all(p > 0 for p in pmf.values()) and sum(pmf.values(), Z) == 1, 'valid distribution')
    mean = sum((r*p for (r, _), p in pmf.items()), Z)
    calls = sum((n*p for (_, n), p in pmf.items()), Z)
    rest, total = TAIL, Z
    for (reward, _), p in sorted(pmf.items()):
        used = min(rest, p)
        total -= reward*used
        rest -= used
        if not rest:
            break
    need(rest == 0, 'complete worst tail')
    cvar = total/TAIL
    COUNTS['exact_metric_evaluations'] += 1
    return dict(mean=mean, calls=calls, CVaR=cvar, J=mean-GAMMA*cvar-PRICE*calls)


def mrec(values):
    return {name: rec(q) for name, q in values.items()}


def bind_metrics(values, expected):
    for name, q in values.items():
        need(rec(q) == expected[name], 'archived exact metric identity: '+name)


def mixture(stop, continuing, q):
    need(0 <= q <= 1, 'coin domain')
    answer = {k: (1-q)*stop.get(k, Z)+q*continuing.get(k, Z) for k in stop.keys() | continuing.keys()}
    need(all(v >= 0 for v in answer.values()), 'nonnegative mixture')
    return {k: v for k, v in answer.items() if v}


def recover_branch(selected, stop, probability):
    result = {k: (selected.get(k, Z)-(1-probability)*stop.get(k, Z))/probability
              for k in selected.keys() | stop.keys()}
    need(all(v >= 0 for v in result.values()) and sum(result.values(), Z) == 1, 'conditional branch mass')
    result = {k: v for k, v in result.items() if v}
    need(mixture(stop, result, probability) == selected, 'exact conditional reconstruction')
    return result


def hinge(pmf, eta):
    return sum((max(-r-eta, Z)*p for (r, _), p in pmf.items()), Z)


def quantile_mass(pmf, eta, inclusive):
    return sum((p for (r, _), p in pmf.items() if (-r >= eta if inclusive else -r > eta)), Z)


def quantile_valid(pmf, eta):
    return quantile_mass(pmf, eta, False) <= TAIL <= quantile_mass(pmf, eta, True)


def risk_geometry(stop, continuing, cap):
    """Exact piecewise-affine CVaR and its feasible interval union on [0,1]."""
    etas = sorted({-r for r, _ in stop.keys() | continuing.keys()})
    need(len(etas) <= 216, 'finite archived support')
    cuts = {Z, O}
    for eta in etas:
        for inclusive in (False, True):
            a = quantile_mass(stop, eta, inclusive)
            b = quantile_mass(continuing, eta, inclusive)-a
            if b:
                q = (TAIL-a)/b
                if 0 < q < 1:
                    cuts.add(q)
    cuts, segments, intervals = sorted(cuts), [], []
    for left, right in zip(cuts[:-1], cuts[1:]):
        mid = (left+right)/2
        middle = mixture(stop, continuing, mid)
        valid = [eta for eta in etas if quantile_valid(middle, eta)]
        need(bool(valid), 'attained finite quantile')
        eta = valid[0]
        intercept = eta+hinge(stop, eta)/TAIL
        slope = (hinge(continuing, eta)-hinge(stop, eta))/TAIL
        # Endpoint checks also certify continuity across changing quantiles.
        for q in (left, mid, right):
            need(metrics(mixture(stop, continuing, q))['CVaR'] == intercept+slope*q,
                 'piecewise CVaR identity')
        feasible_left, feasible_right = left, right
        if slope > 0:
            feasible_right = min(right, (cap-intercept)/slope)
        elif slope < 0:
            feasible_left = max(left, (cap-intercept)/slope)
        elif intercept > cap:
            feasible_left, feasible_right = O, Z
        if feasible_left <= feasible_right:
            intervals.append([feasible_left, feasible_right])
        segments.append(dict(left=rec(left), right=rec(right), eta=rec(eta),
                             intercept=rec(intercept), slope=rec(slope), nondecreasing=slope >= 0))
    merged = []
    for left, right in intervals:
        if merged and left <= merged[-1][1]:
            merged[-1][1] = max(right, merged[-1][1])
        else:
            merged.append([left, right])
    COUNTS['one_dimensional_CVaR_segments'] += len(segments)
    return dict(segments=segments, nondecreasing_on_unit_interval=all(s['nondecreasing'] for s in segments),
                exact_risk_feasible_intervals=[[rec(a), rec(b)] for a, b in merged]), merged


def ieee_probability(q, bits):
    """Correct round-to-nearest-even and floor, with no binary64 double rounding."""
    precision = {32: 24, 64: 53}[bits]
    need(0 < q < 1, 'normal probability')
    exponent = q.numerator.bit_length()-q.denominator.bit_length()
    power = F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)
    if q < power:
        exponent -= 1
    unit_exponent = exponent-precision+1
    unit = F(1 << unit_exponent) if unit_exponent >= 0 else F(1, 1 << -unit_exponent)
    scaled = q/unit
    floor = scaled.numerator//scaled.denominator
    remainder = scaled-floor
    nearest = floor+int(remainder > F(1, 2) or (remainder == F(1, 2) and floor % 2))
    answer = {'nearest_even': nearest*unit, 'down': floor*unit}
    fmt = '<f' if bits == 32 else '<d'
    for value in answer.values():
        need(F.from_float(struct.unpack(fmt, struct.pack(fmt, float(value)))[0]) == value,
             'exact IEEE encoding of derived probability')
    return answer


def q64(record, endpoint):
    return F(record['Q64'][endpoint], 1 << 64)


def certified_gate(values, parent):
    # A conservative mean upper endpoint suffices; it is not relabeled as exact mean.
    checks = dict(mean_not_lower=values['mean'] >= q64(parent['mean'], 1),
                  CVaR_not_higher=values['CVaR'] <= q64(parent['CVaR'], 0),
                  calls_not_higher=values['calls'] <= q64(parent['calls'], 0),
                  J_strictly_higher=values['J'] > q64(parent['J'], 1))
    return dict(**checks, all_three=all(checks[k] for k in ('mean_not_lower', 'CVaR_not_higher', 'calls_not_higher')),
                quality_gate=all(checks.values()), mean_reference='inherited outward Q64 upper bound')


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    need(len(raw) <= 4*1024**2, 'artifact extent')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=path.name, **pin(raw))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--baseline-archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started, started_cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('fixed 45-second boundary')))
    signal.alarm(45)
    os.umask(0o077)
    protocol_raw = args.protocol.read_bytes()
    need(len(protocol_raw) <= 65536, 'protocol extent')
    protocol = json.loads(protocol_raw)
    need(protocol['schema'] == 'hepta-root-coin-qualification-protocol-v1', 'protocol schema')
    need(pin(Path(__file__).read_bytes()) == protocol['source'], 'frozen source')
    result = json.loads(read_pin(args.input_dir/'RESULT.json', protocol['inputs']['RESULT.json']))
    policy = json.loads(read_pin(args.input_dir/'POLICY.private.json', protocol['inputs']['POLICY.private.json']))
    need(result['completed'] and result['all_three_budgets_exactly_checked'] and policy['completed'], 'complete original evaluation')
    need(policy['eta'] == '1' and not policy['parameter159_realizability_claim'], 'original policy scope')
    rows = policy['rows']
    need(len(rows) == 396 and len(rows[0]) == 2 and all(len(row) == 1 for row in rows[1:]), 'only root randomized')
    need([a for a, _ in rows[0]] == [1, 4], 'WAIT/SUBMIT_0 root')
    pstar, stop_probability = (F(v) for _, v in rows[0])
    need(0 < pstar < 1 and pstar+stop_probability == 1, 'nondegenerate root coin')
    need(all(F(row[0][1]) == 1 for row in rows[1:]), 'deterministic continuation')
    # Freeze the integer decision before decoding either conditional law.
    k32 = (pstar.numerator*(1 << 32))//pstar.denominator
    need(0 < k32 < (1 << 32)-1, 'u32 threshold has two neighboring legal values')
    raw = read_pin(args.baseline_archive, protocol['baseline_archive'])
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == 4 and set(names) == set(protocol['baseline_files']), 'frozen baseline archive')
        baseline = {name: archive.read(name) for name in names}
    for name, body in baseline.items():
        need(pin(body) == protocol['baseline_files'][name], 'baseline member: '+name)
    candidate = json.loads(baseline['CANDIDATE.private.json'])
    need(candidate['completed'], 'support-safe completion')
    old_policy = candidate['policies']['support_safe']
    old_actions = bytes.fromhex(old_policy['hex'])
    need(len(old_actions) == 396 and old_actions[0] == 4 and pin(old_actions) == {k: old_policy[k] for k in ('bytes', 'sha256')}, 'support-safe immediate SUBMIT_0')
    laws = {}
    for label, name in [('primary', 'PMF_learned_exact_support_safe.private.bin'),
                        ('secondary', 'PMF_archived_independent_support_safe.private.bin')]:
        selected = read_new(args.input_dir, result[label+'_PMF'])
        stop = read_old(baseline[name])
        need(set(stop) == {(F(-1), 1), (F(1), 1)}, 'immediate terminal reference support')
        continuing = recover_branch(selected, stop, pstar)
        selected_metrics, stop_metrics, branch_metrics = metrics(selected), metrics(stop), metrics(continuing)
        bind_metrics(selected_metrics, result[label+'_metrics'])
        old_records = result[label+'_baselines']
        if label == 'primary':
            old_records = {name: entry['metrics'] for name, entry in old_records.items()}
        bind_metrics(stop_metrics, old_records['support_safe'])
        parent = old_records['e6']
        need(parent['CVaR']['Q64'][0] == parent['CVaR']['Q64'][1], 'exact Q64 risk budget')
        need(parent['calls']['Q64'][0] == parent['calls']['Q64'][1], 'exact Q64 call budget')
        cap = q64(parent['CVaR'], 0)
        need(cap == F(protocol['baseline_CVaR']), 'frozen risk budget')
        need(selected_metrics['CVaR'] <= cap, 'saved policy respects own-law budget')
        if label == 'primary':
            need(selected_metrics['CVaR'] == cap, 'primary active risk boundary')
        # Both endpoint checks extend mean/calls protection to the entire mixture ray.
        endpoint_budgets = dict(mean_all_q=all(v['mean'] >= q64(parent['mean'], 1) for v in (stop_metrics, branch_metrics)),
                                calls_all_q=all(v['calls'] <= q64(parent['calls'], 0) for v in (stop_metrics, branch_metrics)))
        need(all(endpoint_budgets.values()), 'endpoint linear budgets across unit interval')
        geometry, feasible = risk_geometry(stop, continuing, cap)
        need(quantile_valid(stop, O) and quantile_valid(selected, O), 'eta=1 valid along selected segment')
        risk_slope = (hinge(continuing, O)-hinge(stop, O))/TAIL
        mean_slope = branch_metrics['mean']-stop_metrics['mean']
        calls_slope = branch_metrics['calls']-stop_metrics['calls']
        j_slope = mean_slope-GAMMA*risk_slope-PRICE*calls_slope
        need(stop_metrics['J']+pstar*j_slope == selected_metrics['J'], 'affine J on selected segment')
        need(risk_slope > 0 and stop_metrics['CVaR']+pstar*risk_slope == selected_metrics['CVaR'],
             'positive risk slope reproduces own-law selected CVaR')
        laws[label] = dict(stop=stop, continuing=continuing, selected=selected, parent=parent, cap=cap,
                          stop_metrics=stop_metrics, selected_metrics=selected_metrics,
                          geometry=geometry, feasible=feasible, j_slope=j_slope, risk_slope=risk_slope,
                          report=dict(stop_metrics=mrec(stop_metrics), conditional_WAIT_metrics=mrec(branch_metrics),
                                      conditional_WAIT_calls_support=sorted({n for _, n in continuing}),
                                      conditional_WAIT_atoms=len(continuing), endpoint_budget_checks=endpoint_budgets,
                                      risk_geometry=geometry, mean_slope=rec(mean_slope), calls_slope=rec(calls_slope),
                                      selected_risk_slack=rec(cap-selected_metrics['CVaR']),
                                      risk_slope_on_selected_segment=rec(risk_slope), J_slope_on_selected_segment=rec(j_slope)))
    probabilities = [('exact', pstar)]
    float_probabilities = []
    for bits in (32, 64):
        for rounding, q in ieee_probability(pstar, bits).items():
            label = 'F'+str(bits)+'_'+rounding
            probabilities.append((label, q))
            float_probabilities.append((label, q))
    for bits in (24, 32, 53, 64):
        k = (pstar.numerator*(1 << bits))//pstar.denominator
        probabilities.append(('U'+str(bits)+'_floor_threshold', F(k, 1 << bits)))
    need(len(probabilities) == 9, 'fixed nine candidate probabilities')
    global_upper = q64(result['optimization_bounds']['upper'], 1)

    def assess(q):
        rows = {}
        for label, law in laws.items():
            value = metrics(mixture(law['stop'], law['continuing'], q))
            entry = dict(metrics=mrec(value), gate_vs_e6=certified_gate(value, law['parent']),
                         CVaR_excess=rec(value['CVaR']-law['cap']),
                         delta_J_vs_selected=rec(value['J']-law['selected_metrics']['J']),
                         delta_J_vs_support_safe=rec(value['J']-law['stop_metrics']['J']))
            if label == 'primary':
                need(value['J'] <= global_upper or not entry['gate_vs_e6']['all_three'], 'inherited global upper applicability')
                entry['source_global_upper_minus_J'] = rec(global_upper-value['J'])
            rows[label] = entry
        return rows

    assessed = []
    for name, q in probabilities:
        assessed.append(dict(name=name, probability=rec(q), probability_minus_exact=rec(q-pstar), laws=assess(q)))
        COUNTS['candidate_probability_rows'] += 1
    grid_rows = []
    for name, q in float_probabilities:
        for bits in (24, 32, 53, 64):
            scale = 1 << bits
            # For an exactly uniform draw j in {0,...,M-1}, j/M < q accepts ceil(M*q) values.
            threshold = -((-q.numerator*scale)//q.denominator)
            actual = F(threshold, scale)
            grid_rows.append(dict(float_parameter=name, draw_bits=bits, accepted_draws=threshold,
                                  actual_probability=rec(actual), actual_minus_parameter=rec(actual-q),
                                  actual_minus_exact=rec(actual-pstar), laws=assess(actual)))
            COUNTS['float_grid_probability_rows'] += 1
    boundary = {}
    for label, law in laws.items():
        safe = []
        for left, right in law['feasible']:
            lo = -((-left.numerator*(1 << 32))//left.denominator)
            hi = right.numerator*(1 << 32)//right.denominator
            if lo <= hi:
                safe.append([max(0, lo), min((1 << 32)-1, hi)])
        boundary[label] = dict(risk_feasible_u32_threshold_intervals=safe,
                               native_K_in_safe_interval=any(a <= k32 <= b for a, b in safe),
                               native_K_plus_one_in_safe_interval=any(a <= k32+1 <= b for a, b in safe))
    output = dict(schema='hepta-root-coin-qualification-result-v1', completed=True,
                  protocol=pin(protocol_raw), source=protocol['source'], inputs=protocol['inputs'],
                  baseline_archive=protocol['baseline_archive'], environment=dict(python=sys.version, affinity=sorted(os.sched_getaffinity(0))),
                  source_probability=rec(pstar), only_random_node=0, root_actions=dict(WAIT=1, SUBMIT_0=4),
                  native_K32=k32, native_probability=rec(F(k32, 1 << 32)),
                  native_comparator='u32 draw < u32 K; WAIT iff true, otherwise SUBMIT_0',
                  native_uniformity='caller obligation; no RNG tested or sampled here',
                  native_boundary=boundary, native_K_assessment=assess(F(k32, 1 << 32)),
                  native_K_plus_one_assessment=assess(F(k32+1, 1 << 32)),
                  laws={label: law['report'] for label, law in laws.items()},
                  nine_probabilities=assessed, float_threshold_grid_assessments=grid_rows,
                  source_global_upper_Q64_outward=rec(global_upper),
                  parameter159_realizability_claim=False, existing_deterministic_argmax_cannot_express_root_coin=True,
                  independent_random_control_parameter=True, secondary_reselection=False,
                  secondary_is_diagnostic_only=True, population_quality_claim=False,
                  native_execution_qualified=False, original_weights_modified=False,
                  counts=COUNTS, CPU_seconds=time.process_time()-started_cpu,
                  wall_seconds=time.monotonic()-started, max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_new(args.output/'PROTOCOL.json', protocol)
    result_pin = write_new(args.output/'RESULT.json', output)
    exact_pin = write_new(args.output/'FRACTIONS.private.json', dict(schema='hepta-exact-fraction-by-sha-v1', fractions=EXACT))
    summary = dict(completed=True, native_K32=k32, native_probability=float(F(k32, 1 << 32)),
                   primary_pass=output['native_K_assessment']['primary']['gate_vs_e6']['quality_gate'],
                   secondary_pass=output['native_K_assessment']['secondary']['gate_vs_e6']['quality_gate'],
                   native_boundary=boundary, result=result_pin, exact_fractions=exact_pin,
                   counts=COUNTS, CPU_seconds=time.process_time()-started_cpu, wall_seconds=time.monotonic()-started,
                   max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write_new(args.output/'SUMMARY.json', summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    main()
