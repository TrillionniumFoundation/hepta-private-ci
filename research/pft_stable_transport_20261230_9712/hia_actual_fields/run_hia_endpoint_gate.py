"""Connect exact anchored endpoint intervals to the native HIA scalar gate.

No refitting, model forward, native-model rounding proof, or production write.
"""
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import struct
import time

LIBRARY_SHA = 'fee3ba8cd9c5ed2406b0f09cb22bd306fa4c95eae1984760c91d27cea4b9eb6e'
INPUT_SHA = 'e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592'
OLD_AUDIT_SHA = '3fcbffbe37be4379905030179462de99df5fe34b8354cd16e9572ae73609ceb3'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rational(value):
    if int(value['denominator']) <= 0:
        raise ValueError('Invalid rational denominator')
    return Fraction(int(value['numerator']), int(value['denominator']))


def outward(value, upper=False):
    approximate = float(value)
    if not math.isfinite(approximate):
        raise OverflowError('Nonfinite binary64 conversion')
    while (Fraction.from_float(approximate) < value if upper else Fraction.from_float(approximate) > value):
        approximate = math.nextafter(approximate, math.inf if upper else -math.inf)
    if not math.isfinite(approximate):
        raise OverflowError('Nonfinite outward endpoint')
    return approximate


def word(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


def value(bits):
    return struct.unpack('<d', struct.pack('<Q', bits))[0]


def native_loader(path):
    if sha(path) != LIBRARY_SHA:
        raise ValueError('Native HIA image changed')
    native = ctypes.CDLL(str(Path(path).resolve()))
    for name in ['decline_bound', 'decline_gate']:
        function = getattr(native, name)
        function.argtypes = [ctypes.c_uint64] * 5
        function.restype = ctypes.c_uint64 if name == 'decline_bound' else ctypes.c_uint32

    def invoke(numbers):
        words = [word(n) for n in numbers]
        lower_bits = int(native.decline_bound(*words))
        gate = int(native.decline_gate(*words))
        lower = value(lower_bits)
        if gate != int(math.isfinite(lower) and lower > 0):
            raise ArithmeticError('Native decision disagrees with its bound')
        return lower, gate, {'inputs_u64': [f'{b:016x}' for b in words],
                             'bound_u64': f'{lower_bits:016x}', 'gate': gate}
    return invoke


def controls(invoke):
    results = []
    for numbers, wanted in [([1., 0., 1., 1., 0.], 1), ([1., 0., 4., 1., 0.], 0),
                            ([0., 0., 0., 0., 0.], 0), ([-0., 0., 0., 0., 0.], 0)]:
        lower, gate, bits = invoke(numbers)
        if gate != wanted:
            raise ArithmeticError('Native gate control failed')
        if math.isfinite(lower):
            p, e, lam, radius, n = [Fraction.from_float(x) for x in numbers]
            if Fraction.from_float(lower) > p - e * radius - lam * radius * radius / 2 - n:
                raise ArithmeticError('Control bound is not conservative')
        results.append({'expected_gate': wanted, 'actual': bits, 'passed': True})
    return results


def assess(record, invoke):
    if record['status'] != 'evaluated':
        return {'id': record['id'], 'status': 'unresolved', 'native_gate_called': False}
    norm2 = rational(record['normalized_physical_squared_norm'])
    radius_hi = rational(record['normalized_physical_radius_interval']['upper'])
    lam = rational(record['lambda_dyadic'])
    penalty = rational(record['physical_ridge_penalty'])
    if norm2 < 0 or radius_hi < 0 or radius_hi * radius_hi < norm2 or lam < 0 or penalty != lam * norm2 / 2:
        raise ArithmeticError('Physical penalty or radius binding failed')
    profiles = {}
    for name in ['original_stored_real_head', 'f64_head_anchor']:
        profile = record['profiles'][name]
        data_lower = rational(profile['data_loss_decrease_interval']['lower'])
        gain_lower = rational(profile['regularized_gain_interval']['lower'])
        if gain_lower != data_lower - penalty:
            raise ArithmeticError('Endpoint data loss and regularized gain disagree')
        if data_lower <= 0:
            profiles[name] = {'status': 'nonpositive_data_lower', 'native_gate_called': False,
                              'accepted': False, 'gain_lower_display': outward(gain_lower)}
            continue
        p, radius, coefficient = outward(data_lower), outward(radius_hi, True), outward(lam, True)
        lower, gate, bits = invoke([p, 0., coefficient, radius, 0.])
        represented = Fraction.from_float(p) - Fraction.from_float(coefficient) * Fraction.from_float(radius) ** 2 / 2
        if represented > gain_lower:
            raise ArithmeticError('Represented HIA inputs exceed endpoint bound')
        if not math.isfinite(lower) or Fraction.from_float(lower) > represented:
            raise ArithmeticError('Native return exceeds represented exact expression')
        if gate and gain_lower <= 0:
            raise ArithmeticError('Native gate accepted an unproved endpoint gain')
        profiles[name] = {'status': 'evaluated', 'native_gate_called': True, 'accepted': bool(gate),
            'native_bound': lower, 'strict_endpoint_gain_lower_display': outward(gain_lower),
            'native_le_represented_le_endpoint_checked_exactly': True,
            'p_downward_conversion_checked': Fraction.from_float(p) <= data_lower,
            'radius_upward_conversion_checked': Fraction.from_float(radius) >= radius_hi,
            'lambda_upward_conversion_checked': Fraction.from_float(coefficient) >= lam, 'native': bits}
    return {'id': record['id'], 'status': 'evaluated', 'profiles': profiles,
            'independent_physical_budget_passed': record['physical_budget_passed']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('witness', 'validator-source', 'validation-protocol', 'library', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--witness-sha256', required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    if sha(args.witness) != args.witness_sha256:
        raise ValueError('Frozen witness bytes changed')
    document = json.loads(args.witness.read_bytes())
    if document['schema'] != 'hepta.gelu.anchored_endpoint_intervals.private.v1':
        raise ValueError('Unexpected endpoint witness schema')
    bindings = [('input_sha256', INPUT_SHA), ('previous_audit_sha256', OLD_AUDIT_SHA),
                ('validation_source_sha256', sha(args.validator_source)),
                ('validation_protocol_sha256', sha(args.validation_protocol))]
    for key, expected in bindings:
        if document[key] != expected:
            raise ValueError('Witness source binding changed: ' + key)
    records = document['records']
    if len(records) != 12 or len({r['id'] for r in records}) != 12:
        raise ValueError('All twelve original configurations are required')
    invoke = native_loader(args.library)
    control_results = controls(invoke)
    output_records = [assess(record, invoke) for record in records]
    result = {'schema': 'hepta.gelu.endpoint_hia_bridge.v1', 'source_sha256': sha(__file__),
              'witness_sha256': sha(args.witness), 'validation_source_sha256': sha(args.validator_source),
              'validation_protocol_sha256': sha(args.validation_protocol), 'library_sha256': sha(args.library),
              'input_sha256': INPUT_SHA, 'candidate_archive_sha256': document['candidate_archive_sha256'],
              'previous_audit_sha256': OLD_AUDIT_SHA, 'previous_strict_step_audit_remains_false': True,
              'all_independent_physical_budget_flags_passed': all(r.get('physical_budget_passed') is True for r in records),
              'controls': control_results, 'records': output_records, 'profiles_per_candidate': 2,
              'all_12_candidates_both_profiles_accepted': all(r['status'] == 'evaluated' and len(r['profiles']) == 2
                  and all(p['accepted'] for p in r['profiles'].values()) for r in output_records),
              'wall_seconds': time.perf_counter() - started, 'cpu_seconds': time.process_time() - cpu,
              'platform': {'system': platform.system(), 'machine': platform.machine(), 'python': platform.python_version()},
              'scope': {'anchored_real_graph_endpoint_gain': True, 'native_hia_scalar_execution': True,
                        'native_model_rounding_gain_proved': False, 'historical_steps_repaired': False,
                        'unseen_quality_proved': False, 'production_adoption': False, 'new_model_forward_calls': 0}}
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({k: result[k] for k in ['all_12_candidates_both_profiles_accepted', 'wall_seconds', 'cpu_seconds']}))


if __name__ == '__main__':
    main()
