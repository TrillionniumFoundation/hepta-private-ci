"""Fixed saved-byte route comparison contract; import performs no native work."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import stat
import sys

CAPSULE_PIN = {'bytes': 150421, 'sha256': '8b90c36f6200f88d00eb75a3153436a6006b9a59537da506e119a5ea87d66095'}
BODY_PIN = {'bytes': 6272, 'sha256': 'ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac'}
ELF_PIN = {'bytes': 22224, 'sha256': '4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2'}
CLOSURE_PIN = {'bytes': 76439, 'sha256': '50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7'}
ENTRY = 'q16_cell_index_bounded_v2'
SIGNATURES = {ENTRY: {'abi': 'hepta.hia.agent.borrowed-byte-snapshots.v1',
    'max_buffer_bytes': 33312, 'params': ['readbuf', 'readbuf', 'u32', 'u32'], 'returns': ['u32']}}
FOREIGN = ((ENTRY, 33312),)
ARM_NAMES = ('single88', 'batch88')
RESULT_CAP = {'single88': 65536, 'batch88': 1048576}
WRITE_CAP = 12 << 20
RUNTIME_PROFILE_ID = 'linux-x86_64-cpython3144-gil-native-route-only-v1'
RUNTIME_VERSION = '3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]'
RUNTIME_EXE = '/usr/bin/python3.14'
RUNTIME_EXE_PIN = {'bytes': 7477160, 'sha256': '52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'}


class Rejected(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Rejected(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def parse(raw):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            need(k not in out, 'DUPLICATE_JSON_KEY')
            out[k] = v
        return out
    def bad_constant(value):
        raise Rejected('NONFINITE_JSON')
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)


def read_exact(path, expected, io, owner_uid=None):
    path = Path(path)
    io['reads_attempted'] = io.get('reads_attempted', 0) + 1
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_uid == (os.geteuid() if owner_uid is None else owner_uid) and
             not before.st_mode & 0o022 and before.st_size == expected['bytes'], 'READ_FILE_IDENTITY')
        chunks, total = [], 0
        while total <= expected['bytes']:
            block = os.read(fd, min(65536, expected['bytes'] + 1 - total))
            if not block:
                break
            total += len(block)
            io['read_bytes_returned'] = io.get('read_bytes_returned', 0) + len(block)
            chunks.append(block)
        raw = b''.join(chunks)
        io['reads_returned'] = io.get('reads_returned', 0) + 1
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'READ_CHANGED')
        need(pin(raw) == expected, 'READ_PIN')
        io['reads_validated'] = io.get('reads_validated', 0) + 1
        return raw
    finally:
        os.close(fd)


def runtime_gate(io):
    need(sys.platform == 'linux' and os.uname().machine == 'x86_64', 'PLATFORM')
    need(sys.implementation.name == 'cpython' and tuple(sys.version_info[:3]) == (3, 14, 4) and
         sys.version == RUNTIME_VERSION and getattr(sys, '_is_gil_enabled', lambda: False)() is True,
         'PYTHON_EXACT_RUNTIME314')
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.no_site, 'PARENT_FLAGS')
    need(not [k for k in os.environ if k.startswith('HEPTA_HIA_')], 'SELECTOR_ENVIRONMENT')
    need(len(os.sched_getaffinity(0)) == 1, 'ONE_CPU')
    executable = Path(sys.executable).resolve(strict=True)
    need(str(executable) == RUNTIME_EXE, 'RUNTIME_EXE_PATH')
    read_exact(executable, RUNTIME_EXE_PIN, io, owner_uid=0)
    return {'profile_id': RUNTIME_PROFILE_ID, 'python_version': sys.version,
            'executable': str(executable), 'executable_identity': dict(RUNTIME_EXE_PIN),
            'gil_enabled': True}


def verify_freeze(root, freeze_pin, io):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root, 'SOURCE_ROOT')
    freeze = parse(read_exact(root / 'SOURCE_FREEZE_V1.json', freeze_pin, io))
    need(freeze['schema'] == 'pft.native-saved88-source-freeze.v1', 'SOURCE_FREEZE_SCHEMA')
    for relative, expected in sorted(freeze['files'].items()):
        parts = Path(relative).parts
        need(parts and all(p not in ('..', '.', '') for p in parts) and
             not Path(relative).is_absolute(), 'SOURCE_FREEZE_PATH')
        read_exact(root / relative, expected, io)
    return freeze


def load_inputs(root, io):
    root = Path(root)
    capsule = parse(read_exact(root / 'inputs/SAVED88_INPUT.json', CAPSULE_PIN, io))
    body = read_exact(root / 'inputs/PACKED_BODY_6272.bin', BODY_PIN, io)
    elf = read_exact(root / 'inputs/ROUTER.so', ELF_PIN, io)
    need(capsule['schema'] == 'pft.native-saved88-capsule.v1' and
         capsule['source_run_id'] == 53173533283 and capsule['query_count'] == 88 and
         capsule['source_commit'] == '21ecb6eff887aa0091902bf52ab273bdabc69cf6' and
         capsule['public_actual_commit'] == '533fa7f9b502dca831bdbe88ff2e2ae2c8a38204', 'CAPSULE_IDENTITY')
    need(capsule['binding']['generation'] == '2' and capsule['binding']['body'] == BODY_PIN and
         capsule['binding']['elf'] == ELF_PIN and capsule['body_hex'] == body.hex() and
         capsule['signatures'] == SIGNATURES and len(capsule['cases']) == 88, 'CAPSULE_BINDING')
    cases, buffers, expected = [], [], []
    for ordinal, record in enumerate(capsule['cases'], 1):
        need(record['ordinal'] == ordinal and record['group'] ==
             ('teacher' if ordinal <= 12 else 'protection' if ordinal <= 76 else 'recursive_saved'),
             'CASE_ORDER')
        text = record['query_hex']
        need(type(text) is str and re.fullmatch('[0-9a-f]{1024}', text), 'QUERY_CANONICAL_BYTES')
        query = bytes.fromhex(text)
        need(pin(query) == record['query_identity'], 'QUERY_PIN')
        code = record['expected_core_u32']
        need(type(code) is int and 0 <= code <= 12, 'SAVED_ROUTE')
        case = {'function': ENTRY, 'arguments': [{'bytes_hex': text}, {'bytes_hex': body.hex()}, 2, 0]}
        need(pin(canonical(case)) == record['original_case_identity'], 'ORIGINAL_CASE_UNCHANGED')
        cases.append(case)
        expected.append(code)
        buffers.append([{'argument': 0, 'kind': 'readbuf', 'byte_length': 512, 'sha256': pin(query)['sha256']},
                        {'argument': 1, 'kind': 'readbuf', 'byte_length': 6272, 'sha256': BODY_PIN['sha256']}])
    need(sum(len(bytes.fromhex(v['bytes_hex'])) for c in cases for v in c['arguments'][:2]) == 596992,
         'BUFFER_BYTE_ACCOUNT')
    need(len(canonical(cases)) < 2 << 20, 'CASE_JSON_CAP')
    return elf, cases, buffers, expected


class Closure:
    def __init__(self, source_root, hepta_root, io):
        self.root = Path(hepta_root)
        self.package = self.root / 'hepta'
        self.io = io
        need(self.root.is_absolute() and self.root.resolve(strict=True) == self.root, 'HEPTA_ROOT')
        self.manifest_path = Path(source_root) / 'inputs/HEPTA_SOURCE_CLOSURE_V1.json'
        self.manifest = parse(read_exact(self.manifest_path, CLOSURE_PIN, io))
        self.files = {x['path']: x for x in self.manifest['files']}
        resources = {'hia_binary64_gemm2x128_reference.hepta', 'hia_binary64_r50_reference.hepta'}
        py = {n for n in self.files if re.fullmatch('[A-Za-z0-9_]+\\.py', n)}
        need(self.manifest['commit'] == '2c9b23acfc4d25293797acc22221b1cf0e3e443c' and
             len(self.files) == 339 and len(py) == 337 and set(self.files) == py | resources and
             sum(x['bytes'] for x in self.files.values()) == 5242035, 'HEPTA_MANIFEST')
        self.check()
        sys.path.insert(0, str(self.root))
        self.module = importlib.import_module('hepta.hia_agent_runner')
        self.runner = self.module.run_native_batch
        self.check()

    def check(self):
        need(not [k for k in os.environ if k.startswith('HEPTA_HIA_')], 'SELECTOR_ENVIRONMENT')
        info = self.package.lstat()
        need(stat.S_ISDIR(info.st_mode) and self.package.resolve(strict=True) == self.package and
             info.st_uid == os.geteuid() and not info.st_mode & 0o022, 'HEPTA_DIRECTORY')
        need({p.name for p in self.package.iterdir()} == set(self.files), 'HEPTA_EXACT_ROSTER')
        for name, record in sorted(self.files.items()):
            read_exact(self.package / name, {k: record[k] for k in ('bytes', 'sha256')}, self.io)
        read_exact(self.manifest_path, CLOSURE_PIN, self.io)
        for name, module in tuple(sys.modules.items()):
            if name == 'hepta' or name.startswith('hepta.'):
                leaf = '__init__.py' if name == 'hepta' else name[6:] + '.py'
                need(leaf in self.files and getattr(module, '__file__', None) and
                     Path(module.__file__).resolve() == self.package / leaf, 'HEPTA_IMPORT_ORIGIN')
        if hasattr(self, 'runner'):
            need(self.module.run_native_batch is self.runner, 'HELPER_REBOUND')
        self.io['closure_checks_completed'] = self.io.get('closure_checks_completed', 0) + 1


def accept_many(result, expected_buffers, expected_codes):
    count = len(expected_codes)
    need(type(result) is dict and result.get('termination_confirmed') is True and
         result.get('started') is True and result.get('status') == 'returned' and
         type(result.get('returncode')) is int and result['returncode'] == 0, 'RUNNER_NOT_RETURNED')
    report = result.get('report')
    need(type(report) is dict and report.get('schema') == 'hepta.hia.agent.native-observation.v1' and
         report.get('artifact_sha256') == ELF_PIN['sha256'] and report.get('complete') is True, 'REPORT_IDENTITY')
    for k, v in [('planned_cases', count), ('completed_cases', count), ('measured_calls', count),
                 ('warmup', 0), ('repetitions', 1)]:
        need(type(report.get(k)) is int and report[k] == v, 'REPORT_COUNT')
    rows = report.get('observations')
    need(type(rows) is list and len(rows) == count, 'OBSERVATIONS')
    need(result.get('buffer_snapshots') == [{'case': i, 'buffers': b}
         for i, b in enumerate(expected_buffers)], 'PARENT_POSTEXIT_SNAPSHOTS')
    elapsed = []
    for row, buffers, expected in zip(rows, expected_buffers, expected_codes):
        need(type(row) is dict and row.get('status') == 'returned' and row.get('mismatch') is False and
             ('abi_status' not in row or type(row['abi_status']) is int and row['abi_status'] == 0),
             'ABI_OR_MISMATCH')
        need(row.get('buffers') == buffers and type(row.get('values')) is list and
             len(row['values']) == 1 and type(row['values'][0]) is int and
             row['values'][0] == expected, 'ROUTE_OR_READBUF')
        text = row.get('elapsed_ns')
        need(type(text) is str and re.fullmatch('0|[1-9][0-9]{0,19}', text), 'ELAPSED_NS')
        elapsed.append(int(text))
    need(report.get('total_native_ns') == str(sum(elapsed)), 'CTYPES_SUM')
    return {'routes': list(expected_codes), 'matched_saved_routes': count,
            'ctypes_ns_sum': sum(elapsed), 'helper_wall_ns': result['wall_ns'],
            'native_original_stdout': None, 'native_original_stderr': None,
            'individual_native_wait4_cpu_seconds': None, 'individual_native_wait4_rss_kib': None}
