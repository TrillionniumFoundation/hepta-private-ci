"""Actual journal recipes and byte mutations; no digest or result oracle."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import random
import struct

ZERO = bytes(32)
MAX = (1 << 64) - 1

def q(value):
    return struct.pack('<Q', value)

def digest(value):
    assert 0 < value < 1 << 48
    return struct.pack('<QQQQ', value, value ^ 0x1751ABCDEF096823,
                       value * 65537, value ^ 0xF1E2D3C4B5A69788)

def change(tag, *values):
    if tag == 0:
        offset, raw = values
        return q(tag) + q(offset) + q(len(raw)) + raw
    if tag in (1, 4):
        return q(tag) + q(values[0])
    if tag == 2:
        return q(tag) + q(len(values[0])) + values[0]
    if tag == 3:
        kind, identity, payload = values
        return q(tag) + q(kind) + identity + payload
    if tag in (5, 6):
        return q(tag) + q(values[0]) + bytes([values[1]])
    raise ValueError(tag)

def case(label, entries, mode, kind=0, identity=ZERO, payload=ZERO,
         query_mode=0, sequence=0, query_digest=ZERO, mutations=()):
    raw = bytearray(q(len(entries)))
    for tag, own, target in entries:
        raw.extend(bytes([tag]) + own + target)
    raw.extend(q(mode) + q(kind) + identity + payload + q(query_mode)
               + q(sequence) + query_digest + q(len(mutations)))
    raw.extend(b''.join(mutations))
    row = dict(label=label, recipe_steps=len(entries), mode=mode,
               mutation_count=len(mutations), input_bytes=len(raw))
    return row, bytes(raw)

def cases():
    a, b, snapshot = digest(1), digest(2), digest(101)
    selected_a, selected_b = digest(501), digest(502)
    revoke_a, revoke_b = digest(601), digest(602)
    chain = [(0, snapshot, snapshot), (1, a, a), (2, selected_a, a),
             (1, b, b), (2, selected_b, b), (3, revoke_b, b), (3, revoke_a, a)]
    histories = [chain[:n] for n in range(len(chain) + 1)]
    histories.append([(1, a, a), (1, a, a), (2, selected_a, a),
                      (3, revoke_a, a), (2, selected_a, a), (3, revoke_a, a)])
    for hi, entries in enumerate(histories):
        actual = len({identity for _, identity, _ in entries})
        for mode in (0, 2):
            yield case(f'baseline/{hi}/{mode}', entries, mode)
        yield case(f'empty-head/{hi}', entries, 3)
        yield case(f'false-empty-head/{hi}', entries, 3, query_digest=a)
        for sequence in range(1, actual + 1):
            for query_mode in (1, 2):
                yield case(f'prefix-head/{hi}/{sequence}/{query_mode}', entries, 3,
                           query_mode=query_mode, sequence=sequence)
        for sequence in (actual + 1, 1 << 63, MAX):
            yield case(f'absent-head/{hi}/{sequence}', entries, 3, sequence=sequence)
        identities = (ZERO, a, b, snapshot, selected_a, revoke_b, digest(9000 + hi))
        payloads = (ZERO, a, b, snapshot, digest(99000 + hi))
        for kind in range(4):
            for ii, identity in enumerate(identities):
                for pi, payload in enumerate(payloads):
                    yield case(f'append-priority/{hi}/{kind}/{ii}/{pi}', entries, 1,
                               kind=kind, identity=identity, payload=payload)
        for kind in (0, 1):
            value = digest(20000 + hi * 10 + kind)
            yield case(f'append-self/{hi}/{kind}', entries, 1, kind=kind,
                       identity=value, payload=value)

    rng = random.Random(0x914C017)
    random_histories = []
    for hi in range(96):
        entries, decisions, revoked = [], [], set()
        for index in range(rng.randrange(1, 65)):
            own = digest(1_000_000 + hi * 1000 + index)
            available = [value for value in decisions if value not in revoked]
            kind = rng.randrange(4) if available else rng.randrange(2)
            if kind < 2:
                target = own
                if kind == 1:
                    decisions.append(own)
            else:
                target = rng.choice(available)
                if kind == 3:
                    revoked.add(target)
            entries.append((kind, own, target))
        random_histories.append(entries)
        for mode in (0, 2):
            yield case(f'random/{hi}/{mode}', entries, mode)
        for query_mode in (1, 2):
            yield case(f'random-head/{hi}/{query_mode}', entries, 3,
                       sequence=rng.randrange(1, len(entries) + 1), query_mode=query_mode)
        for kind in range(4):
            own = digest(9_000_000 + hi * 10 + kind)
            target = own if kind < 2 else (rng.choice(decisions) if decisions else a)
            yield case(f'random-append/{hi}/{kind}', entries, 1,
                       kind=kind, identity=own, payload=target)

    for hi, entries in enumerate(([], chain[:1], chain[:2], chain, random_histories[-1])):
        wire_size = 12 + 137 * len(entries)
        for length in range(12):
            yield case(f'truncated-header/{hi}/{length}', entries, 0,
                       mutations=[change(1, length)])
        for offset in range(8):
            yield case(f'corrupt-magic/{hi}/{offset}', entries, 0,
                       mutations=[change(6, offset, 1)])
        for count in (0, 1, 4096, 4097, 0xFFFFFFFF):
            yield case(f'header-count/{hi}/{count}', entries, 0,
                       mutations=[change(0, 8, struct.pack('>I', count))])
        for length in sorted({12, max(12, wire_size - 1), wire_size}):
            yield case(f'whole-extent/{hi}/{length}', entries, 0,
                       mutations=[change(1, length)])
        yield case(f'trailing-byte/{hi}', entries, 0, mutations=[change(2, b'X')])
        for kind in range(4):
            for ii, identity in enumerate((ZERO, a, snapshot, digest(70_000 + hi * 100 + kind))):
                for pi, payload in enumerate((ZERO, a, b, snapshot, digest(80000))):
                    yield case(f'original-hash-semantic/{hi}/{kind}/{ii}/{pi}', entries, 0,
                               mutations=[change(3, kind, identity, payload)])

    one = [(1, a, a)]
    for kind in range(4, 256):
        yield case(f'unknown-kind/{kind}', one, 0,
                   mutations=[change(0, 20, bytes([kind]))])
        yield case(f'kind-before-sequence/{kind}', one, 0,
                   mutations=[change(0, 20, bytes([kind])), change(0, 12, bytes(8)),
                              change(6, 12 + 73, 1), change(6, 12 + 105, 1)])
    for hi, entries in enumerate((one, chain)):
        for index in sorted({0, len(entries) - 1}):
            start = 12 + index * 137
            for offset in list(range(8)) + list(range(73, 137)):
                yield case(f'corrupt-record/{hi}/{index}/{offset}', entries, 0,
                           mutations=[change(6, start + offset, 1)])
            for field in (9, 41):
                yield case(f'hash-before-empty/{hi}/{index}/{field}', entries, 0,
                           mutations=[change(0, start + field, ZERO)])
        last = len(entries) - 1
        for field in (9, 41):
            yield case(f'empty-after-original-hash/{hi}/{field}', entries, 0,
                       mutations=[change(0, 12 + last * 137 + field, ZERO), change(4, last)])

    full = [(1, digest(20_000_000 + i), digest(20_000_000 + i)) for i in range(4096)]
    for size in (4095, 4096):
        entries = full[:size]
        for mode in (0, 2):
            yield case(f'capacity/{size}/{mode}', entries, mode)
        for query_mode in (1, 2):
            yield case(f'capacity-head/{size}/{query_mode}', entries, 3,
                       sequence=size, query_mode=query_mode)
        fresh = digest(99_000_000 + size)
        yield case(f'capacity-new/{size}', entries, 1, kind=1, identity=fresh, payload=fresh)
        for kind, identity, payload, label in (
            (1, entries[0][1], entries[0][2], 'replay'),
            (0, entries[0][1], entries[0][2], 'conflict'),
            (1, ZERO, fresh, 'zero'),
            (1, fresh, entries[0][2], 'semantics'),
            (2, fresh, entries[0][2], 'selection'),
            (3, fresh, entries[0][2], 'revocation'),
            (2, fresh, a, 'missing-decision'),
        ):
            yield case(f'capacity-priority/{size}/{label}', entries, 1,
                       kind=kind, identity=identity, payload=payload)
    replay_full = full[:-2] + [(2, digest(99_100_000), full[0][2]),
                              (3, digest(99_100_001), full[0][2])]
    yield case('full-revoked-selection-idempotent-replay', replay_full, 1,
               kind=2, identity=digest(99_100_000), payload=full[0][2])
    yield case('full-revocation-idempotent-replay', replay_full, 1,
               kind=3, identity=digest(99_100_001), payload=full[0][2])
    yield case('full-revoked-before-limit', replay_full, 1,
               kind=2, identity=digest(99_200_000), payload=full[0][2])
    yield case('full-serialized-over-count', full, 0,
               mutations=[change(3, 1, digest(99_200_001), digest(99_200_001))])
    for entries, label in (([], 'empty'), (one, 'one'), (full, 'full')):
        yield case(f'actual-large-wire/{label}', entries, 0,
                   mutations=[change(5, 2_097_153, 0xA7)])
        yield case(f'large-count-before-extent/{label}', entries, 0,
                   mutations=[change(0, 8, b'\xff' * 4), change(5, 2_097_153, 0xA7)])

def write_corpus(directory):
    directory = Path(directory); directory.mkdir()
    input_path = directory / 'recipes.bin'
    rows_path = directory / 'cases.jsonl'
    labels = set(); groups = Counter(); modes = Counter(); maximum = 0
    with input_path.open('xb') as output, rows_path.open('x', encoding='utf8') as rows:
        for index, (row, raw) in enumerate(cases()):
            assert row['label'] not in labels
            labels.add(row['label']); groups[row['label'].split('/')[0]] += 1
            modes[str(row['mode'])] += 1; maximum = max(maximum, row['recipe_steps'])
            output.write(q(len(raw)) + raw)
            rows.write(json.dumps(dict(index=index, **row), sort_keys=True) + '\n')
    def identity(path):
        return dict(path=str(path), bytes=path.stat().st_size,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return dict(case_count=len(labels), groups=dict(groups), modes=dict(modes),
                maximum_recipe_steps=maximum, input=identity(input_path), rows=identity(rows_path),
                expected_digest_calculated_in_python=False,
                original_rust_hash_used_for_hash_valid_corruption=True,
                actual_large_original_byte_slices=True)
