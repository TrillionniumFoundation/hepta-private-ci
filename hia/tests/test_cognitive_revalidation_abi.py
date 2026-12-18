#!/usr/bin/env python3
"""Execute the new HIA leaf against the unedited original Rust decision."""
import argparse
import copy
import ctypes
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import traceback

from cognitive_revalidation_original import build_original, require, sha

FRAME, WORKSPACE, REPLY, CHUNK = 1280, 128, 32, 512
INVALID, SHORT = 0xffffffff, 0xfffffffe
GUARD = bytes(range(1, 34))
MASK = (1 << 64) - 1


def words(*values):
    return struct.pack('<' + 'Q' * len(values), *(value & MASK for value in values))


def frame(op, *fields):
    raw = bytearray(FRAME)
    header = words(1, op, *fields)
    raw[:len(header)] = header
    return raw


def text(value):
    return value.encode('utf-8')


def scope_tag(scope):
    return int(scope is not None)


def string_field(code, left, right, processed, after=None):
    left, right = text(left), text(right)
    yield frame(1, code, len(left), len(right)), processed
    # Comparing length and all common bytes is exactly String equality. The
    # unpaired suffix cannot change unequal lengths back into equal strings.
    for offset in range(0, min(len(left), len(right)), CHUNK):
        width = min(CHUNK, min(len(left), len(right)) - offset)
        raw = frame(2, offset, width)
        raw[64:64 + width] = left[offset:offset + width]
        raw[576:576 + width] = right[offset:offset + width]
        yield raw, processed
    yield frame(3), processed if after is None else after


def frames(case):
    c, b = case['current'], case['binding']
    yield frame(0, case['now'], scope_tag(c['scope']), scope_tag(b['scope']),
                c['verification'], b['verification'], int(c['reason'] is not None), int(b['reason'] is not None),
                c['from'], b['from'], int(c['to'] is not None), int(b['to'] is not None), c['to'] or 0, b['to'] or 0,
                int(c['generation'] is not None), int(b['generation'] is not None), c['generation'] or 0, b['generation'] or 0,
                int(c['generation_hash'] is not None), int(b['generation_hash'] is not None),
                len(c['citations']), len(b['citations'])), 0
    for code, key in enumerate(('scope', 'hash', 'reason', 'generation_hash')):
        yield from string_field(code, c[key] or '', b[key] or '', 0)
    for index, (left, right) in enumerate(zip(c['citations'], b['citations'])):
        yield frame(4, index, left['revision'], right['revision'], scope_tag(left['scope']), scope_tag(right['scope'])), index
        yield from string_field(4, left['id'], right['id'], index)
        yield from string_field(5, left['scope'] or '', right['scope'] or '', index)
        yield from string_field(6, left['hash'], right['hash'], index, index + 1)
    yield frame(5), min(len(c['citations']), len(b['citations']))


def base(count=3):
    current = {'scope': None, 'hash': 'a' * 64, 'verification': 0, 'reason': None,
               'from': -1, 'to': None, 'generation': 7, 'generation_hash': 'c' * 64,
               'citations': [{'id': 'source:v1:' + f'{i:064x}', 'revision': 1,
                              'scope': None, 'hash': 'b' * 64} for i in range(count)]}
    return {'now': 0, 'current': current, 'binding': copy.deepcopy(current)}


def cases():
    yield 'unchanged-current', base(), 0
    yield 'empty-ordered-citations', base(0), 0
    for key, value, code in [('scope', 'd' * 64, 1), ('hash', 'e' * 64, 2), ('verification', 1, 3),
                              ('reason', '', 4), ('from', 0, 5), ('to', 0, 5),
                              ('generation', 8, 8), ('generation_hash', 'f' * 64, 9)]:
        case = base(); case['binding'][key] = value
        yield 'each-original-drift-' + key, case, code
    for key in ('hash', 'scope'):
        case = base(6000)
        case['binding']['citations'][0][key] = 'e' * 64
        case['binding']['citations'][-1]['id'] = 'source:v1:' + 'f' * 64
        yield 'late-ID-overrides-first-source-' + key, case, 6
    case = base(4)
    case['binding']['citations'][0]['hash'] = 'e' * 64
    case['binding']['citations'][-1]['revision'] = 2
    yield 'late-revision-overrides-first-source-hash', case, 6
    for label, edit in [
        ('citation-order', lambda rows: rows.reverse()),
        ('citation-duplicate-count', lambda rows: rows.append(copy.deepcopy(rows[0]))),
        ('citation-missing-last', lambda rows: rows.pop()),
    ]:
        case = base(); edit(case['binding']['citations'])
        yield label, case, 6
    case = base(3)
    case['current']['citations'][1] = copy.deepcopy(case['current']['citations'][0])
    case['binding'] = copy.deepcopy(case['current'])
    yield 'duplicate-identities-retained', case, 0
    case = copy.deepcopy(case); case['binding']['citations'][1]['hash'] = 'f' * 64
    yield 'duplicate-identities-second-body-drift', case, 7
    case = base(6000)
    yield '6000-original-ordered-citations-over-one-MiB', case, 0
    for size in (1, 511, 512, 513, 1025, 1048585):
        case = base(0)
        reason = ('亡' * (size // 3 + 1)).encode()[:size].decode(errors='ignore') or 'x'
        case['current']['reason'] = reason
        case['binding'] = copy.deepcopy(case['current'])
        yield 'full-reason-equality-' + str(size), case, 10
        changed = copy.deepcopy(case); changed['binding']['reason'] += '終'
        yield 'full-reason-length-' + str(size), changed, 4
        changed = copy.deepcopy(case); changed['binding']['reason'] = reason[:-1] + '別'
        yield 'full-reason-last-byte-' + str(size), changed, 4
    # Exercise every pairwise precedence with all higher-priority values intact.
    def drift(case, code):
        b = case['binding']
        if code == 1: b['scope'] = 'd' * 64
        elif code == 2: b['hash'] = 'd' * 64
        elif code == 3: b['verification'] = 1
        elif code == 4: b['reason'] = 'tombstone'
        elif code == 5: b['to'] = 0
        elif code == 6: b['citations'][-1]['revision'] = 2
        elif code == 7: b['citations'][0]['hash'] = 'd' * 64
        elif code == 8: b['generation'] = None
        elif code == 9: b['generation_hash'] = None
        else: case['now'] = -2
    for early in range(1, 11):
        for later in range(early + 1, 11):
            case = base(); drift(case, early); drift(case, later)
            yield f'original-precedence-{early}-before-{later}', case, early
    signed = (-(1 << 63), -1, 0, 1, (1 << 63) - 1)
    for now in signed:
        for start in signed:
            for end in (*signed, None):
                case = base(0)
                case['now'] = now; case['current']['from'] = start; case['current']['to'] = end
                case['binding'] = copy.deepcopy(case['current'])
                yield 'full-signed-validity-domain', case, None
    for key in ('to', 'generation', 'generation_hash'):
        case = base(0); case['current'][key] = None; case['binding'] = copy.deepcopy(case['current'])
        case['binding'][key] = '' if key == 'generation_hash' else 0
        yield 'None-distinct-from-Some-zero-' + key, case, {'to': 5, 'generation': 8, 'generation_hash': 9}[key]
    rng = random.Random(0x524556414C494441)
    for _ in range(256):
        case = base(rng.randrange(9))
        for side in ('current', 'binding'):
            value = case[side]
            value['scope'] = rng.choice((None, 'a' * 64, 'b' * 64))
            value['hash'] = rng.choice(('a' * 64, 'b' * 64))
            value['verification'] = rng.randrange(2)
            value['reason'] = rng.choice((None, '退役', '退役' * 180, 'a' * 513))
            value['from'] = rng.choice(signed); value['to'] = rng.choice((*signed, None))
            value['generation'] = rng.choice((None, 0, 7, (1 << 64) - 1))
            value['generation_hash'] = rng.choice((None, 'c' * 64, 'd' * 64))
            for row in value['citations']:
                row['revision'] = rng.randrange(1, 4)
                row['scope'] = value['scope']
                row['hash'] = rng.choice(('a' * 64, 'b' * 64))
        case['now'] = rng.choice(signed)
        yield 'random-original-comparison-domain', case, None


def serialized(case):
    out = bytearray(words(case['now']))
    def emit_text(value):
        raw = text(value); out.extend(words(len(raw))); out.extend(raw)
    def scope(value):
        out.extend(words(scope_tag(value))); emit_text(value or '')
    def optional(value, is_text=False):
        out.extend(words(int(value is not None)))
        if value is not None:
            if is_text: emit_text(value)
            else: out.extend(words(value))
    for value in (case['current'], case['binding']):
        scope(value['scope']); emit_text(value['hash'])
        out.extend(words(value['verification'], int(value['reason'] is not None)))
        emit_text(value['reason'] or ''); out.extend(words(value['from'])); optional(value['to'])
        out.extend(words(len(value['citations'])))
        for row in value['citations']:
            emit_text(row['id']); out.extend(words(row['revision'])); scope(row['scope']); emit_text(row['hash'])
        optional(value['generation']); optional(value['generation_hash'], True)
    return bytes(out)


class Probe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0

    def call(self, raw, state, wanted=REPLY, processed=None, status=None, output_size=49, workspace_size=145):
        before_state = bytes(state)
        buffers = [bytearray(GUARD + bytes(raw) + GUARD),
                   bytearray(GUARD + bytes([0xa5]) * output_size + GUARD),
                   bytearray(GUARD + bytes(state[:workspace_size]) + bytes([0x5a]) * max(0, workspace_size - len(state)) + GUARD)]
        before = [bytes(value) for value in buffers]
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        result = self.function(pointers[0], len(raw), pointers[1], output_size, pointers[2], workspace_size)
        self.calls += 1
        require(result == wanted, f'native result {result}, expected {wanted}')
        require(bytes(buffers[0]) == before[0], 'native mutated borrowed source')
        for i in (1, 2):
            require(buffers[i][:len(GUARD)] == GUARD and buffers[i][-len(GUARD):] == GUARD, 'native crossed canary')
        if result != REPLY:
            require(bytes(buffers[1]) == before[1] and bytes(buffers[2]) == before[2], 'refusal changed output or state')
            require(bytes(state) == before_state, 'caller state changed on refusal')
            return None
        require(buffers[1][len(GUARD) + REPLY:] == before[1][len(GUARD) + REPLY:], 'native changed unused reply suffix')
        require(buffers[2][len(GUARD) + WORKSPACE:] == before[2][len(GUARD) + WORKSPACE:], 'native changed unused workspace suffix')
        version, op, observed, count = struct.unpack_from('<4Q', buffers[1], len(GUARD))
        require(version == 1 and op == struct.unpack_from('<Q', raw, 8)[0], 'reply version/operation differs')
        require(observed <= 10 and (op == 5 or observed == 0), 'reply status outside original closed set')
        if status is not None: require(observed == status, f'original drift {status}, native {observed}')
        if processed is not None: require(count == processed, f'ordered citation progress {count}, expected {processed}')
        state[:] = buffers[2][len(GUARD):len(GUARD) + WORKSPACE]
        return observed


def run(args):
    work = args.report.parent / (args.report.stem + '-work')
    require(not args.report.exists() and not work.exists(), 'leaf ABI output exists')
    work.mkdir(parents=True)
    report = {'schema': 'codex.hia.cognitive-revalidation-abi.v1', 'passed': False,
              'whole_product_qualified': False, 'owner_qualification_passed': False,
              'production_admission': False, 'original_cases': 0, 'native_calls': 0,
              'skipped': 0, 'failed': 0, 'scope': 'Standalone pure leaf; original transaction and full owner gates remain required.'}
    try:
        source = Path(__file__).resolve().parents[1] / 'cognitive_revalidation.hepta'
        bound = {str(p): sha(p.read_bytes()) for p in (source, args.library, Path(__file__).resolve())}
        binary = build_original(work / 'oracle', report)
        corpus = list(cases())
        raw = words(len(corpus)) + b''.join(serialized(case) for _, case, _ in corpus)
        (work / 'original-input.bin').write_bytes(raw)
        result = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=300)
        (work / 'original-output.bin').write_bytes(result.stdout)
        (work / 'original.stderr').write_bytes(result.stderr)
        require(result.returncode == 0 and len(result.stdout) == 8 * len(corpus), 'original Rust evaluation failed')
        expected = struct.unpack('<' + 'Q' * len(corpus), result.stdout)
        report['original_input_sha256'] = sha(raw)
        report['original_output_sha256'] = sha(result.stdout)
        report['logical_input_bytes'] = len(raw)
        probe = Probe(args.library)
        coverage = []
        for (label, case, anchor), answer in zip(corpus, expected, strict=True):
            if anchor is not None: require(anchor == answer, 'independent original semantic anchor differs: ' + label)
            state = bytearray(WORKSPACE)
            for raw_frame, processed in frames(case):
                final = struct.unpack_from('<Q', raw_frame, 8)[0] == 5
                probe.call(raw_frame, state, processed=processed, status=answer if final else 0)
            coverage.append({'label': label, 'original_status': answer})
            report['original_cases'] += 1
        report['native_calls'] = probe.calls
        report['coverage'] = coverage
        malformed = []
        small = list(frames(base(1)))
        initial = small[0][0]
        for name, raw in [('source-short', initial[:-1]), ('source-long', initial + b'\0')]:
            probe.call(raw, bytearray(WORKSPACE), wanted=INVALID); malformed.append(name)
        for offset, value in [(0, 0), (8, 6), (24, 2), (88, 2), (152, 2), (184, 1)]:
            raw = bytearray(initial); raw[offset:offset + 8] = words(value)
            probe.call(raw, bytearray(WORKSPACE), wanted=INVALID); malformed.append('invalid-header-' + str(offset))
        raw = bytearray(initial); raw[104:112] = words(1)
        probe.call(raw, bytearray(WORKSPACE), wanted=INVALID); malformed.append('absent-valid-to-carries-value')
        for output_size, workspace_size in [(31, 128), (32, 127), (0, 0)]:
            probe.call(initial, bytearray(WORKSPACE), wanted=SHORT, output_size=output_size, workspace_size=workspace_size)
            malformed.append('short-borrowed-capacity')
        state = bytearray(WORKSPACE); state[-1] = 1
        probe.call(initial, state, wanted=INVALID); malformed.append('nonzero-initial-state')
        state = bytearray(WORKSPACE)
        for index, (original, processed) in enumerate(small):
            op = struct.unpack_from('<Q', original, 8)[0]
            if op != 5:
                probe.call(frame(5), bytearray(state), wanted=INVALID)
                malformed.append('premature-finish-phase-' + str(op))
            if op == 1:
                broken = bytearray(original); broken[16:24] = words(7)
                probe.call(broken, bytearray(state), wanted=INVALID)
                malformed.append('wrong-field-code')
            if op == 2:
                for offset, value in [(16, struct.unpack_from('<Q', original, 16)[0] + 1), (24, 0), (24, 513), (32, 1), (1088, 1)]:
                    broken = bytearray(original); broken[offset:offset + 8] = words(value)
                    probe.call(broken, bytearray(state), wanted=INVALID); malformed.append('invalid-chunk-' + str(offset))
                probe.call(frame(3), bytearray(state), wanted=INVALID); malformed.append('premature-field-end')
            if op == 4:
                broken = bytearray(original); broken[16:24] = words(1)
                probe.call(broken, bytearray(state), wanted=INVALID); malformed.append('citation-index-gap')
            probe.call(original, state, processed=processed, status=0)
        for op in range(6):
            probe.call(frame(op), bytearray(state), wanted=INVALID); malformed.append('closed-state-operation-' + str(op))
        left = base(2); right = base(1); right['binding']['citations'][0]['hash'] = 'd' * 64
        states = [bytearray(WORKSPACE), bytearray(WORKSPACE)]
        streams = [iter(frames(left)), iter(frames(right))]
        active = [True, True]
        while any(active):
            for i in range(2):
                if not active[i]: continue
                try: raw_frame, processed = next(streams[i])
                except StopIteration: active[i] = False; continue
                final = struct.unpack_from('<Q', raw_frame, 8)[0] == 5
                probe.call(raw_frame, states[i], processed=processed, status=(0 if i == 0 else 7) if final else 0)
        def simultaneous(case, answer):
            local = Probe(args.library); state = bytearray(WORKSPACE)
            for raw_frame, processed in frames(case):
                local.call(raw_frame, state, processed=processed,
                           status=answer if struct.unpack_from('<Q', raw_frame, 8)[0] == 5 else 0)
            return local.calls
        with ThreadPoolExecutor(max_workers=2) as executor:
            report['concurrent_native_calls'] = sum(executor.map(lambda pair: simultaneous(*pair), [(left, 0), (right, 7)]))
        report['malformed_vectors'] = malformed
        report['malformed_count'] = len(malformed)
        report['independent_workspace_interleaving_passed'] = True
        report['native_calls'] = probe.calls + report['concurrent_native_calls']
        report['source_and_library'] = bound
        require(all(sha(Path(p).read_bytes()) == digest for p, digest in bound.items()), 'source or ELF changed during differential')
        report['passed'] = True
    except BaseException:
        report['failed'] += 1
        report['error'] = traceback.format_exc()
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('passed', 'original_cases', 'native_calls', 'failed', 'skipped')}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    raise SystemExit(run(parser.parse_args()))
