"""One fixed row-support diagnostic; no model, training, or candidate creation."""
from pathlib import Path
from fractions import Fraction as F
from math import isqrt, isfinite
import hashlib
import json
import os
import resource
import struct
import sys
import time
import traceback


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    if len(sys.argv) != 3:
        raise RuntimeError('exact protocol path and SHA arguments required')
    if sys.flags.optimize != 0 or sys.flags.isolated != 1 or sys.flags.no_site != 1:
        raise RuntimeError('isolated no-site unoptimized interpreter required')
    protocol_path = Path(sys.argv[1]).resolve()
    raw = protocol_path.read_bytes()
    assert digest(raw) == sys.argv[2]
    p = json.loads(raw)
    assert p['review_complete'] is True
    assert p['required_interpreter_flags'] == {'isolated': 1, 'no_site': 1, 'optimize': 0}
    out = Path(p['output'])
    out.mkdir(exist_ok=False)
    write_json(out / 'CLAIM.json', {'key': p['key'], 'protocol_sha256': digest(raw)})
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    c0, t0 = time.process_time(), time.monotonic()
    counts = {k: 0 for k in ('F32_words_decoded', 'BA_products', 'coefficient_squares',
                              'global_support_expressions', 'per_layer_support_expressions',
                              'support_expression_products', 'sqrt_envelopes')}
    result = {'schema': 'hepta.laya.row-support-diagnostic-result.v1', 'key': p['key'],
              'protocol_sha256': digest(raw),
              'completed': False, 'new_model_calls': 0, 'new_training': 0, 'new_candidates': 0,
              'new_labels': 0, 'source_profile_changed': False, 'counts': counts,
              'computed_margin_upper_uses_nominal_epsilon_0_and_tau_0': True,
              'epsilon_tau_zero_not_verified': True,
              'anchor_to_ideal_error_upper_bound': None,
              'candidate_native_margin_error_upper_bound': None,
              'global_ACT_norm_basis': 'Source-derived zero-B initialization and four-tensor parent; no new ACT capture.'}
    exit_code = 1
    try:
        data = {}
        for name, item in p['inputs'].items():
            b = Path(item['path']).read_bytes()
            assert len(b) == item['bytes'] and digest(b) == item['sha256'], name
            data[name] = b
        assert digest(Path(__file__).read_bytes()) == p['source_sha256']
        method = Path(p['method']['path']).read_bytes()
        assert len(method) == p['method']['bytes'] and digest(method) == p['method']['sha256']
        previous, review = json.loads(data['previous_result']), json.loads(data['previous_review'])
        assert review['status'] == 'PASS_CONDITIONAL_BOUND_ARITHMETIC_AND_SCOPE_REVIEW'
        assert review['reviewed_result_sha256'] == digest(data['previous_result'])
        assert review['reviewed_script_sha256'] == previous['script_sha256'] == digest(data['previous_script'])
        assert review['reviewed_method_sha256'] == previous['method_sha256'] == digest(data['previous_method'])
        manifest, cpu_inputs = json.loads(data['readout_manifest']), json.loads(data['cpu_inputs'])
        assert previous['input_manifest_sha256']['readout'] == digest(data['readout_manifest'])
        by_name = {x['name']: x for x in manifest['files']}
        for role, field, filename in [('A3', 'parent_A', 'parent-scorer-3.A.bin'),
                                      ('B3', 'parent_B', 'parent-scorer-3.B.bin'),
                                      ('base3', 'parent_base_head', 'parent-scorer-3.base.weight.bin')]:
            for item in (cpu_inputs[field], by_name[filename]):
                assert item['bytes'] == len(data[role]) and item['sha256'] == digest(data[role])
        assert by_name['CPU_INPUTS.json']['sha256'] == digest(data['cpu_inputs'])
        assert previous['support']['scorer1_rows'] == [0, 1, 2, 3]
        assert previous['rows'] == 32 and previous['wrong_rows'] == 31

        def decode(b):
            assert len(b) % 4 == 0
            vals = []
            for (x,) in struct.iter_unpack('<f', b):
                assert isfinite(x)
                vals.append(F.from_float(x))
                counts['F32_words_decoded'] += 1
            return vals

        a, b, base = decode(data['A3']), decode(data['B3']), decode(data['base3'])
        assert len(a) == len(base) == 768 and len(b) == 1
        v, squares = [], []
        for x, y in zip(base, a):
            z = x + b[0] * y
            counts['BA_products'] += 1
            v.append(z)
            squares.append(z*z)
            counts['coefficient_squares'] += 1
        first4_sq = sum(squares[:4], F(0))
        assert first4_sq == F(previous['actual_parent_factor_diagnostics']['ideal_v_first4_norm2_exact'])
        top4 = sorted(range(768), key=lambda i: (-squares[i], i))[:4]
        supports = [('checkpoint_only_top4', top4), ('all768_outer_domain', list(range(768)))]

        def usqrt(x):
            assert x >= 0
            scale = 1 << 60
            top, den = x.numerator * scale * scale, x.denominator
            n = isqrt(top // den)
            if n*n*den < top:
                n += 1
            q = F(n, scale)
            assert q*q >= x
            if n:
                assert F(n-1, scale)**2 < x
            counts['sqrt_envelopes'] += 1
            return q

        budget = previous['nominal_budget']
        r1, r3 = usqrt(F(budget['r1_squared_exact'])), usqrt(F(budget['r3_squared_exact']))
        gsq = F(budget['global_squared_exact'])
        cells = []
        for k in range(256):
            left, right = r3*k/256, r3*(k+1)/256
            if left*left <= gsq:
                cells.append((right, min(r1, usqrt(gsq-left*left))))
        rows = previous['rows_detail']
        assert [r['index'] for r in rows] == list(range(32)) and len(cells) == 256
        dk = [(usqrt(F(r['D_squared_exact'])), usqrt(F(r['K_squared_exact']))) for r in rows]
        arms = []
        for name, indices in supports:
            nsq = sum((squares[i] for i in indices), F(0))
            vn = usqrt(nsq)
            values = []
            for r, (D, K) in zip(rows, dk):
                def gain(first, last):
                    counts['support_expression_products'] += 4
                    return last*D + F(5, 4)*first*K*(vn+last)
                per_layer = gain(r1, r3)
                counts['per_layer_support_expressions'] += 1
                global_upper = max(gain(first, right) for right, first in cells)
                counts['global_support_expressions'] += len(cells)
                assert global_upper <= per_layer
                margin = F(r['saved_anchor_exact_margin'])
                wrong = r['target'] != r['raw_prediction']
                values.append({'index': r['index'], 'original_wrong': wrong,
                               'per_layer_margin_upper_exact': str(margin+per_layer),
                               'global_margin_upper_exact': str(margin+global_upper),
                               'global_margin_upper_decimal': float(margin+global_upper),
                               'per_layer_conditional_exclusion': wrong and margin+per_layer < 0,
                               'global_conditional_exclusion': wrong and margin+global_upper < 0})
            arms.append({'name': name, 'row_indices': indices, 'readout_support_norm2_exact': str(nsq),
                         'readout_support_norm_upper_exact': str(vn),
                         'readout_support_norm_upper_decimal': float(vn),
                         'squared_coupling_ratio_vs_original_first4_exact': str(nsq/first4_sq),
                         'per_layer_excluded_wrong_rows': sum(r['per_layer_conditional_exclusion'] for r in values),
                         'global_excluded_wrong_rows': sum(r['global_conditional_exclusion'] for r in values),
                         'global_inconclusive_wrong_indices': [r['index'] for r in values if r['original_wrong'] and not r['global_conditional_exclusion']],
                         'rows': values})
        assert counts['F32_words_decoded'] == 1537
        assert counts['BA_products'] == counts['coefficient_squares'] == 768
        assert counts['global_support_expressions'] == 16384 and counts['per_layer_support_expressions'] == 64
        assert counts['support_expression_products'] == 65792
        assert counts['sqrt_envelopes'] == p['maximum_sqrt_envelopes'] == 324
        for name, item in p['inputs'].items():
            assert digest(Path(item['path']).read_bytes()) == item['sha256'], name
        assert digest(Path(__file__).read_bytes()) == p['source_sha256']
        assert digest(Path(p['method']['path']).read_bytes()) == p['method']['sha256']
        result.update(completed=True, status='CONDITIONAL_OUTER_BOUNDS_ONLY', arms=arms,
                      original_first4_norm2_exact=str(first4_sq), original_global_excluded_wrong_rows=31,
                      original_first4_result_reused_not_reexecuted=True, all_pins_unchanged=True,
                      sorting_and_Fraction_internal_operations_not_individually_metered=True,
                      no_feasibility_or_native_quality_claim_from_inconclusive_bound=True)
        exit_code = 0
    except BaseException as exc:
        result.update(status='FAILED_PRESERVED', error=traceback.format_exc(), error_type=type(exc).__name__)
    result.update(exit_code=exit_code, own_CPU_seconds=time.process_time()-c0,
                  wall_seconds_before_result_write=time.monotonic()-t0)
    write_json(out / 'RESULT.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'arms'}, sort_keys=True))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
