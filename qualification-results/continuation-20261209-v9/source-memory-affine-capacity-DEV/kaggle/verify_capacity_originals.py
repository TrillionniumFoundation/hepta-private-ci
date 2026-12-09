"""Independently verify archived capacity witnesses without running an optimizer."""

from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import struct
import time
import zipfile


ROOT = Path(__file__).parent
ARCHIVE_SHA = "f7f2951b9159fbdd29e0411469ae1fba016fe4432d02e50d7472c5e6d964e295"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def signed_rows(vectors, signs):
    return [[sign * value for value in vector + [1]]
            for vector, sign in zip(vectors, signs, strict=True)]


def dual_is_valid(rows, indices, weights):
    if len(indices) != len(weights) or len(set(indices)) != len(indices):
        return False
    if any(type(index) is not int or not 0 <= index < len(rows) for index in indices):
        return False
    if any(weight < 0 for weight in weights) or sum(weights, Fraction(0)) != 1:
        return False
    return all(sum((weight * rows[index][column]
                    for index, weight in zip(indices, weights, strict=True)), Fraction(0)) == 0
               for column in range(len(rows[0])))


def verify_certificate(rows, certificate):
    if certificate['conclusion'] == 'real-affine-separable':
        weights = [Fraction(int(n), int(d)) for n, d in certificate['primal']['weights']]
        assert len(weights) == len(rows[0])
        margins = [sum((value * weight for value, weight in zip(row, weights, strict=True)),
                       Fraction(0)) for row in rows]
        assert all(margin > 0 for margin in margins)
        recorded = [Fraction(int(n), int(d))
                    for n, d in certificate['primal']['complete_signed_margins']]
        assert margins == recorded
        return {'exactly_verified': True, 'minimum_margin': str(min(margins))}

    assert certificate['conclusion'] == 'real-affine-inseparable'
    dual = certificate['dual']
    indices = dual['indices']
    weights = [Fraction(int(n), int(d)) for n, d in dual['weights']]
    assert dual_is_valid(rows, indices, weights)
    corrupted = weights.copy()
    corrupted[0] += Fraction(1, 2)
    assert not dual_is_valid(rows, indices, corrupted)
    return {'exactly_verified': True, 'support_size': len(indices),
            'strictly_positive_weights': sum(weight > 0 for weight in weights),
            'all_signed_columns_exactly_zero': len(rows[0]),
            'weights_sum': '1', 'corrupted_weight_rejected': True}


def main():
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    archive_bytes = (ROOT / 'ORIGINALS.zip').read_bytes()
    assert digest(archive_bytes) == ARCHIVE_SHA
    with zipfile.ZipFile(ROOT / 'ORIGINALS.zip') as archive:
        index = json.loads(archive.read('INDEX.json'))
        assert len(archive.namelist()) == len(index) + 1
        assert set(archive.namelist()) == set(index) | {'INDEX.json'}
        for name, declared in index.items():
            raw = archive.read(name)
            assert len(raw) == declared['bytes'] and digest(raw) == declared['sha256']

        def read(name):
            return json.loads(archive.read(name))

        labels = read('inputs/TRAIN-LABELS.json')
        identifiers = read('inputs/TRAIN-IDENTIFIER-SETS.json')
        original_vectors = read('inputs/TRAIN-VECTORS.json')
        vocabulary = read('inputs/PERCEPTION.json')['vocabulary']
        keys = sorted(labels)
        assert len(keys) == 274 and set(keys) == set(identifiers) == set(original_vectors)
        assert len(vocabulary) == len(set(vocabulary)) == 64
        all_words = set().union(*(set(words) for words in identifiers.values()))
        hashed = {word: int.from_bytes(hashlib.sha256(word.encode()).digest()[:8], 'big')
                  for word in all_words}
        reconstructed = {}
        for key in keys:
            words = identifiers[key]
            assert words == sorted(set(words))
            present = [1 if word in words else -1 for word in vocabulary]
            votes = [sum(1 if hashed[word] & (1 << (63 - bit)) else -1 for word in words)
                     for bit in range(64)]
            simhash = [1 if vote >= 0 else -1 for vote in votes]
            assert present == original_vectors[key]
            reconstructed[key] = {'presence64': present, 'identifier_set_simhash64': simhash}
        complete = read('results/COMPLETE-INPUTS.json')
        assert complete == {'row_ids': keys, 'labels': labels, 'vectors': reconstructed}

        packet = archive.read('inputs/old.hmcell')
        assert len(packet) == 8604 and packet[:8] == b'HMCELL3\0'
        assert struct.unpack('<HHHHII', packet[8:24]) == (1, 64, 64, 2, 4096, 4290)
        parameters = struct.unpack('<4290h', packet[24:])
        assert parameters[:4160] == tuple(4096 if row == column else 0
                                          for row in range(65) for column in range(64))

        cases = [
            ('synthetic-separated', [[-1], [1]], [-1, 1]),
            ('synthetic-collision', [[1], [1]], [-1, 1]),
            ('synthetic-parity', [[-1, -1], [-1, 1], [1, -1], [1, 1]], [1, -1, -1, 1]),
        ]
        verified = {}
        for name, vectors, signs in cases:
            verified[name] = verify_certificate(signed_rows(vectors, signs),
                                                read('results/' + name + '-CERTIFICATES.json'))

        collisions = {}
        supports = {}
        for encoding in ['presence64', 'identifier_set_simhash64']:
            groups = defaultdict(Counter)
            vectors = [reconstructed[key][encoding] for key in keys]
            for key, vector in zip(keys, vectors, strict=True):
                groups[tuple(vector)][labels[key]['label']] += 1
            collisions[encoding] = {
                'unique_vectors': len(groups),
                'identical_vector_error_lower_bound':
                    sum(sum(counts.values()) - max(counts.values()) for counts in groups.values()),
            }
            for bit in range(2):
                name = encoding + '-bit-' + str(bit)
                signs = [1 if labels[key]['label'] & (1 << bit) else -1 for key in keys]
                certificate = read('results/' + name + '-CERTIFICATES.json')
                verified[name] = verify_certificate(signed_rows(vectors, signs), certificate)
                supports[name] = {keys[index] for index in certificate['dual']['indices']}
                verified[name]['support_class_counts'] = dict(Counter(
                    labels[key]['label'] for key in supports[name]))

        result = read('results/RESULT.json')
        assert result['failure'] is None
        assert result['constraint_solver_calls'] == result['completed_constraint_solver_calls'] == 14
        assert result['original_learn_fit_calls'] == result['native_packet_evaluations'] == 0
        assert result['deployed_models'] == result['held_out_rows_read'] == 0
        report = {
            'schema': 'hepta.independent-root-capacity-certificate-verification.v1',
            'original_archive_bytes': len(archive_bytes), 'original_archive_sha256': ARCHIVE_SHA,
            'original_index_members_full_sha256_verified': len(index),
            'both_encodings_independently_reconstructed_rows': len(keys),
            'identity_hidden_parameters_verified': 4160,
            'exact_certificates': verified, 'input_collisions': collisions,
            'simhash_certificate_support_intersection': len(
                supports['identifier_set_simhash64-bit-0'] &
                supports['identifier_set_simhash64-bit-1']),
            'two_bit_error_lower_bounds_are_not_added': True,
            'scope': 'Fixed TRAIN rows, fixed representations, original identity hidden layer',
            'four_train_heads_real_affine_separation': 'infeasible',
            'new_constraint_solver_calls': 0, 'new_learn_fit_calls': 0,
            'new_native_packet_evaluations': 0, 'new_independent_task_samples': 0,
            'verification_cpu_ns': time.process_time_ns() - cpu,
            'verification_wall_ns': time.monotonic_ns() - started,
        }
    output = ROOT / 'ROOT-EXACT-CERTIFICATE-REVIEW.json'
    raw = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    with output.open('xb') as stream:
        assert stream.write(raw) == len(raw)
    print(json.dumps({'path': str(output), 'sha256': digest(raw), 'review': report}, indent=2))


if __name__ == '__main__':
    main()
