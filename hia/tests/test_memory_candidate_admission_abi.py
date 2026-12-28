"""Check bounded native inclusion, exact buffers and original Rust oracle replies."""
import argparse
import ctypes
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_FIXTURE_SHA256 = '2117a9bd2d5a52a49823a436a4e0ddcc1a1e5a6ec1063fbf37c495fb797caca7'
ORIGINAL_PROOF_SHA256 = '9f3e87b18000a817b80c1ea9a028168dd00cb31eca14b97c2e03d146fe188f4f'

INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64 = (1 << 64) - 1
GUARD = bytes(range(1, 34))


def require(value, message):
    if not value:
        raise AssertionError(message)


def encode(words):
    return struct.pack(f"<{len(words)}Q", *(value & U64 for value in words))


def cases():
    signed = (-(1 << 63), -(1 << 63) + 1, -1, 0, 1, (1 << 63) - 2, (1 << 63) - 1)
    unsigned = (0, 1, (1 << 32) - 1, 1 << 32, 1 << 63, U64)
    cross = [(score, risk) for score, risk in itertools.product(signed, unsigned)]
    values = []
    for floor, limit in itertools.product(signed, unsigned):
        values.append((floor, limit, cross))
    rng = random.Random(0x41444D495353494F)
    for count in (0, 1, 2, 3, 31, 127, 255, 511, 512):
        values.extend((floor, limit, [(floor, limit)] * count)
                      for floor, limit in ((0, 0), (-(1 << 63), U64), ((1 << 63) - 1, 1)))
    for index in range(96):
        count = (0, 1, 2, 31, 127, 511, 512)[index % 7]
        floor = rng.randrange(-(1 << 63), 1 << 63)
        limit = rng.getrandbits(64)
        rows = [(rng.randrange(-(1 << 63), 1 << 63), rng.getrandbits(64)) for _ in range(count)]
        if count:
            rows[0] = (floor, limit)
            rows[-1] = (floor, limit ^ 1)
        values.append((floor, limit, rows))
    values.append((10, 7, [(10, 8), (9, 0), (10, 7), (11, 7), (10, 8)]))
    return values


def input_words(case):
    floor, limit, rows = case
    return [1, len(rows), floor & U64, limit, *(value & U64 for row in rows for value in row)]


def reference_reply(case):
    floor, limit, rows = case
    masks = [0 if score < floor else 1 if risk > limit else 3 for score, risk in rows]
    return [1, len(rows), sum(mask != 0 for mask in masks), sum(mask == 3 for mask in masks), *masks]


class Probe:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.function = getattr(self.library, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.calls = 0

    def call(self, source, expected, capacity, workspace, fill):
        buffers = [bytearray(GUARD + body + GUARD) for body in
                   (source, bytes([fill]) * capacity, bytes([fill ^ 0xFF]) * workspace)]
        before = [bytes(value) for value in buffers]
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value) for value in buffers]
        pointers = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        result = self.function(pointers[0], len(source), pointers[1], capacity, pointers[2], workspace)
        self.calls += 1
        require(result == (len(expected) if isinstance(expected, bytes) else expected), "native return")
        require(bytes(buffers[0]) == before[0], "all source bytes and guards unchanged")
        require(bytes(buffers[2]) == before[2], "all workspace bytes and guards unchanged")
        desired = bytearray(before[1])
        if isinstance(expected, bytes):
            desired[len(GUARD):len(GUARD) + len(expected)] = expected
        require(buffers[1] == desired, "complete result, tail and guards; invalid request has no write")


def bind_input(bindings, path, expected=None):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    require(expected is None or actual == expected, 'fixed input bytes differ: ' + str(path))
    require(str(path) not in bindings or bindings[str(path)] == actual,
            'an admitted input changed before reuse: ' + str(path))
    bindings[str(path)] = actual
    return raw


def original_function(raw, name):
    marker = ('pub(crate) fn ' + name + "<'a>(").encode()
    require(raw.count(marker) == 1, 'one original predicate definition required: ' + name)
    start = raw.index(marker)
    first = raw.index(b'{', start)
    depth, end = 1, first + 1
    while depth:
        require(end < len(raw) and end - start < 4096, 'bounded original predicate body')
        depth += (raw[end] == ord('{')) - (raw[end] == ord('}'))
        end += 1
    return raw[start:end]


def compile_original_references(args, report, bindings):
    fixture = ROOT / 'hia/tests/fixtures/memory_candidate_admission_original.rs'
    proof_path = ROOT / 'hia/tests/fixtures/memory_candidate_admission_original.json'
    fixture_raw = bind_input(bindings, fixture, ORIGINAL_FIXTURE_SHA256)
    proof = json.loads(bind_input(bindings, proof_path, ORIGINAL_PROOF_SHA256))
    require(proof['schema'] == 'codex.hia.memory-admission.original-rust-reference.v1'
            and proof['fixture']['path'] == fixture.relative_to(ROOT).as_posix()
            and proof['fixture']['bytes'] == len(fixture_raw)
            and proof['fixture']['sha256'] == ORIGINAL_FIXTURE_SHA256,
            'original reference projection proof differs')
    current_path = ROOT / 'codex-rs/hepta-memory-retrieval/src/generation_bound.rs'
    current_raw = bind_input(bindings, current_path)
    names = ['score_admitted_entries', 'risk_admitted_entries']
    require([row['name'] for row in proof['exact_functions']] == names,
            'both original predicates required in original order')
    for row in proof['exact_functions']:
        body = original_function(fixture_raw, row['name'])
        require(len(body) == row['bytes'] and hashlib.sha256(body).hexdigest() == row['sha256']
                and original_function(current_raw, row['name']) == body,
                'reference predicate no longer equals the actual retained Rust predicate: ' + row['name'])
    directory = args.report.parent / (args.report.stem + '-original-rust')
    require(not directory.exists(), 'new original-reference output required')
    directory.mkdir(mode=0o700)
    builds = report['original_reference_build'] = []
    env = dict(os.environ, RUSTUP_TOOLCHAIN='1.96.0', CARGO_NET_OFFLINE='true')

    def command(name, argv, timeout):
        stdout, stderr = directory / (name + '.stdout'), directory / (name + '.stderr')
        row = {'name': name, 'argv': argv, 'timeout_seconds': timeout,
               'attempts': 1, 'exit_code': None}
        builds.append(row)
        try:
            with stdout.open('xb') as so, stderr.open('xb') as se:
                try:
                    completed = subprocess.run(argv, env=env, stdout=so, stderr=se, timeout=timeout)
                    row['exit_code'] = completed.returncode
                finally:
                    so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
        finally:
            for label, path in [('stdout', stdout), ('stderr', stderr)]:
                raw = bind_input(bindings, path)
                row[label] = {'path': str(path), 'bytes': len(raw),
                              'sha256': hashlib.sha256(raw).hexdigest()}
        require(type(row['exit_code']) is int and row['exit_code'] == 0,
                'original Rust reference command failed: ' + name)
        return stdout.read_bytes()

    launcher = shutil.which('rustc')
    require(launcher is not None, 'installed original Rust 1.96.0 compiler required')
    bind_input(bindings, Path(launcher))
    sysroot = command('rust-sysroot', [launcher, '--print', 'sysroot'], 30).decode().splitlines()
    require(len(sysroot) == 1 and Path(sysroot[0]).is_absolute(), 'one actual Rust sysroot required')
    compiler = (Path(sysroot[0]) / 'bin/rustc').resolve(strict=True)
    bind_input(bindings, compiler)
    version = command('rust-version', [str(compiler), '--version'], 30)
    require(version.startswith(b'rustc 1.96.0 '), 'original pinned Rust version differs')
    report['original_reference_compiler'] = {'path': str(compiler),
        'sha256': bindings[str(compiler)], 'version': version.decode().strip()}
    references = []
    for level in (0, 3):
        output = directory / ('original_predicates_O' + str(level))
        command('compile-O' + str(level), [str(compiler), '--edition=2024', '-C',
                'opt-level=' + str(level), '-C', 'overflow-checks=on', str(fixture), '-o', str(output)], 120)
        raw = bind_input(bindings, output)
        report.setdefault('built_original_reference_binaries', []).append({
            'opt_level': level, 'path': str(output), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()})
        references.append(output)
    report['original_reference_projection'] = proof
    return references


def select_native_inputs(args, report, bindings):
    bind_input(bindings, Path(__file__).resolve())
    if args.library_dir is None:
        args.library = args.library.resolve(strict=True)
        report['development_scope'] = 'Isolated existing library; no complete build or product admission.'
        return False
    require(args.symbol == 'f0' and not args.reference,
            'current-locked fixes the namespaced symbol and builds both original Rust references')
    directory = args.library_dir.resolve(strict=True)
    source = ROOT / 'hia/memory_candidate_admission.hepta'
    for path in (source, ROOT / 'codex-rs/utils/hia-native/src/memory_candidate_admission.rs',
                 ROOT / 'codex-rs/utils/hia-native/src/borrowed.rs',
                 ROOT / 'hia/tests/test_network_host_abi.py',
                 ROOT / 'hia/tests/toolchain_identity.py'):
        bind_input(bindings, path)
    from test_network_host_abi import native_inputs
    native_inputs(directory / 'network_host.so', ROOT / 'hia/network_host.hepta',
                  args.build_profile, report)
    build_path = directory / 'build.json'
    build = json.loads(bind_input(bindings, build_path, report['inputs'][str(build_path)]))
    component = build['modules']['memory_candidate_admission']
    args.library = directory / 'libcodex_hia_memory_candidate_admission.so'
    bind_input(bindings, source, component['source_sha256'])
    bind_input(bindings, args.library, component['codex_link_abi']['library_sha256'])
    args.symbol = 'codex_hia_memory_candidate_admission'
    report['public_native_symbol'] = args.symbol
    return True


def run(args):
    require(not args.report.exists(), "new report only")
    report = {"schema": "hepta.memory-candidate-admission.actual-native-differential.v1",
              "passed": False, "full_crate_executed": False, "product_qualified": False,
              "current74_registered": False, "retries": 0, "skips": 0}
    args = argparse.Namespace(**vars(args))
    args.report = args.report.resolve()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    bindings = {}
    complete_build_admitted = False
    try:
        complete_build_admitted = select_native_inputs(args, report, bindings)
        require(len(args.reference) in (0, 2), 'zero or two original reference binaries required')
        if not args.reference:
            args.reference = compile_original_references(args, report, bindings)
        for path in [args.library, *args.reference]:
            bind_input(bindings, path)
        data = cases()
        text_input = ("\n".join(" ".join(str(value) for value in input_words(case)) for case in data) + "\n").encode()
        expected = [reference_reply(case) for case in data]
        original_outputs = []
        for program in args.reference:
            value = subprocess.run([str(program)], input=text_input, capture_output=True, timeout=30)
            require(value.returncode == 0 and value.stderr == b"", "original Rust reference execution")
            rows = [[int(word) for word in row.split()] for row in value.stdout.decode().splitlines()]
            require(rows == expected, "original Rust predicates, independent integer reference and case order")
            original_outputs.append({"path": str(program), "exit_code": value.returncode,
                                     "output_bytes": len(value.stdout), "sha256": hashlib.sha256(value.stdout).hexdigest()})
        report["oracle"] = "original Rust predicates at O0/O3" if len(original_outputs) == 2 else "Python predicate reference only"
        report["original_rust_reference_executed"] = len(original_outputs) == 2
        report["original_reference_outputs"] = original_outputs
        probe = Probe(args.library, args.symbol)
        for case, words in zip(data, expected):
            source = encode(input_words(case))
            output = encode(words)
            probe.call(source, output, len(output), 0, 0xA5)
            probe.call(source, output, len(output) + 19, 37, 0x5A)
            probe.call(source, SHORT, len(output) - 1, 13, 0xCC)
        malformed = []
        sample = encode(input_words((0, 1, [(0, 1), (-1, U64), (1, 0)])))
        malformed.extend(sample[:length] for length in range(len(sample)))
        malformed.extend((sample + b"\0", sample + b"\0" * 8))
        for index, bad_values in ((0, (0, 2, U64)), (1, (0, 2, 4, 513, 1 << 32, U64))):
            for value in bad_values:
                changed = input_words((0, 1, [(0, 1), (-1, U64), (1, 0)]))
                changed[index] = value
                malformed.append(encode(changed))
        maximum = encode(input_words((0, 0, [(0, 0)] * 512)))
        malformed.extend((maximum[:-1], maximum[:-8], maximum + b"\0"))
        for source in malformed:
            probe.call(source, INVALID, 0, 0, 0xA5)
            probe.call(source, INVALID, 4128 + 19, 37, 0x5A)
        require(len(data) == 166 and len(malformed) == 94 and probe.calls == 686,
                'complete original raw cases and native-call population required')
        report.update(passed=True, valid_cases=len(data), malformed_cases=len(malformed),
                      native_calls=probe.calls, full_buffers_checked=True,
                      source_and_workspace_unchanged=True, both_populations_and_order_exact=True,
                      case_input_bytes=len(text_input), case_input_sha256=hashlib.sha256(text_input).hexdigest())
    except BaseException:
        report['error'] = traceback.format_exc()
    finally:
        errors = []
        try:
            require(all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
                        for path, digest in bindings.items()), 'retained raw/reference inputs changed')
        except BaseException:
            errors.append(traceback.format_exc())
        if 'inputs' in report:
            try:
                from test_network_host_abi import recheck_inputs
                require(recheck_inputs(report), 'complete current native build inputs changed')
            except BaseException:
                errors.append(traceback.format_exc())
        else:
            report['inputs'] = bindings
        report['retained_inputs'] = bindings
        report['postflight_errors'] = errors
        report['inputs_unchanged'] = bool(bindings) and not errors
        report['passed'] = report['passed'] and report['inputs_unchanged']
        report['current_locked_admitted'] = complete_build_admitted
        report['production_admission'] = (report['passed'] and complete_build_admitted
                                          and report.get('original_rust_reference_executed') is True)
        with args.report.open('x') as file:
            json.dump(report, file, indent=2); file.write('\n')
            file.flush(); os.fsync(file.fileno())
        print(json.dumps(report), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    libraries = parser.add_mutually_exclusive_group(required=True)
    libraries.add_argument('--library', type=Path)
    libraries.add_argument('--library-dir', type=Path)
    parser.add_argument('--build-profile', choices=('current-locked',), default='current-locked')
    parser.add_argument('--symbol', default='f0')
    parser.add_argument('--reference', type=Path, action='append', default=[])
    parser.add_argument('--report', type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
