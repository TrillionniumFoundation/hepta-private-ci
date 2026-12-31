"""One frozen audit of supplied scalar-scorer factors; never a model edit.

The adapter remains private. Only aggregate geometry and provenance are written.
No model, hidden feature, optimizer, network, device or candidate writer is used.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import struct
import time

ADAPTER_SHA = '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
EXPECTED = {
    'model.act_head.2.A': ([1, 64], [0, 256]),
    'model.act_head.2.B': ([2, 1], [256, 264]),
    'model.scorer.1.A': ([2, 768], [264, 6408]),
    'model.scorer.1.B': ([4, 2], [6408, 6440]),
    'model.scorer.3.A': ([1, 768], [6440, 9512]),
    'model.scorer.3.B': ([1, 1], [9512, 9516]),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    return sha(raw)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def ratio(value):
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def words(raw):
    return [x[0] for x in struct.iter_unpack('<f', raw)]


def parse(raw):
    if len(raw) != 9988 or sha(raw) != ADAPTER_SHA:
        raise ValueError('PRIVATE_INPUT_IDENTITY_CHANGED')
    header_length = struct.unpack('<Q', raw[:8])[0]
    if header_length != 464:
        raise ValueError('HEADER_LENGTH_CHANGED')
    header = json.loads(raw[8:8 + header_length], object_pairs_hook=unique_object)
    if set(header) != set(EXPECTED):
        raise ValueError('TENSOR_KEY_SET_CHANGED')
    payload = raw[8 + header_length:]
    if len(payload) != 9516:
        raise ValueError('PAYLOAD_LENGTH_CHANGED')
    tensors = {}
    for key, (shape, offsets) in EXPECTED.items():
        item = header[key]
        if item != {'dtype': 'F32', 'shape': shape, 'data_offsets': offsets}:
            raise ValueError('TENSOR_CONTRACT_CHANGED')
        tensors[key] = payload[offsets[0]:offsets[1]]
        if len(tensors[key]) != math.prod(shape) * 4:
            raise ValueError('TENSOR_LENGTH_CHANGED')
        if not all(math.isfinite(value) for value in words(tensors[key])):
            raise ValueError('NONFINITE_ADAPTER')
    return tensors


def prepare(args):
    args.output.mkdir(parents=True, exist_ok=True)
    gauge = args.gauge.read_bytes()
    if sha(gauge) != '94196c7fe89df6325cec1b1ea2fbc06981f0bbf4ec8c9ae0d99224fbc1173ec3':
        raise ValueError('REVIEWED_GAUGE_SOURCE_CHANGED')
    record = {
        'schema': 'hepta.laya.actual-scalar-factor-audit.protocol.v1',
        'declared_utc': datetime.now(timezone.utc).isoformat(),
        'adapter_bytes': 9988, 'adapter_sha256': ADAPTER_SHA,
        'driver_source_sha256': sha(Path(__file__).read_bytes()),
        'gauge_source_sha256': sha(gauge),
        'candidate_record_sha256': sha(args.candidate.read_bytes()),
        'factor_keys': ['model.scorer.3.A', 'model.scorer.3.B'],
        'factor_shapes': [[1, 768], [1, 1]], 'source_scale': 1,
        'power_of_two_exponent': -3, 'attempts': 1,
        'selection_basis': 'Historical aggregate norms and source/header inspection; exponent fixed before this audit, no quality search',
        'checks': ['all six F32 tensor identities', '769 finite exact power-of-two rescales',
                   '769 bit roundtrips', '768 exact rational effective products',
                   '768 separately rounded F32 effective products', 'exact tangent metric aggregates'],
        'execution': 'BOUNDED_LOCAL_STDLIB_CPU_PARAMETER_AUDIT',
        'resource_reason': '9988-byte factor audit; substantial model compute remains gated on original resource discovery',
        'training_jobs': 0, 'model_forwards': 0, 'checkpoint_writes': 0,
        'candidate_writes': 0, 'optimizer_state_migrations': 0,
        'quality_evaluation': False, 'hidden_feature_data_available': False,
        'factorized_floating_inference_equivalence': 'UNPROVED',
        'production_eligible': False,
    }
    print(json.dumps({'protocol_sha256': write_new(args.output / 'PROTOCOL.declared.public.json', record)}))


def run(args):
    start, cpu = time.monotonic(), time.process_time()
    protocol_raw = (args.output / 'PROTOCOL.declared.public.json').read_bytes()
    if sha(protocol_raw) != args.protocol_sha256:
        raise ValueError('PROTOCOL_IDENTITY_CHANGED')
    protocol = json.loads(protocol_raw)
    if sha(Path(__file__).read_bytes()) != protocol['driver_source_sha256']:
        raise ValueError('AUDITOR_SOURCE_CHANGED')
    if sha(args.gauge.read_bytes()) != protocol['gauge_source_sha256']:
        raise ValueError('GAUGE_SOURCE_CHANGED')
    candidate_raw = args.candidate.read_bytes()
    if sha(candidate_raw) != protocol['candidate_record_sha256']:
        raise ValueError('CANDIDATE_IDENTITY_CHANGED')
    candidate = json.loads(candidate_raw)
    if candidate['adapter_sha256'] != ADAPTER_SHA:
        raise ValueError('CANDIDATE_ADAPTER_BINDING_CHANGED')
    events = [{'event': 'audit_dispatch', 'protocol_sha256': args.protocol_sha256}]
    tensors = parse(args.adapter.read_bytes())
    a_raw, b_raw = [tensors[key] for key in protocol['factor_keys']]
    spec = importlib.util.spec_from_file_location('reviewed_scalar_gauge', args.gauge)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    a_new, b_new, certificate = module.audit_scalar_row_gauge(a_raw, b_raw, protocol['power_of_two_exponent'])
    a = [Fraction.from_float(value) for value in words(a_raw)]
    b = Fraction.from_float(words(b_raw)[0])
    aa = [Fraction.from_float(value) for value in words(a_new)]
    bb = Fraction.from_float(words(b_new)[0])
    if b == 0:
        raise ValueError('ZERO_B_HAS_SINGULAR_TANGENT_METRIC')
    mismatches = sum(x * b != y * bb for x, y in zip(a, aa))
    rounded_mismatches = sum(struct.pack('<f', float(x) * float(b)) != struct.pack('<f', float(y) * float(bb))
                             for x, y in zip(a, aa))
    if mismatches or rounded_mismatches or len(a) != 768 or len(aa) != 768:
        raise ValueError('EFFECTIVE_PRODUCT_CHECK_FAILED')
    a2, b2 = sum(value * value for value in a), b * b
    aa2, bb2 = sum(value * value for value in aa), bb * bb
    if aa2 != a2 / 64 or bb2 != b2 * 64:
        raise ValueError('AGGREGATE_GAUGE_CHECK_FAILED')
    before_kappa, after_kappa = 1 + a2 / b2, 1 + aa2 / bb2
    if sha(args.adapter.read_bytes()) != ADAPTER_SHA:
        raise ValueError('SOURCE_ADAPTER_CHANGED_DURING_AUDIT')
    events.append({'event': 'audit_return', 'exact_effective_products_checked': 768,
                   'rounded_effective_products_checked': 768, 'mismatches': 0})
    event_raw = ''.join(json.dumps(item, sort_keys=True) + '\n' for item in events).encode()
    with (args.output / 'EVENTS.public.ndjson').open('xb') as stream:
        stream.write(event_raw)
    report = {
        'schema': 'hepta.laya.actual-scalar-factor-audit.result.v1',
        'status': 'PASSED_PARAMETER_GAUGE_ONLY',
        'protocol_sha256': args.protocol_sha256, 'adapter_sha256': ADAPTER_SHA,
        'driver_source_sha256': protocol['driver_source_sha256'],
        'gauge_source_sha256': protocol['gauge_source_sha256'],
        'events_sha256': sha(event_raw), 'actual_adapter_bytes_read': 9988,
        'all_six_tensors_verified': True, 'actual_factors_audited': 769,
        'power_of_two_exponent': -3, 'exact_product_mismatches': mismatches,
        'rounded_f32_product_mismatches': rounded_mismatches,
        'original_adapter_unchanged': True,
        'exact_geometry': {'A_norm_squared': ratio(a2), 'B_squared': ratio(b2),
                           'effective_row_norm_squared': ratio(a2 * b2),
                           'tangent_condition_before': ratio(before_kappa),
                           'tangent_condition_after': ratio(after_kappa),
                           'factor_frobenius_squared_before': ratio(a2 + b2),
                           'factor_frobenius_squared_after': ratio(aa2 + bb2)},
        'decimal_display_only': {'A_norm': math.sqrt(float(a2)), 'B_abs': math.sqrt(float(b2)),
                                'effective_row_norm': math.sqrt(float(a2 * b2)),
                                'tangent_condition_before': float(before_kappa),
                                'tangent_condition_after': float(after_kappa),
                                'factor_frobenius_squared_before': float(a2 + b2),
                                'factor_frobenius_squared_after': float(aa2 + bb2),
                                'continuous_minimum_frobenius_scale': (float(b2) / float(a2)) ** 0.25,
                                'continuous_minimum_frobenius_squared': 2 * math.sqrt(float(a2 * b2))},
        'pure_in_memory_function_certificate': certificate,
        'metric_scope': 'Unconstrained infinitesimal plain-SGD pullback metric, not actual AdamW trajectory or quality',
        'model_forwards': 0, 'training_jobs': 0, 'optimizer_state_migrations': 0,
        'checkpoint_writes': 0, 'candidate_writes': 0, 'quality_evaluations': 0,
        'factorized_floating_inference_equivalence': 'UNPROVED',
        'production_eligible': False,
        'wall_seconds': time.monotonic() - start, 'cpu_seconds': time.process_time() - cpu,
        'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    print(json.dumps({'result_sha256': write_new(args.output / 'RESULT.public.json', report),
                      'status': report['status'], 'decimal_display_only': report['decimal_display_only'],
                      'wall_seconds': report['wall_seconds'], 'cpu_seconds': report['cpu_seconds']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('mode', choices=('prepare', 'run'))
    parser.add_argument('--adapter', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--gauge', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--protocol-sha256')
    args = parser.parse_args()
    (prepare if args.mode == 'prepare' else run)(args)
