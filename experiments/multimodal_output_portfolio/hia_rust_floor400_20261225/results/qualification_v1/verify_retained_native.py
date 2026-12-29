"""Read archived bytes and returned records; never load a model or execute a kernel."""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import math
import os
import struct
import zipfile

ROOT = Path('/tmp/hepta_floor400_originals_29c21622cfa1')
EXTRACTED = ROOT / 'extracted'
OUT = Path('/workspace/scratch/29c21622cfa1/hia_rust_floor400_artifacts')


def digest_stream(stream):
    state = hashlib.sha256()
    length = 0
    while True:
        block = stream.read(1 << 20)
        if not block:
            break
        state.update(block)
        length += len(block)
    return length, state.hexdigest()


def verify_archive(path, manifest_name):
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(manifest_name))
        rows = manifest['files']
        if isinstance(rows, dict):
            rows = [dict(value, path=name) for name, value in rows.items()]
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == {row['path'] for row in rows} | {manifest_name}
        for row in rows:
            with archive.open(row['path']) as stream:
                count, sha = digest_stream(stream)
            assert count == row['bytes'] and sha == row['sha256'], row['path']
    with path.open('rb') as stream:
        size, sha = digest_stream(stream)
    return {'bytes': size, 'sha256': sha, 'payloads': len(rows), 'members': len(rows) + 1}


def saved_npy(raw, expected_shape):
    assert raw[:6] == b'\x93NUMPY'
    version = tuple(raw[6:8])
    if version == (1, 0):
        size, offset = int.from_bytes(raw[8:10], 'little'), 10
    elif version in ((2, 0), (3, 0)):
        size, offset = int.from_bytes(raw[8:12], 'little'), 12
    else:
        raise ValueError('Unsupported saved NPY version')
    header = ast.literal_eval(raw[offset:offset + size].decode())
    assert header['descr'] == '<f8' and not header['fortran_order']
    assert header['shape'] == expected_shape
    data = raw[offset + size:]
    assert len(data) == 8 * math.prod(expected_shape)
    return struct.unpack('<' + 'd' * (len(data) // 8), data)


def word_values(words):
    assert all(type(word) is int and 0 <= word < 2**64 for word in words)
    return struct.unpack('<' + 'd' * len(words), struct.pack('<' + 'Q' * len(words), *words))


outer = verify_archive(ROOT / 'floor400_first_qualification_v1.original.private.zip', 'MANIFEST.json')
inner = verify_archive(EXTRACTED / 'native_gate.original.zip', 'MANIFEST.json')
assert outer['sha256'] == 'd029734fc32b212e5eda1e8f6d623f90fdef120d0e35d78f94bebe843f4d764f'
original_zip = ROOT / 'floor400_first_qualification_v1.original.private.zip'
assert os.getxattr(original_zip, 'user.library-file-id').decode() == 'libfile_fde3_f-d0947f61fc508191b32e0cf462fa2445_8da960a3c0b48191a74898256d846263'
assert os.getxattr(original_zip, 'user.library-file-version') == b'0'
science = EXTRACTED / 'science'
summary = json.loads((science / 'QUALIFICATION.json').read_text())
coordinates, maximum, total_started, total_returned = 0, 0.0, 0, 0
sessions, context_mass = set(), {0: Fraction(), 1: Fraction()}
work, ticks = 0, 0
negative_expected = {'cap38': (0, 0, 0), 'uniform_nan': (0, 0, 0),
                     'cross_model': (0, 0, 0), 'unknown_context': (2, 0, 0),
                     'invalid_return': (2, 1, 0), 'stale_reply': (20, 2, 16),
                     'transport_eof': (2, 0, 0), 'wrong_artifact': (2, 1, 0)}
with zipfile.ZipFile(EXTRACTED / 'inputs/reference/ACTUAL_ARRAYS.npz') as reference:
    for row in summary['positive'] + summary['negative']:
        case = science / 'cases' / row['name']
        records = json.loads((case / 'RECORDS.json').read_text())
        assert records == [json.loads(line) for line in (case / 'rust.stdout').read_text().splitlines() if line]
        receipt = json.loads((case / 'EXECUTION.json').read_text())
        request = (case / 'REQUEST.original.hcsnfr').read_bytes()
        assert hashlib.sha256(request).hexdigest() == receipt['request_sha256']
        bridge = [json.loads(line) for line in (case / 'BRIDGE.jsonl').read_text().splitlines() if line]
        started = [event for event in bridge if event.get('kind') == 'native_started']
        returned = [event for event in bridge if event.get('kind') == 'native_return']
        assert len(started) == receipt['actual_native_started'] == row['actual_native_calls']
        assert len(returned) == receipt['actual_native_completed'] == len(started)
        for start, end in zip(started, returned):
            assert start['challenge'] == end['challenge'] and start['input_code'] == end['input_code']
            assert end['actual_function_returned'] is True
            assert start['artifact_sha256'] == 'd9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68'
        total_started += len(started)
        total_returned += len(returned)
        challenges = [record['value'] for record in records if record.get('kind') == 'challenge']
        if challenges:
            identities = {item['session_identity'] for item in challenges}
            assert len(identities) == 1 and not (sessions & identities)
            sessions.update(identities)
        work += row['work']
        if row['name'].startswith('positive_'):
            complete, = [record for record in records if record.get('kind') == 'complete']
            depth, context, number = row['depth'], row['context'], row['case_index']
            assert complete['charged_units'] == row['work'] == 4 + 18 * depth
            assert complete['committed_ticks'] == 16 * depth
            ticks += complete['committed_ticks']
            assert complete['initial_state_words'] == complete['visits'][0]['challenge']['state_words']
            assert complete['state_words'] == complete['visits'][-1]['challenge']['state_words']
            pairs = []
            for generation, visit in enumerate(complete['visits']):
                challenge = visit['challenge']
                assert challenge['generation'] == generation and challenge['pre_controller_remaining'] == 39 - 18 * generation
                assert visit['reply_accepted'] and visit['quote_reconciled']
                pairs.append((word_values(challenge['state_words']), saved_npy(reference.read(f'c{context}_r{number}_g{generation}_state.npy'), (1, 400))))
            pairs.append((word_values(complete['logit_words']), saved_npy(reference.read(f'c{context}_r{number}_outputs.npy'), (1, 42))))
            local_count, local_maximum = 0, 0.0
            for actual, expected in pairs:
                assert len(actual) == len(expected)
                for a, b in zip(actual, expected):
                    assert math.isfinite(a) and math.isfinite(b)
                    error = abs(a - b) / max(1.0, abs(a), abs(b))
                    assert error <= 1e-10
                    local_count += 1
                    local_maximum = max(local_maximum, error)
            assert local_count == row['coordinates'] and local_maximum == row['maximum_scaled_error']
            coordinates += local_count
            maximum = max(maximum, local_maximum)
            context_mass[context] += Fraction.from_float(row['mass'])
        else:
            expected_work, expected_calls, expected_ticks = negative_expected[row['name'].removeprefix('negative_')]
            assert (row['work'], row['actual_native_calls'], row['committed_ticks']) == (expected_work, expected_calls, expected_ticks)
            assert receipt['exit_code'] != 0 and not any(record.get('kind') == 'complete' for record in records)
            ticks += expected_ticks
            failures = [record for record in records if record.get('kind') == 'failure']
            if failures:
                failure, = failures
                assert failure['calls']['attempted_units'] == expected_work and failure['committed_ticks'] == expected_ticks

assert (coordinates, total_started, total_returned, len(sessions), work, ticks) == (146424, 352, 352, 176, 3884, 2832)
assert all(mass == 1 - Fraction(1, 2**62) for mass in context_mass.values())
result = {'schema': 'hepta.root.floor400.retained-native-readback.v1', 'outer': outer, 'nested': inner,
          'primary_saved_coordinates_recompared': coordinates, 'maximum_scaled_error': maximum,
          'saved_native_starts': total_started, 'saved_native_returns': total_returned,
          'distinct_saved_session_identities': len(sessions), 'total_saved_work': work,
          'total_saved_committed_ticks': ticks, 'context_exact_mass': {str(k): str(v) for k, v in context_mass.items()},
          'scope': 'Original bytes, saved physical arrays, returned bridge records and failed prefixes; no regenerated states or decoded outputs.',
          'new_model_native_elf_tests_or_training_calls': 0}
(OUT / 'ROOT_NATIVE_RESULT_READBACK.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, sort_keys=True))
