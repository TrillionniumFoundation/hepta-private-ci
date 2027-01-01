#!/usr/bin/env python3
"""Only the API31 target/CRT/guard correction. Synthetic SDK routing; no SDK build."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
P = argparse.ArgumentParser(description=__doc__)
P.add_argument('--builder', type=Path, required=True)
P.add_argument('--original', type=Path, required=True)
P.add_argument('--historical', type=Path, required=True)
P.add_argument('--out', type=Path, required=True)
A = P.parse_args()
OUT = A.out.resolve()
OUT.mkdir(parents=True, exist_ok=False)


def ident(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


OLD_RAW = A.original.read_bytes()
NEW_RAW = A.builder.read_bytes()
assert hashlib.sha256(OLD_RAW).hexdigest() == '5fb37e4169583811667c1f73d227728e8fd4318b829edbfbd3ba1caa1897938d'
assert hashlib.sha256(NEW_RAW).hexdigest() == '1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791'
M = module(A.builder, 'api31_tested_builder')
HRAW = A.historical.read_bytes()
H = json.loads(HRAW)
assert M.git_blob(HRAW) == M.HISTORICAL_GIT
SOURCES = [ident(p) for p in (A.builder, A.original, A.historical, Path(__file__))]
CHANGES = [
    (b'TARGET = "aarch64-none-linux-android21"', b'TARGET = "aarch64-none-linux-android31"'),
    (b'"usr/lib/aarch64-linux-android/21"', b'"usr/lib/aarch64-linux-android/31"'),
    (b'"original API21 startup object: "', b'"original API31 startup object: "'),
    (b'__ANDROID_API__ != 21', b'__ANDROID_API__ != 31'),
    (b'#error Real Android AArch64 API21 target required', b'#error Real Android AArch64 API31 target required'),
]
COMMANDS = []
CC = Path(shutil.which('cc')).resolve()
CC_ID = ident(CC)
GUARDS = [n.value.value for n in ast.walk(ast.parse(NEW_RAW))
          if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'guard' for t in n.targets)
          and isinstance(n.value, ast.Constant) and isinstance(n.value.value, bytes)]
assert len(GUARDS) == 1
# Only test the preprocessor target branch here. Real JNI headers/ABI are for the actual NDK build.
GUARD = b'\n'.join(line for line in GUARDS[0].splitlines() if not line.startswith(b'#include')) + b'\n'


def preprocess(api, arch=True, android=True):
    argv = [str(CC), '-E', '-P', '-x', 'c', '-U__aarch64__', '-U__ANDROID__', '-U__ANDROID_API__']
    if arch:
        argv += ['-D__aarch64__=1']
    if android:
        argv += ['-D__ANDROID__=1']
    argv += ['-D__ANDROID_API__=' + str(api), '-']
    p = subprocess.run(argv, input=GUARD, capture_output=True, timeout=10)
    index = len(COMMANDS) + 1
    out, err = OUT / ('preprocess-%02d.stdout' % index), OUT / ('preprocess-%02d.stderr' % index)
    out.write_bytes(p.stdout)
    err.write_bytes(p.stderr)
    COMMANDS.append({'argv': argv, 'returncode': p.returncode, 'stdout': ident(out), 'stderr': ident(err)})
    return p


class Api31Correction(unittest.TestCase):
    def test_only_five_api21_to_api31_replacements(self):
        expected = OLD_RAW
        for old, new in CHANGES:
            self.assertEqual(expected.count(old), 1)
            expected = expected.replace(old, new)
        self.assertEqual(NEW_RAW, expected)
        self.assertEqual(M.TARGET, 'aarch64-none-linux-android31')

    def test_old_api21_descriptor_rejected_before_any_input_read(self):
        d = dict(schema=M.SCHEMA, sdk_build=M.SDK_BUILD, target='aarch64-none-linux-android21',
                 model_sha256=M.STEM, phone_head_sha256=M.HEAD)
        with mock.patch.object(M, 'file_identity', side_effect=AssertionError('unexpected input read')):
            with self.assertRaisesRegex(M.Refused, 'descriptor fixed build identity'):
                M.verify_descriptor(d)

    def route(self, fault=None):
        """Synthetic identities isolate path selection and unchanged hash/size refusal logic."""
        seen = []
        with tempfile.TemporaryDirectory(dir=OUT, prefix='route-') as td:
            root = Path(td)
            paths = {'android_sysroot': root / 'sysroot', 'android_clang': root / 'clang',
                     'android_ld': root / 'ld.lld', 'jni_header': root / 'jni.h', 'qnn_headers': root / 'QNN'}
            runtime = {name: root / 'runtime' / name for _, name, _, _ in M.RUNTIME_PINS}
            rows = {}
            for role, old in [('android_clang', 'clang'), ('android_ld', 'lld')]:
                rows[paths[role]] = H['external_arm64_tool_pins'][old]
            rows[paths['jni_header']] = {'bytes': 1, 'sha256': H['jni_header_sha256']}
            for item in H['qnn_headers']:
                rows[paths['qnn_headers'] / item['path']] = item
            for api in ('21', '31'):
                for name in ('crtbegin_so.o', 'crtend_so.o'):
                    rows[paths['android_sysroot'] / 'usr/lib/aarch64-linux-android' / api / name] = H['external_arm64_tool_pins'][name]
            for _, name, size, digest in M.RUNTIME_PINS:
                rows[runtime[name]] = {'bytes': size, 'sha256': digest}
            rows[A.historical] = ident(A.historical)

            def fake_identity(path):
                path = Path(path)
                seen.append(str(path))
                if '/31/' in str(path):
                    if fault == 'missing':
                        raise M.Refused('synthetic API31 object absent')
                    row = dict(rows[path])
                    if fault == 'begin-sha' and path.name == 'crtbegin_so.o':
                        row['sha256'] = '0' * 64
                    if fault == 'begin-size' and path.name == 'crtbegin_so.o':
                        row['bytes'] += 1
                    if fault == 'end-sha' and path.name == 'crtend_so.o':
                        row['sha256'] = '0' * 64
                else:
                    row = rows[path]
                return {'path': str(path), 'resolved_path': str(path), 'bytes': row['bytes'], 'sha256': row['sha256']}

            def fake_bytes(path, *unused):
                path = Path(path)
                if path == A.historical:
                    return HRAW
                if path.name == 'QnnSdkBuildId.h':
                    return M.SDK_BUILD.encode()
                domain = next(domain for domain, name, _, _ in M.RUNTIME_PINS if name == path.name)
                raw = bytearray(64)
                raw[:7] = b'\x7fELF' + bytes([2 if domain == 'arm64' else 1, 1, 1])
                struct.pack_into('<HH', raw, 16, 3, 183 if domain == 'arm64' else 164)
                return bytes(raw)

            with mock.patch.object(M, 'file_identity', side_effect=fake_identity), mock.patch.object(M, 'regular_bytes', side_effect=fake_bytes):
                value = M.known_input_checks(paths, runtime, A.historical)
            self.assertFalse(any('/21/' in x for x in seen))
            self.assertEqual(len([x for x in value['matched'] if x['role'] == 'android_crt']), 2)
            return value

    def test_only_api31_objects_are_selected_with_original_pins(self):
        self.route()

    def test_missing_api31_does_not_fallback_to_api21(self):
        with self.assertRaisesRegex(M.Refused, 'synthetic API31 object absent'):
            self.route('missing')

    def test_changed_api31_begin_sha_refused(self):
        with self.assertRaisesRegex(M.Refused, 'original API31 startup object: crtbegin_so.o'):
            self.route('begin-sha')

    def test_changed_api31_begin_size_refused(self):
        with self.assertRaisesRegex(M.Refused, 'original API31 startup object: crtbegin_so.o'):
            self.route('begin-size')

    def test_changed_api31_end_sha_refused(self):
        with self.assertRaisesRegex(M.Refused, 'original API31 startup object: crtend_so.o'):
            self.route('end-sha')

    def test_preprocessor_accepts_android_aarch64_api31(self):
        self.assertEqual(preprocess(31).returncode, 0)

    def test_preprocessor_rejects_api21(self):
        self.assertNotEqual(preprocess(21).returncode, 0)

    def test_preprocessor_rejects_api30(self):
        self.assertNotEqual(preprocess(30).returncode, 0)

    def test_preprocessor_rejects_non_aarch64(self):
        self.assertNotEqual(preprocess(31, arch=False).returncode, 0)

    def test_preprocessor_rejects_non_android(self):
        self.assertNotEqual(preprocess(31, android=False).returncode, 0)


started = time.time_ns()
suite = unittest.defaultTestLoader.loadTestsFromTestCase(Api31Correction)
result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
unchanged = all(ident(row['path']) == row for row in SOURCES) and ident(CC) == CC_ID
report = {'schema': 'hepta.android31.crt-target-host-correction.v1', 'passed': result.wasSuccessful() and unchanged,
          'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
          'scope': 'Only the target/CRT-directory/compile-guard correction; synthetic SDK identity routing and actual HOST preprocessing.',
          'source_inputs': SOURCES, 'source_inputs_unchanged': unchanged, 'host_preprocessor': CC_ID,
          'commands': COMMANDS, 'started_unix_ns': started, 'finished_unix_ns': time.time_ns(),
          'synthetic_sdk_identity_fixtures': True, 'android_compiler_invocations': 0, 'qnn_runtime_calls': 0,
          'phone_calls': 0, 'actual_sdk_capture': False, 'actual_android_link': False, 'old_43_host_cases_repeated': False}
(OUT / 'RESULT.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps({'passed': report['passed'], 'tests': result.testsRun, 'result': ident(OUT / 'RESULT.json')}))
sys.exit(0 if report['passed'] else 1)
