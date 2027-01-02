#!/usr/bin/env python3
"""Independent finite history relation and wire oracle; does NOT execute Rust."""
import datetime
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time

U128 = (1 << 128) - 1
MAGIC = b'HCLA\x01'
UNKNOWN = '?'
OFFSETS = (6, 38, 70, 103, 135, 167, 199, 231, 263, 295, 327, 359)


def d(value):
    return bytes([value]) * 32


def digest_valid(value):
    return type(value) is bytes and len(value) == 32 and value != bytes(32)


def intent(phase):
    if type(phase) is not int or phase not in range(4):
        raise ValueError('InvalidRecord')
    fields = [d(1), d(2), d(3), d(4), d(5), d(6) if phase == 3 else bytes(32),
              d(7), d(8), d(9), d(10), d(11), d(12)]
    return MAGIC + b'\0' + b''.join(fields[:3]) + bytes([phase]) + b''.join(fields[3:])


def observe(original, outcome, usage, evidence=d(13)):
    decoded = parse(original)
    if decoded['kind'] != 0 or type(outcome) is not int or outcome not in range(3):
        raise ValueError('InvalidRecord')
    if not digest_valid(evidence):
        raise ValueError('MissingIdentity')
    if type(usage) is not tuple or len(usage) != 6:
        raise ValueError('InvalidRecord')
    measurements = []
    for value in usage:
        if type(value) is str and value == UNKNOWN:
            measurements.append(b'\0' + bytes(16))
        elif type(value) is int and 0 <= value <= U128:
            measurements.append(b'\1' + value.to_bytes(16, 'little'))
        else:
            raise ValueError('InvalidRecord')
    return MAGIC + b'\1' + original[6:] + bytes([outcome]) + evidence + b''.join(measurements)


def parse(raw):
    if type(raw) is not bytes or len(raw) not in (391, 526) or raw[:5] != MAGIC:
        raise ValueError('InvalidRecord')
    kind = raw[5]
    if (kind, len(raw)) not in ((0, 391), (1, 526)) or raw[102] not in range(4):
        raise ValueError('InvalidRecord')
    phase = raw[102]
    fields = tuple(raw[start:start + 32] for start in OFFSETS)
    if phase != 3 and fields[5] != bytes(32):
        raise ValueError('InvalidRecord')
    if any(not digest_valid(value) for i, value in enumerate(fields) if i != 5):
        raise ValueError('MissingIdentity')
    if phase == 3 and not digest_valid(fields[5]):
        raise ValueError('MissingIdentity')
    key = (fields[1], fields[2], phase)
    record = {'kind': kind, 'key': key, 'context': (fields[0], fields[1], fields[9]),
              'intent': MAGIC + b'\0' + raw[6:391], 'phase': phase}
    if kind:
        if raw[391] not in range(3):
            raise ValueError('InvalidRecord')
        if not digest_valid(raw[392:424]):
            raise ValueError('MissingIdentity')
        usage = []
        for start in range(424, 526, 17):
            tag, value = raw[start], int.from_bytes(raw[start + 1:start + 17], 'little')
            if tag == 0 and value == 0:
                usage.append(UNKNOWN)
            elif tag == 1:
                usage.append(value)
            else:
                raise ValueError('InvalidRecord')
        record.update(outcome=raw[391], usage=tuple(usage))
    return record


def relation(history, raw):
    """Declarative accepted-record set, rather than Rust's mutable entry map."""
    try:
        candidate = parse(raw)
    except ValueError as error:
        return str(error), history
    if candidate['context'] != (d(1), d(2), d(10)):
        return 'ContextMismatch', history
    decoded = [(item, parse(item)) for item in history]
    originals = [item for item, value in decoded if value['kind'] == 0 and value['key'] == candidate['key']]
    observations = [item for item, value in decoded if value['kind'] == 1 and value['key'] == candidate['key']]
    if not candidate['kind']:
        if originals:
            return ('Identical' if originals == [raw] else 'IntentConflict'), history
        if sum(value['kind'] == 0 for _, value in decoded) == 128:
            return 'AttemptLimit', history
    else:
        if not originals:
            return 'UnknownIntent', history
        if originals != [candidate['intent']]:
            return 'IntentConflict', history
        if observations:
            return ('Identical' if observations == [raw] else 'ObservationConflict'), history
    return 'Added', tuple(sorted((*history, raw)))


def summary(history, metric):
    records = [parse(item) for item in history]
    intents = [value for value in records if value['kind'] == 0]
    observations = {value['key']: value for value in records if value['kind'] == 1}
    values = [observations.get(value['key'], {}).get('usage', (UNKNOWN,) * 6)[metric] for value in intents]
    known = [value for value in values if type(value) is int]
    subtotal = max(known, default=0) if metric == 2 else sum(known)
    if subtotal > U128:
        return 'Arithmetic'
    missing = sum(value == UNKNOWN for value in values)
    return (subtotal, missing, len(intents), UNKNOWN if missing else subtotal)


def verify(output):
    started = time.perf_counter_ns()
    entered = datetime.datetime.now(datetime.timezone.utc).isoformat()
    counters = {}

    def rejected(call):
        try:
            call()
        except (ValueError, TypeError):
            return
        raise AssertionError('invalid input accepted')

    base = intent(0)
    for bad in (True, False, 0.0, 1.0, '0', None, -1, 4):
        rejected(lambda bad=bad: intent(bad))
    for bad in (True, False, 0.0, 1.0, '0', None, -1, U128 + 1):
        rejected(lambda bad=bad: observe(base, 0, (bad, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN)))
    for bad in (True, 0.0, '0', -1, 3):
        rejected(lambda bad=bad: observe(base, bad, (UNKNOWN,) * 6))
    for bad in (bytearray(d(13)), d(0), b'x', None):
        rejected(lambda bad=bad: observe(base, 0, (UNKNOWN,) * 6, bad))
    counters['exact_type_and_domain_negatives'] = 25

    huge = (U128, 1 << 100, 1 << 64, 1 << 53, 0, UNKNOWN)
    valid = [(phase, intent(phase)) for phase in range(4)]
    valid += [(phase, observe(intent(phase), phase % 3, huge)) for phase in range(4)]
    wire_lines = []
    truncated = 0
    for phase, raw in valid:
        decoded = parse(raw)
        assert decoded['intent'] == intent(phase)
        if decoded['kind']:
            assert decoded['usage'] == huge
        for end in range(len(raw)):
            rejected(lambda raw=raw, end=end: parse(raw[:end]))
            truncated += 1
        rejected(lambda raw=raw: parse(raw + b'\0'))
        if decoded['kind']:
            wire_lines.append('O\t' + str(phase) + '\t' + str(phase % 3) + '\t' + ','.join(map(str, huge)) + '\t' + raw.hex())
        else:
            wire_lines.append('I\t' + str(phase) + '\t-\t-\t' + raw.hex())
    counters['all_prefix_truncations_rejected'] = truncated
    counters['trailing_bytes_rejected'] = len(valid)

    sample = observe(base, 0, (UNKNOWN,) * 6)
    corruptions = [(sample[:end], 'InvalidRecord') for end in (0, 5, 102, 390, 391, 525)]
    for offset, value in ((0, 0), (4, 2), (5, 0), (102, 4), (167, 1), (391, 3)):
        changed = bytearray(sample); changed[offset] = value
        corruptions.append((bytes(changed), 'InvalidRecord'))
    for start in range(424, 526, 17):
        for offset, value in ((start, 2), (start + 1, 1)):
            changed = bytearray(sample); changed[offset] = value
            corruptions.append((bytes(changed), 'InvalidRecord'))
    for offset in (*[x for x in OFFSETS if x != 167], 392):
        changed = bytearray(sample); changed[offset:offset + 32] = bytes(32)
        corruptions.append((bytes(changed), 'MissingIdentity'))
    for raw, expected in corruptions:
        try:
            parse(raw)
        except ValueError as error:
            assert str(error) == expected
        else:
            raise AssertionError('corrupt wire accepted')
        wire_lines.append('E\t0\t' + expected + '\t-\t' + raw.hex())
    counters['structured_wire_negatives'] = len(corruptions)

    alphabet = [intent(phase) for phase in range(4)]
    for phase, amount in itertools.product(range(4), (UNKNOWN, 0, 7, U128)):
        usage = (amount, UNKNOWN, amount, UNKNOWN, 64, 112)
        alphabet.append(observe(intent(phase), 2 if amount == UNKNOWN else phase % 2, usage))
    changed = bytearray(base); changed[231:263] = d(99)
    alphabet.append(bytes(changed))
    changed = bytearray(sample); changed[6:38] = d(99)
    alphabet.append(bytes(changed))
    changed = bytearray(sample); changed[70:102] = d(99)
    alphabet.append(bytes(changed))
    seen = {()}
    todo = [()]
    edges = 0
    statuses = {}
    for history in todo:
        for raw in alphabet:
            status, after = relation(history, raw)
            statuses[status] = statuses.get(status, 0) + 1
            edges += 1
            assert set(history) <= set(after)
            if status != 'Added':
                assert after == history
            records = [parse(item) for item in after]
            intents = [value for value in records if value['kind'] == 0]
            observations = [value for value in records if value['kind'] == 1]
            assert len({value['key'] for value in intents}) == len(intents)
            assert len({value['key'] for value in observations}) == len(observations)
            assert all(value['intent'] in after for value in observations)
            for metric in range(6):
                aggregate = summary(after, metric)
                if aggregate != 'Arithmetic':
                    assert (aggregate[3] == UNKNOWN) == (aggregate[1] > 0)
                    assert aggregate[2] == len(intents)
                    if any(value['usage'][metric] == UNKNOWN for value in observations):
                        assert aggregate[3] == UNKNOWN
            if after not in seen:
                seen.add(after); todo.append(after)
    counters.update(reachable_states=len(seen), attempted_edges=edges,
                    alphabet_records=len(alphabet), edge_outcomes=statuses)

    full = ()
    for number in range(1, 129):
        raw = bytearray(intent(3)); raw[70:102] = d(number)
        status, full = relation(full, bytes(raw)); assert status == 'Added'
    raw = bytearray(intent(3)); raw[70:102] = d(129)
    assert relation(full, bytes(raw)) == ('AttemptLimit', full)
    assert summary(full, 0) == (0, 128, 128, UNKNOWN)
    counters['capacity_boundary_cases'] = 2

    vector_text = '\n'.join(wire_lines) + '\n'
    with (output / 'WIRE_VECTORS.tsv').open('x') as stream:
        stream.write(vector_text)
    result = {'schema': 'hepta.local-attempt-independent-model-result.v1',
              'execution_id': 'cell-rsi-d053-local-attempt-python-model-r1-001',
              'started_utc': entered, 'ended_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'status': 'passed', 'python': platform.python_version(), 'counters': counters,
              'host_wall_ns': time.perf_counter_ns() - started,
              'rust_compiled': False, 'rust_tests_executed': False,
              'new_hia_calls': 0, 'new_model_calls': 0, 'new_independent_histories': 0,
              'scope': 'Independent finite record-set relation and wire fixture oracle only; not execution of the Rust candidate or a durable owner.',
              'wire_vectors': {'records': len(wire_lines), 'bytes': len(vector_text.encode()),
                               'sha256': hashlib.sha256(vector_text.encode()).hexdigest()}}
    with (output / 'RESULT_CONTRACT_MODEL_R1.json').open('x') as stream:
        json.dump(result, stream, indent=2); stream.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    output.mkdir(mode=0o700, exist_ok=False)
    verify(output)
