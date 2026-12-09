"""Recompute archived encodings, packet returns and rational certificates."""

from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import random
import struct
import sys
import time
import zipfile


Q = 4096
EXPECTED_PLAN = '3bedfd9004de71dc41b1bf8c78441b5a4aa64c1106fb8e51aa3c9be8a028f7b5'
EXPECTED_EXPERIMENT = 'c3f4a159ff61d9aee9653b5ac56e51966bd12a39bfe4b3d97ac992507df172e6'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def order_for_epoch(labels, epoch):
    pools = defaultdict(list)
    for identifier, row in labels.items():
        pools[(row['label'], row['group'])].append(identifier)
    rng = random.Random(92237 + epoch)
    groups = sorted(pools)
    rng.shuffle(groups)
    for pool in pools.values():
        rng.shuffle(pool)
    result = []
    for position in range(max(map(len, pools.values()))):
        for group in groups:
            if position < len(pools[group]):
                result.append(pools[group][position])
    return result


def packet_output(parameters, vector):
    augmented = vector + [Q]
    hidden = []
    for column in range(64):
        total = sum(augmented[row] * parameters[row * 64 + column] for row in range(65))
        hidden.append(max(-Q, min(Q, (total + Q // 2) // Q)))
    assert hidden == vector
    hidden.append(Q)
    return [sum(hidden[row] * parameters[4160 + row * 2 + bit] for row in range(65))
            for bit in range(2)]


def verify_certificate(rows, certificate):
    conclusion = certificate['conclusion']
    if conclusion == 'real-affine-separable':
        primal = certificate['primal']
        weights = [Fraction(int(n), int(d)) for n, d in primal['weights']]
        assert len(weights) == len(rows[0])
        margins = [sum((weight * value for weight, value in zip(weights, row, strict=True)), Fraction(0))
                   for row in rows]
        assert all(value > 0 for value in margins)
        assert margins == [Fraction(int(n), int(d)) for n, d in primal['complete_signed_margins']]
        return {'conclusion': conclusion, 'exactly_verified': True, 'minimum_margin': str(min(margins))}
    if conclusion == 'real-affine-inseparable':
        dual = certificate['dual']
        indices = dual['indices']
        weights = [Fraction(int(n), int(d)) for n, d in dual['weights']]
        assert len(indices) == len(weights) == len(set(indices))
        assert all(type(index) is int and 0 <= index < len(rows) for index in indices)
        assert all(weight >= 0 for weight in weights) and sum(weights, Fraction(0)) == 1
        for column in range(len(rows[0])):
            assert sum((weight * rows[index][column]
                        for index, weight in zip(indices, weights, strict=True)), Fraction(0)) == 0
        return {'conclusion': conclusion, 'exactly_verified': True, 'support_size': len(indices),
                'strictly_positive_weights': sum(weight > 0 for weight in weights),
                'signed_columns_exactly_zero': len(rows[0])}
    return {'conclusion': conclusion, 'exactly_verified': False, 'proof_status': 'unresolved'}


def main():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    archive_path, expected_archive, destination = sys.argv[1:]
    archive_raw = Path(archive_path).read_bytes()
    assert sha(archive_raw) == expected_archive
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        index = json.loads(archive.read('INDEX.json'))
        assert set(names) == set(index) | {'INDEX.json'}
        bodies = {}
        for name, pin in index.items():
            raw = archive.read(name)
            assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
            bodies[name] = raw

    def read(name):
        return json.loads(bodies[name])

    assert sha(bodies['inputs/PLAN.json']) == EXPECTED_PLAN
    assert bodies['inputs/PLAN.json'] == bodies['results/PLAN.json']
    plan = read('inputs/PLAN.json')
    assert sha(bodies['inputs/experiment.py']) == plan['experiment_sha256'] == EXPECTED_EXPERIMENT
    for name, pin in plan['inputs'].items():
        assert {'bytes': len(bodies['inputs/' + name]), 'sha256': sha(bodies['inputs/' + name])} == pin
    status = read('STATUS-BEFORE-ARCHIVAL.json')
    assert status['complete'] is True and status['failure'] is None and status['returncode'] == 0
    assert bodies['child.stderr'] == b''
    labels, old, identifiers = (read('inputs/' + name) for name in
                              ('TRAIN-LABELS.json', 'TRAIN.json', 'TRAIN-IDENTIFIER-SETS.json'))
    keys = sorted(labels)
    assert len(keys) == 274 and len(old) == 272 and set(labels) == set(identifiers)
    assert all(labels[key] == row for key, row in old.items())
    additions = sorted(set(labels) - set(old))
    assert len(additions) == 2
    observed_vectors = read('results/COMPLETE-INPUT-VECTORS.json')
    assert set(observed_vectors) == set(keys)
    reconstructed = {}
    total_hashes = 0
    for key in keys:
        words = identifiers[key]
        assert words == sorted(set(words))
        hashes = [int.from_bytes(hashlib.sha256(word.encode()).digest()[:8], 'big') for word in words]
        votes = [sum(1 if value & (1 << (63 - bit)) else -1 for value in hashes) for bit in range(64)]
        denominator = max(1, len(words))
        quantized = [round(Fraction(Q * vote, denominator)) for vote in votes]
        row = {'vote_totals': votes, 'identifier_count': len(words), 'positive_denominator': denominator,
               'q12': quantized, 'actual_fit_vector': [value / Q for value in quantized]}
        assert row == observed_vectors[key]
        reconstructed[key] = row
        total_hashes += len(words)
    encoding = read('results/ENCODING-COST.json')
    assert encoding['sha256_identifier_evaluations'] == total_hashes
    assert encoding['empty_identifier_sets'] == sum(not value for value in identifiers.values())
    orders = read('results/COMPLETE-ORDERS.json')
    assert orders['original274'] == [order_for_epoch(labels, epoch) for epoch in range(12)]
    assert orders['stable272plus2'] == [order_for_epoch(old, epoch) + additions for epoch in range(12)]

    old_packet = bodies['inputs/old.hmcell']
    old_parameters = struct.unpack('<4290h', old_packet[24:])
    expected_hidden = tuple(Q if row == column else 0 for row in range(65) for column in range(64))
    assert old_parameters[:4160] == expected_hidden
    result = read('results/RESULT.json')
    arm_reviews = []
    for order, record in zip(plan['orders'], result['arms'], strict=True):
        prefix = 'results/' + order + '/'
        assert read(prefix + 'RESULT.json') == record and record['order'] == order
        packet = bodies[prefix + 'weights.hmcell']
        assert len(packet) == 8604 and sha(packet) == record['weights_sha256']
        assert packet[:8] == b'HMCELL3\0'
        assert struct.unpack('<HHHHII', packet[8:24]) == (1, 64, 64, 2, Q, 4290)
        assert packet[:8344] == old_packet[:8344]
        parameters = struct.unpack('<4290h', packet[24:])
        learned = read(prefix + 'LEARNED-ROWS.json')
        assert learned == [list(parameters[4160 + bit::2]) for bit in range(2)]
        parameters_document = read(prefix + 'COMPLETE-PARAMETERS.json')
        assert parameters_document == {'old_presence_reference': list(old_parameters), 'after': list(parameters),
                                       'difference': [after - before for after, before in zip(parameters, old_parameters, strict=True)]}
        returns = read(prefix + 'ALL-TRAIN-NUMERICAL-RETURNS.json')
        assert set(returns) == set(keys)
        errors = {'all_train': 0, 'old_train': 0, 'new_material': 0}
        class_errors = [0] * 4
        for key in keys:
            logits = packet_output(parameters, reconstructed[key]['q12'])
            code = sum(int(logit >= 0) << bit for bit, logit in enumerate(logits))
            label = labels[key]['label']
            assert returns[key] == {'logits_q24': logits, 'code': code, 'label': label}
            mistake = int(code != label)
            errors['all_train'] += mistake
            errors['old_train' if key in old else 'new_material'] += mistake
            class_errors[label] += mistake
        assert errors == record['errors'] and class_errors == record['class_errors']
        assert len(record['updates_by_epoch']) == 12 and sum(record['updates_by_epoch']) == record['actual_updates']
        assert sum(after != before for after, before in zip(parameters, old_parameters, strict=True)) == record['changed_parameters_from_old_presence']
        assert record['packet_evaluations'] == 274 and record['margin_checks'] == 274 * 12 * 2
        arm_reviews.append(record)

    certificates = {}
    for name, values, signs in [
        ('synthetic-separated', [[-1], [1]], [-1, 1]),
        ('synthetic-collision', [[1], [1]], [-1, 1]),
        ('synthetic-parity', [[-1, -1], [-1, 1], [1, -1], [1, 1]], [1, -1, -1, 1]),
    ]:
        rows = [[sign * value for value in vector + [1]] for vector, sign in zip(values, signs, strict=True)]
        certificates[name] = verify_certificate(rows, read('results/' + name + '-CERTIFICATES.json'))
    collision_reports = {}
    for representation in ('exact_mean', 'q12_mean'):
        rows = []
        groups = defaultdict(Counter)
        for key in keys:
            vector = reconstructed[key]
            if representation == 'exact_mean':
                row = vector['vote_totals'] + [vector['positive_denominator']]
            else:
                row = vector['q12'] + [Q]
            rows.append(row)
            groups[tuple(Fraction(value, row[-1]) for value in row[:-1])][labels[key]['label']] += 1
        assert read('results/' + representation + '-AUGMENTED-INPUTS.json') == {'row_ids': keys, 'rows': rows}
        collision_reports[representation] = {'unique_vectors': len(groups),
            'identical_input_error_lower_bound': sum(sum(counts.values()) - max(counts.values()) for counts in groups.values())}
        for bit in range(2):
            name = representation + '-bit-' + str(bit)
            signed = [[value * (1 if labels[key]['label'] & (1 << bit) else -1) for value in row]
                      for key, row in zip(keys, rows, strict=True)]
            certificates[name] = verify_certificate(signed, read('results/' + name + '-CERTIFICATES.json'))
    assert result['capacity'] == {name: value['conclusion'] for name, value in certificates.items()}
    assert result['failure'] is None
    assert result['original_learn_fit_calls'] == 2
    assert result['full_integer_packet_evaluations'] == result['packet_evaluation_attempts'] == 548
    assert result['constraint_solver_calls'] == result['completed_constraint_solver_calls'] == 14
    assert len(result['complete_solver_ledger']) == 14
    assert all(call['started'] and call['completed'] for call in result['complete_solver_ledger'])
    assert result['held_out_rows_read'] == result['new_independent_task_samples'] == 0
    assert result['adoption'] == 'NO_ADOPTION'
    report = {'schema': 'hepta.mean-vote-independent-root-verification.v1', 'complete': True,
        'archive_sha256': expected_archive, 'archive_bytes': len(archive_raw), 'index_members_verified': len(index),
        'plan_sha256': EXPECTED_PLAN, 'independently_reconstructed_encoding_rows': 274,
        'complete_orders_verified': 24, 'original_packet_returns_recomputed': 548,
        'identity_hidden_parameters_verified_per_packet': 4160, 'complete_parameter_count_per_packet': 4290,
        'arm_results': arm_reviews, 'exact_capacity_certificates': certificates, 'input_collisions': collision_reports,
        'actual_cloud_program_cpu_ns': result['parent_cpu_ns_before_report'],
        'actual_cloud_program_wall_ns': result['whole_wall_ns_before_report'],
        'new_optimizer_calls': 0, 'new_fit_calls': 0, 'new_native_model_calls': 0, 'new_independent_samples': 0,
        'scope': 'Fixed already exposed TRAIN and archived packets. Native input qualification and system benefit remain separate.',
        'verification_cpu_ns': time.process_time_ns() - cpu, 'verification_wall_ns': time.monotonic_ns() - started}
    raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with Path(destination).open('xb') as stream:
        assert stream.write(raw) == len(raw)
    print(json.dumps({'path': destination, 'bytes': len(raw), 'sha256': sha(raw), 'report': report}, sort_keys=True))


if __name__ == '__main__':
    main()
