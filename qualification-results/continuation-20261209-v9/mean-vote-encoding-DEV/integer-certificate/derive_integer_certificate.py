"""Quantize the two retained exact separators by one fixed scale per head."""

from fractions import Fraction
from pathlib import Path
import hashlib
import json
import struct
import time
import zipfile


ROOT = Path(__file__).parent
ARCHIVE_SHA = '2c57819346973f3a925acff16bb90143ce829ca7347f7dc7407dff1446f9088f'
Q = 4096


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


started, cpu = time.monotonic_ns(), time.process_time_ns()
raw = (ROOT / 'ACTUAL-ORIGINALS.zip').read_bytes()
assert hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA
with zipfile.ZipFile(ROOT / 'ACTUAL-ORIGINALS.zip') as archive:
    inputs = json.loads(archive.read('results/q12_mean-AUGMENTED-INPUTS.json'))
    labels = json.loads(archive.read('inputs/TRAIN-LABELS.json'))
    parent = archive.read('inputs/old.hmcell')
    certificates = [json.loads(archive.read('results/q12_mean-bit-' + str(bit) + '-CERTIFICATES.json')) for bit in range(2)]
    prior = json.loads(archive.read('results/RESULT.json'))
keys, rows = inputs['row_ids'], inputs['rows']
assert len(keys) == len(set(keys)) == len(rows) == 274 and set(keys) == set(labels)
assert all(len(row) == 65 and row[-1] == Q for row in rows)
assert len(parent) == 8604 and parent[:8] == b'HMCELL3\0'
assert struct.unpack('<HHHHII', parent[8:24]) == (1, 64, 64, 2, Q, 4290)
parameters = list(struct.unpack('<4290h', parent[24:]))
assert parameters[:4160] == [Q if row == column else 0 for row in range(65) for column in range(64)]
heads = []
for bit, certificate in enumerate(certificates):
    assert certificate['conclusion'] == 'real-affine-separable' and certificate['primal']['verified']
    theta = [Fraction(int(a), int(b)) for a, b in certificate['primal']['weights']]
    assert len(theta) == 65
    signed = [[(1 if labels[key]['label'] & (1 << bit) else -1) * value for value in row]
              for key, row in zip(keys, rows, strict=True)]
    margins = [sum(coefficient * value for coefficient, value in zip(theta, row, strict=True)) for row in signed]
    assert margins == [Fraction(int(a), int(b)) for a, b in certificate['primal']['complete_signed_margins']]
    minimum = min(margins)
    assert minimum > 0
    scale = int(Fraction(32767) // max(abs(value) for value in theta))
    assert scale >= 1
    integers = [round(scale * value) for value in theta]
    assert all(-32767 <= value <= 32767 for value in integers)
    rounding = [abs(Fraction(value) - scale * coefficient) for value, coefficient in zip(integers, theta, strict=True)]
    assert max(rounding) <= Fraction(1, 2)
    bound = max(Fraction(sum(abs(value) for value in row), 2) for row in signed)
    actual = [sum(weight * value for weight, value in zip(integers, row, strict=True)) for row in signed]
    guarantee = scale * minimum - bound
    assert all(Fraction(value) >= scale * original - bound for value, original in zip(actual, margins, strict=True))
    for index, value in enumerate(integers):
        parameters[4160 + 2 * index + bit] = value
    heads.append({'bit': bit, 'scale': scale, 'exact_original_minimum_margin': str(minimum),
                  'maximum_original_coefficient': str(max(abs(value) for value in theta)),
                  'maximum_integer_coefficient': max(abs(value) for value in integers),
                  'worst_half_l1_rounding_bound': str(bound),
                  'sufficient_signed_margin_bound': str(guarantee),
                  'sufficient_bound_positive': guarantee > 0,
                  'minimum_actual_integer_margin': min(actual),
                  'all_integer_margins_positive': min(actual) > 0,
                  'coefficients': integers, 'all_integer_margins': actual})
packet = parent[:24] + struct.pack('<4290h', *parameters)
returns = []
for key, row in zip(keys, rows, strict=True):
    hidden = [max(-Q, min(Q, (sum(a * b for a, b in zip(row, parameters[column:4160:64], strict=True)) + Q // 2) // Q))
              for column in range(64)]
    assert hidden == row[:-1]
    logits = [sum(a * b for a, b in zip(hidden + [Q], parameters[4160 + bit::2], strict=True)) for bit in range(2)]
    predicted = sum(int(value >= 0) << bit for bit, value in enumerate(logits))
    returns.append({'row_id': key, 'label': labels[key]['label'], 'code': predicted, 'logits_q24': logits})
out = ROOT / 'integer-certificate-v1'
out.mkdir()
packet_pin = save(out / 'weights.hmcell', packet)
heads_pin = save(out / 'EXACT-HEAD-CERTIFICATES.json', heads)
returns_pin = save(out / 'ALL-INTEGER-RETURNS.json', returns)
result = {'schema': 'hepta.mean-vote-retained-separator-integer-certificate.v1',
          'source_archive_sha256': ARCHIVE_SHA,
          'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'plan_sha256': hashlib.sha256((ROOT / 'INTEGER-CERTIFICATE-PLAN.md').read_bytes()).hexdigest(),
          'new_scale_proposals_per_head': 1, 'new_optimizer_calls': 0, 'new_original_learn_fit_calls': 0,
          'retained_original_lp_calls': prior['constraint_solver_calls'],
          'original_experiment_cpu_ns': prior['parent_cpu_ns_before_report'],
          'original_experiment_wall_ns': prior['whole_wall_ns_before_report'],
          'heads': [{key: value for key, value in head.items() if key not in ['coefficients', 'all_integer_margins']} for head in heads],
          'actual_full_packet_evaluations': len(returns), 'complete_parameters_per_evaluation': len(parameters),
          'identity_hidden_parameters_preserved': 4160,
          'train_errors': sum(row['code'] != row['label'] for row in returns),
          'packet': packet_pin, 'certificates': heads_pin, 'integer_returns': returns_pin,
          'scientific_n': 0, 'held_out_rows_read': 0, 'native_input_qualification': 'pending',
          'formal_adoption': False, 'system_benefit_established': False,
          'wall_ns_before_report': time.monotonic_ns() - started,
          'process_cpu_ns_before_report': time.process_time_ns() - cpu}
save(out / 'RESULT.json', result)
print(json.dumps(result, sort_keys=True))
