#!/usr/bin/env python3
"""One bounded, after-only exact necessary hidden-drift calculation."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import struct
import sys
import time
from fractions import Fraction as F


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack_fraction(obj):
    return F(int(obj['numerator']), int(obj['denominator']))


def pack_fraction(value):
    return {'numerator': str(value.numerator),
            'denominator': str(value.denominator), 'display': float(value)}


def f32_integer(word):
    exponent = (word >> 23) & 255
    significand = word & ((1 << 23) - 1)
    if exponent == 255:
        raise ValueError('nonfinite F32')
    if exponent:
        significand = ((1 << 23) | significand) << (exponent - 1)
    return -significand if word >> 31 else significand


def root_interval(q):
    if q < 0:
        raise ValueError('negative square')
    scale = 1 << 80
    n = math.isqrt((q.numerator * scale * scale) // q.denominator)
    lower = F(n, scale)
    upper = lower if lower * lower == q else F(n + 1, scale)
    if not lower * lower <= q <= upper * upper:
        raise AssertionError('root enclosure')
    return lower, upper


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 10, 512 << 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.nice(15)
    started_cpu = time.process_time()
    started_wall = time.monotonic()
    base = Path(__file__).resolve().parent
    protocol_bytes = (base / 'UPSTREAM_DRIFT_FROZEN.json').read_bytes()
    if len(sys.argv) != 2 or digest(protocol_bytes) != sys.argv[1]:
        raise ValueError('frozen protocol pin')
    protocol = json.loads(protocol_bytes)
    if protocol['source_sha256'] != digest(Path(__file__).read_bytes()):
        raise ValueError('source changed')
    raw = {}
    total = 0
    for name, pin in protocol['inputs'].items():
        p = base / name
        if p.is_symlink() or p.stat().st_size != pin['bytes']:
            raise ValueError('input identity')
        value = p.read_bytes()
        if digest(value) != pin['sha256']:
            raise ValueError('input digest')
        raw[name] = value
        total += len(value)
    if total > 200000:
        raise ValueError('read cap')
    previous = json.loads(raw['actual_radius_v1/RESULT.json'])
    rows = json.loads(raw['actual_radius_v1/PER_ROW.json'])['rows']
    if digest(raw['PROTOCOL_FROZEN.json']) != previous['protocol']['sha256']:
        raise ValueError('original protocol mismatch')
    if digest(raw['actual_radius_v1/PER_ROW.json']) != previous['row_witness']['sha256']:
        raise ValueError('original row witness mismatch')
    if previous['status'] != 'COMPLETED' or len(rows) != 40:
        raise ValueError('completed prior result required')
    if [r['ordinal'] for r in rows] != list(range(32, 72)):
        raise ValueError('row order')
    head = raw['inputs/parent_act_head_2.f32le']
    if len(head) != 2048:
        raise ValueError('parent dimensions')
    ints = [f32_integer(w[0]) for w in struct.iter_unpack('<I', head)]
    parent_sq = F(sum(x*x for x in ints), 1 << 298)
    if parent_sq != unpack_fraction(previous['parent_full_2_by_256_norm_squared']):
        raise ValueError('parent norm inconsistent')
    if digest(head) != previous['input_files']['parent_act_head_2.f32le']['sha256']:
        raise ValueError('parent pin inconsistent')
    contrast_sq = F(sum((ints[256+j]-ints[j])**2 for j in range(256)), 1 << 298)
    rho_sq = unpack_fraction(previous['layer_radius_squared'])
    contrast_bounds = root_interval(contrast_sq)
    edit_bounds = root_interval(2*rho_sq)
    denominator_upper = contrast_bounds[1] + edit_bounds[1]
    if denominator_upper <= 0:
        raise ValueError('zero response contrast')
    output_rows = []
    exact_relative = {'64': [], '256': []}
    for row in rows:
        if time.monotonic()-started_wall > 5:
            raise TimeoutError('wall budget')
        margin = abs(unpack_fraction(row['anchor_target_margin']))
        z_sq = unpack_fraction(row['supports']['256']['feature_norm_squared'])
        z_upper = root_interval(z_sq)[1]
        if z_upper <= 0:
            raise ValueError('zero full hidden')
        item = {'ordinal': row['ordinal'], 'captured_target': row['target'], 'supports': {}}
        for support in ('64', '256'):
            prior = row['supports'][support]
            feature_sq = unpack_fraction(prior['feature_norm_squared'])
            improvement_sq = unpack_fraction(prior['maximum_margin_improvement_squared'])
            if improvement_sq != 2*rho_sq*feature_sq:
                raise ValueError('saved radius expression mismatch')
            improvement_upper = root_interval(improvement_sq)[1]
            numerator_lower = max(F(0), margin-improvement_upper)
            absolute_lower = numerator_lower / denominator_upper
            relative_lower = absolute_lower / z_upper
            exact_relative[support].append(relative_lower)
            item['supports'][support] = {
                'necessary_hidden_L2_lower_bound': pack_fraction(absolute_lower),
                'necessary_relative_hidden_L2_lower_bound': pack_fraction(relative_lower),
                'remaining_margin_lower_bound': pack_fraction(numerator_lower),
                'strictly_positive': numerator_lower > 0,
            }
        output_rows.append(item)
    for name, pin in protocol['inputs'].items():
        if digest((base/name).read_bytes()) != pin['sha256']:
            raise ValueError('input changed during analysis')
    out = base / 'actual_upstream_drift_v1'
    out.mkdir(exist_ok=False)
    row_bytes = (json.dumps({'schema':'ACT40.upstream-drift.rows.v1','rows':output_rows},
                           sort_keys=True,indent=2)+'\n').encode()
    result = {
        'schema':'ACT40.upstream-drift.result.v1', 'complete':True,
        'scope':'after-only exact ideal-real necessary drift; fixed bias and original parent head ball',
        'protocol_sha256':digest(protocol_bytes), 'inputs':protocol['inputs'],
        'read_bytes_per_complete_pass':total, 'input_passes':2,
        'contrast_norm_squared':pack_fraction(contrast_sq),
        'contrast_norm_interval':[pack_fraction(v) for v in contrast_bounds],
        'contrast_change_norm_upper':pack_fraction(edit_bounds[1]),
        'rows':40, 'checks':80, 'F32_words_decoded':512,
        'support_summary': {s:{'strictly_positive_rows':sum(v>0 for v in vs),
            'minimum_relative_lower_bound':pack_fraction(min(vs)),
            'maximum_relative_lower_bound':pack_fraction(max(vs))}
            for s,vs in exact_relative.items()},
        'new_model_forward':0,'optimizer':0,'gradient':0,'candidate':0,'GPU':0,
        'joint_upstream_realizability_claimed':False,
        'machine_F32_impossibility_claimed':False,'deployment_or_new_holdout_claimed':False,
        'row_result':{'bytes':len(row_bytes),'sha256':digest(row_bytes)},
        'CPU_before_write':time.process_time()-started_cpu,
        'wall_before_write':time.monotonic()-started_wall,
    }
    result_bytes = (json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    if len(row_bytes)+len(result_bytes) > 512 << 10:
        raise ValueError('output cap')
    for filename, data in [('PER_ROW.json',row_bytes),('RESULT.json',result_bytes)]:
        with (out/filename).open('xb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'complete':True,'result_sha256':digest(result_bytes),
        'result_bytes':len(result_bytes),'CPU_through_fsync':time.process_time()-started_cpu,
        'wall_through_fsync':time.monotonic()-started_wall,
        'support_summary':result['support_summary']},sort_keys=True),flush=True)


if __name__ == '__main__':
    main()
