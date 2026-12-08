"""Independently reconstruct one already executed four-step fit; no new training task."""
import hashlib
import json
import math
from pathlib import Path
import struct
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'qualification-results/native-v7-normal-v4-public-originals-20261208'
ORIGINAL = BASE / 'originals/normal-v4'


def add(values, start=0.0):
    for value in values:
        start += value
    return start


def bits(value):
    return struct.pack('<d', value)


def sigmoid(value):
    if value >= 0.0:
        return 1.0 / (1.0 + math.exp(-value))
    exponent = math.exp(value)
    return exponent / (1.0 + exponent)


def frames(raw, prefix, count):
    assert raw.startswith(prefix)
    cursor, result = len(prefix), []
    for _ in range(count):
        size = struct.unpack_from('<Q', raw, cursor)[0]
        cursor += 8
        result.append(raw[cursor:cursor + size])
        assert len(result[-1]) == size
        cursor += size
    assert cursor == len(raw)
    return result


def main():
    started = time.perf_counter_ns()
    originals = BASE / 'originals'
    index = json.loads((originals / 'INDEX.json').read_bytes())['files']

    def read(relative):
        raw = (ORIGINAL / relative).read_bytes()
        row = index['normal-v4/' + relative]
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        return raw

    rows = json.loads(read('gradient/ROWS.json'))
    assert len(rows) == 1 and rows[0]['goal_error'] is False
    row = rows[0]
    packed_features = struct.pack('<1024f', *row['features'])
    assert hashlib.sha256(packed_features).hexdigest() == row['feature_f32le_sha256']
    x = [value / 32.0 for value in struct.unpack('<1024f', packed_features)]
    payload = read('gradient/UNADMITTED-READOUT.bin')
    parts = frames(payload, b'hepta.fresh-software-goal-error-readout.f64le.v1', 4)
    assert parts[0] == read('gradient/AUTHORED-ROOT.bin')
    metadata = json.loads(parts[1])
    assert metadata == json.loads(read('gradient/MEASUREMENTS.json'))
    plan, observed = metadata['plan'], metadata['measurements']
    assert plan == {'steps': 4, 'requested_learning_rate': 0.25, 'l2': 0.01, 'maximum_elapsed_micros': 5000000}
    domain = b'hepta.fresh-software-goal-error-parameters.f64le.v1'
    assert parts[2].startswith(domain) and len(parts[2]) == len(domain) + 3073 * 8
    parameters = struct.unpack('<3073d', parts[2][len(domain):])
    assert all(bits(value) == bits(0.0) for value in parameters[:1024])
    assert all(bits(value) == bits(32.0) for value in parameters[1024:2048])
    original_weights, original_bias = parameters[2048:3072], parameters[3072]
    measured_bits = struct.unpack('<16d', parts[3])
    expected_measurements = [plan['requested_learning_rate'], plan['l2'], observed['hessian_upper_bound'],
                             observed['effective_learning_rate'], observed['initial_bce'], observed['final_bce'],
                             observed['maximum_training_probability_change'], *observed['objectives'], *observed['descent_bound_gaps']]
    assert all(bits(left) == bits(right) for left, right in zip(measured_bits, expected_measurements))
    squared_augmented_norm = 1.0 + add(value * value for value in x)
    beta = 0.25 * squared_augmented_norm + plan['l2']
    rate = min(plan['requested_learning_rate'], 1.0 / beta)
    weights, bias = [0.0] * 1024, 0.0

    def loss():
        z = add((weight * value for weight, value in zip(weights, x)), bias)
        bce = max(z, 0.0) + math.log1p(math.exp(-abs(z)))
        objective = bce + 0.5 * plan['l2'] * (bias * bias + add(value * value for value in weights))
        return z, bce, objective

    _, initial_bce, objective = loss()
    objectives, gaps = [objective], []
    for _ in range(4):
        z, _, _ = loss()
        residual = sigmoid(z)
        gradient = [residual * value + plan['l2'] * weight for value, weight in zip(x, weights)]
        bias_gradient = residual + plan['l2'] * bias
        norm_squared = bias_gradient * bias_gradient + add(value * value for value in gradient)
        weights = [weight - rate * value for weight, value in zip(weights, gradient)]
        bias -= rate * bias_gradient
        _, final_bce, objective = loss()
        gaps.append(objectives[-1] - 0.5 * rate * norm_squared - objective)
        objectives.append(objective)
    z, _, _ = loss()
    probability_change = abs(sigmoid(z) - 0.5)
    measured_reconstruction = [beta, rate, initial_bce, final_bce, probability_change, *objectives, *gaps]
    measured_original = [observed['hessian_upper_bound'], observed['effective_learning_rate'], observed['initial_bce'],
                         observed['final_bce'], observed['maximum_training_probability_change'], *observed['objectives'], *observed['descent_bound_gaps']]
    parameter_bit_mismatches = sum(bits(left) != bits(right) for left, right in zip([*weights, bias], [*original_weights, original_bias]))
    measure_bit_mismatches = sum(bits(left) != bits(right) for left, right in zip(measured_reconstruction, measured_original))
    parameter_maximum_error = max(abs(left - right) for left, right in zip([*weights, bias], [*original_weights, original_bias]))
    measurement_maximum_error = max(abs(left - right) for left, right in zip(measured_reconstruction, measured_original))
    assert parameter_maximum_error <= 1e-13 and measurement_maximum_error <= 1e-13
    # From zero, a single y=0 example keeps theta_t = -a_t [x; 1].
    coefficient = -original_bias
    span_residual = max(abs(weight + coefficient * value) for weight, value in zip(original_weights, x))
    command_names = ['CREATE', 'PROGRAM', 'TRAIN', 'COLD', 'NEXT-PROGRAM']
    costs = {name: json.loads(read(name + '-STATUS.json')) for name in command_names}
    for name, status in costs.items():
        assert status['success'] and status['exit_code'] == 0
        raw = read(name + '-RECEIPT.json')
        # V4 archived the SHA in the full original INDEX; its STATUS schema
        # predates V5's additional receipt_sha256 field. read() already checks
        # every whole original against that independently pinned INDEX.
        assert hashlib.sha256(raw).hexdigest() == index['normal-v4/' + name + '-RECEIPT.json']['sha256']
        assert json.loads(read(name + '-STDOUT.bin')) == json.loads(raw)
    result = {'schema': 'hepta.root.independent-original-v4-gradient-reconstruction.v1',
              'original_readout_sha256': hashlib.sha256(payload).hexdigest(),
              'original_feature_f32le_sha256': row['feature_f32le_sha256'],
              'complete_original_parameter_values': 3073, 'learned_parameter_values': 1025,
              'parameter_bit_mismatches': parameter_bit_mismatches, 'measurement_bit_mismatches': measure_bit_mismatches,
              'maximum_parameter_absolute_reconstruction_error': parameter_maximum_error,
              'maximum_measurement_absolute_reconstruction_error': measurement_maximum_error,
              'augmented_feature_norm_squared': squared_augmented_norm, 'hessian_upper_bound': beta,
              'effective_learning_rate': rate, 'objectives': objectives, 'descent_bound_gaps': gaps,
              'final_original_training_probability': sigmoid(z), 'one_row_span_coefficient': coefficient,
              'one_row_span_maximum_fp64_residual': span_residual,
              'single_row_cannot_identify_independent_feature_directions': True,
              'sample_generalization_or_calibration_proved': False,
              'actual_command_wall_ns': {name: row['wall_ns'] for name, row in costs.items()},
              'actual_command_wall_ns_sum': sum(row['wall_ns'] for row in costs.values()),
              'audit_scalar_gradient_reconstruction_steps': 4, 'new_native_training_calls': 0,
              'prior_failed_audit_scalar_gradient_reconstruction_steps': 4,
              'all_observed_audit_scalar_gradient_reconstruction_steps': 8,
              'prior_failed_audit_elapsed_nanos': None,
              'new_candidates_proposed': 0, 'new_model_or_program_calls': 0, 'independent_science_n': 0,
              'audit_elapsed_nanos': time.perf_counter_ns() - started,
              'arithmetic_claim': 'independent scalar FP64 reconstruction and exact original-byte comparisons; no interval certificate',
              'adoption': 'NO_ADOPTION'}
    destination = BASE / 'ROOT-INDEPENDENT-GRADIENT-AND-COST-AUDIT.json'
    with destination.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
