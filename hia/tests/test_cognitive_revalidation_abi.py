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
QUALIFICATION_PATHS = (
    'codex-rs/hepta-memory/src/cognitive_model.rs',
    'codex-rs/hepta-memory/src/cognitive_retrieval.rs',
    'codex-rs/hepta-memory/src/cognitive_revalidation_native.rs',
    'codex-rs/hepta-memory/src/cognitive_revalidation_native_tests.rs',
    'codex-rs/hepta-memory/src/cognitive_revalidation_owner_tests.rs',
    'codex-rs/hepta-memory/src/cognitive_store.rs',
    'codex-rs/hepta-memory/src/cognitive_test_support.rs',
    'codex-rs/utils/hia-native/src/borrowed.rs',
    'codex-rs/utils/hia-native/src/revalidation.rs',
    'hia/cognitive_revalidation.hepta',
    'hia/tests/cognitive_revalidation_original.py',
    'hia/tests/fixtures/cognitive_revalidation/cognitive_model.rs.txt',
    'hia/tests/fixtures/cognitive_revalidation/cognitive_retrieval.rs.txt',
    'hia/tests/fixtures/cognitive_revalidation/original.json',
    'hia/tests/native_archive_admission.py',
    'hia/tests/native_elf_naming_admission.py',
    'hia/tests/native_elf_remainders_admission.py',
    'hia/tests/native_elf_shared_admission.py',
    'hia/tests/native_producer_admission.py',
    'hia/tests/test_cognitive_revalidation_abi.py',
    'hia/tests/test_network_host_abi.py',
    'hia/tests/toolchain_identity.py',
)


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


def select_library(args, source, report):
    if args.library_dir is None:
        report['library_mode'] = 'standalone-unadmitted'
        report['entry_symbol'] = 'f0'
        return args.library.resolve(strict=True), 'f0'
    require(args.build_profile == 'current-locked', 'leaf requires the exact current build profile')
    from test_network_host_abi import native_inputs
    directory = args.library_dir.resolve(strict=True)
    native_inputs(directory / 'network_host.so', source.parent / 'network_host.hepta',
                  args.build_profile, report)
    build = json.loads((directory / 'build.json').read_bytes())
    component = build['modules']['cognitive_revalidation']
    link = component['codex_link_abi']
    symbol = 'codex_hia_cognitive_revalidation'
    require(component['source_sha256'] == sha(source.read_bytes()),
            'revalidation source differs from the admitted build')
    require(link['symbol'] == symbol and link['defined_symbols'] == [symbol]
            and link['undefined_symbols'] == [] and link['library'] == 'lib' + symbol + '.so',
            'revalidation namespaced entry differs from the admitted build')
    library = directory / ('lib' + symbol + '.so')
    require(link['library_sha256'] == sha(library.read_bytes()),
            'revalidation library differs from the admitted build')
    report['library_mode'] = 'current-locked-namespaced'
    report['entry_symbol'] = symbol
    report['requested_build_profile'] = args.build_profile
    report['current_build_admission_passed'] = True
    report['production_admission'] = True
    report['scope'] = 'Pure leaf with the complete current native build admitted; original transaction and full owner gates remain required.'
    return library, symbol


class Probe:
    def __init__(self, library, symbol='f0'):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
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
        root = source.parent.parent
        contract_path = source.with_suffix('.buffer_contract.json')
        contract = json.loads(contract_path.read_bytes())
        require(sha(source.read_bytes()) == contract['source_sha256'], 'kernel contract differs')
        admitted = {str(contract_path): sha(contract_path.read_bytes())}
        require([row['path'] for row in contract['qualification_inputs']] == list(QUALIFICATION_PATHS),
                'qualification inputs are missing, reordered or duplicated')
        for row in contract['qualification_inputs']:
            relative = Path(row['path'])
            require(not relative.is_absolute() and '..' not in relative.parts, 'bounded qualification input')
            path = (root / relative).resolve(strict=True)
            require(path.is_relative_to(root), 'qualification source escaped repository')
            data = path.read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            require(len(data) == row['bytes'] and sha(data) == row['sha256'] and blob == row['git_blob'], 'current qualification source differs: ' + row['path'])
            admitted[str(path)] = row['sha256']
        report.setdefault('inputs', {}).update(admitted)

        library, symbol = select_library(args, source, report)
        bound = {**admitted, **{str(p): sha(p.read_bytes()) for p in (source, library, Path(__file__).resolve())}}
        binaries = build_original(work / 'oracle', report, args.rustc)
        corpus = list(cases())
        raw = words(len(corpus)) + b''.join(serialized(case) for _, case, _ in corpus)
        (work / 'original-input.bin').write_bytes(raw)
        outputs = {}
        for name, binary in binaries.items():
            result = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=300)
            (work / ('original-' + name + '-output.bin')).write_bytes(result.stdout)
            (work / ('original-' + name + '.stderr')).write_bytes(result.stderr)
            require(result.returncode == 0 and len(result.stdout) == 8 * len(corpus), 'original Rust evaluation failed: ' + name)
            outputs[name] = result.stdout
        require(outputs['checked'] == outputs['optimized'], 'original O0/O3 answers differ')
        expected = struct.unpack('<' + 'Q' * len(corpus), outputs['checked'])
        report['original_input_sha256'] = sha(raw)
        report['original_output_sha256'] = sha(outputs['checked'])
        report['logical_input_bytes'] = len(raw)
        report['original_profiles'] = ['O0-overflow-yes', 'O3-overflow-no']
        probe = Probe(library, symbol)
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
            local = Probe(library, symbol); state = bytearray(WORKSPACE)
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
        if args.library_dir is not None:
            from test_network_host_abi import recheck_inputs
            require(recheck_inputs(report), 'native build inputs changed during ABI qualification')
            report['native_inputs_unchanged'] = True
        require(all(sha(Path(path).read_bytes()) == digest for path, digest in report['inputs'].items()),
                'original compiler, generated harness or current inputs changed')
        report['passed'] = True
    except BaseException:
        report['failed'] += 1
        report['error'] = traceback.format_exc()
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('passed', 'original_cases', 'native_calls', 'failed', 'skipped')}))
    return 0 if report['passed'] else 1


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--library', type=Path,
                       help='Standalone f0 differential; no complete build admission.')
    group.add_argument('--library-dir', type=Path,
                       help='Complete current native build, using the exact namespaced module.')
    parser.add_argument('--build-profile', default='current-locked', choices=('current-locked',))
    parser.add_argument('--rustc', type=Path, help='Exact original compiler; environment/PATH remains compatible for standalone use.')
    parser.add_argument('--report', required=True, type=Path)
    return parser.parse_args(argv)


if __name__ == '__main__':
    raise SystemExit(run(parse_args()))
