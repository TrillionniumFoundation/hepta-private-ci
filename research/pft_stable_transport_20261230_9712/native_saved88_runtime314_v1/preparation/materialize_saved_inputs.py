"""Byte-only preparation from the already completed R2 nested ZIP. No native work."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import resource
import signal
import time
import zipfile

ZIP_PIN = {'bytes': 40195346, 'sha256': 'ea68766605f2f85b1fb5a37fde22bcbefe991773e511d43b2507a97e4aafb37d'}
CAPSULE_PIN = {'bytes': 150421, 'sha256': '8b90c36f6200f88d00eb75a3153436a6006b9a59537da506e119a5ea87d66095'}
BODY_PIN = {'bytes': 6272, 'sha256': 'ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac'}
ELF_PIN = {'bytes': 22224, 'sha256': '4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2'}
CLOSURE_PIN = {'bytes': 76439, 'sha256': '50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7'}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def exact_file(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected['bytes'], 'INPUT_FILE')
        chunks, total = [], 0
        while total <= expected['bytes']:
            block = os.read(fd, min(65536, expected['bytes'] + 1 - total))
            if not block:
                break
            total += len(block)
            chunks.append(block)
        raw = b''.join(chunks)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) and
             pin(raw) == expected, 'INPUT_PIN')
        return raw
    finally:
        os.close(fd)


def put(path, raw):
    with path.open('xb') as f:
        need(f.write(raw) == len(raw), 'WRITE_SHORT')
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, 'WRITE_READBACK')
    return pin(raw)


def main():
    import io
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-zip', required=True)
    parser.add_argument('--elf', required=True)
    parser.add_argument('--closure', required=True)
    parser.add_argument('--destination', required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    affinity = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(affinity)})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.setpriority(os.PRIO_PROCESS, 0, 15)
    def timed_out(_signal, _frame):
        raise TimeoutError('BYTE_PREPARATION_WALL')
    signal.signal(signal.SIGALRM, timed_out)
    signal.setitimer(signal.ITIMER_REAL, 30.0)
    out = Path(args.destination)
    need(out.is_absolute() and out.parent.resolve(strict=True) == out.parent and
         not out.exists() and not out.is_symlink(), 'CREATE_ONLY_INPUTS')
    out.mkdir(mode=0o700)
    record = {'schema': 'pft.native-saved88-byte-preparation.v1', 'status': 'started',
              'model_calls': 0, 'ELF_calls': 0, 'F32_decodes': 0, 'RNE_calls': 0,
              'source_zip': ZIP_PIN, 'members': [], 'products': {}, 'error': None}
    try:
        archive_raw = exact_file(args.model_zip, ZIP_PIN)
        elf = exact_file(args.elf, ELF_PIN)
        closure = exact_file(args.closure, CLOSURE_PIN)
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            names = archive.namelist()
            need(len(names) == len(set(names)) == 1900, 'ORIGINAL_ZIP_ROSTER')
            def member(relative, cap):
                name = 'model/' + relative
                info = archive.getinfo(name)
                need(not info.is_dir() and 0 <= info.file_size <= cap, 'MEMBER_BOUND')
                raw = archive.read(info)
                need(len(raw) == info.file_size, 'MEMBER_EXTENT')
                record['members'].append({'path': name, **pin(raw), 'crc_verified': True})
                return raw
            body = member('artifacts/' + BODY_PIN['sha256'] + '.bin', 6272)
            need(pin(body) == BODY_PIN, 'BODY_PIN')
            binding = signatures = None
            cases = []
            for ordinal in range(1, 89):
                pending_raw = member(f'artifacts/indexed12-native-requests/{ordinal:03d}.pending.json', 65536)
                done_raw = member(f'artifacts/indexed12-native-requests/{ordinal:03d}.done.json', 65536)
                pending, done = json.loads(pending_raw), json.loads(done_raw)
                call, original = pending['call'], done['record']
                need(pending['ordinal'] == ordinal and pending['no_automatic_retry'] is True and
                     done['termination_confirmed'] is True and
                     done['pending_sha256'] == hashlib.sha256(canonical(pending)).hexdigest(), 'ORIGINAL_INTENT')
                need(original['status'] == 'accepted_route_only' and original['returned'] is True and
                     original['result_retention_complete'] is True and
                     type(original['core_u32']) is int and original['core_u32'] == original['route'] and
                     0 <= original['core_u32'] <= 12, 'ORIGINAL_ACCEPTED_RECORD')
                if binding is None:
                    binding, signatures = pending['binding'], call['signatures']
                need(pending['binding'] == binding and call['signatures'] == signatures and
                     call['generation'] == '2' and call['body_identity'] == BODY_PIN and
                     call['elf_identity'] == ELF_PIN and len(call['cases']) == 1, 'ORIGINAL_SHARED_INPUTS')
                case = call['cases'][0]
                need(set(case) == {'function', 'arguments'} and case['function'] ==
                     'q16_cell_index_bounded_v2' and len(case['arguments']) == 4, 'CASE_SCHEMA')
                q, b, low, high = case['arguments']
                need(set(q) == set(b) == {'bytes_hex'} and b['bytes_hex'] == body.hex() and
                     (low, high) == (2, 0), 'BORROWED_BYTES')
                query = bytes.fromhex(q['bytes_hex'])
                need(len(query) == 512 and query.hex() == q['bytes_hex'] and
                     pin(query) == call['query_identity'] == original['query_identity'], 'ORIGINAL_QUERY')
                cases.append({'ordinal': ordinal,
                    'group': 'teacher' if ordinal <= 12 else 'protection' if ordinal <= 76 else 'recursive_saved',
                    'query_hex': query.hex(), 'query_identity': pin(query),
                    'expected_core_u32': original['core_u32'],
                    'original_case_identity': pin(canonical(case)),
                    'original_pending_identity': pin(pending_raw), 'original_done_identity': pin(done_raw)})
        capsule = {'schema': 'pft.native-saved88-capsule.v1', 'source_run_id': 53173533283,
            'source_commit': '21ecb6eff887aa0091902bf52ab273bdabc69cf6',
            'public_actual_commit': '533fa7f9b502dca831bdbe88ff2e2ae2c8a38204',
            'binding': binding, 'signatures': signatures, 'body_hex': body.hex(),
            'cases': cases, 'query_count': 88, 'byte_extraction_only': True,
            'new_quantization_or_routing': False}
        raw = canonical(capsule) + b'\n'
        need(pin(raw) == CAPSULE_PIN, 'CAPSULE_FROZEN_IDENTITY')
        for name, data in [('SAVED88_INPUT.json', raw), ('PACKED_BODY_6272.bin', body),
                           ('ROUTER.so', elf), ('HEPTA_SOURCE_CLOSURE_V1.json', closure)]:
            record['products'][name] = put(out / name, data)
        record['status'] = 'byte_custody_complete'
        code = 0
    except BaseException as error:
        import traceback
        record['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': traceback.format_exc()}
        record['status'], code = 'failed_partial', 1
    record['cutoff'] = {'wall_seconds': time.monotonic() - started,
                        'self_cpu_seconds': time.process_time() - cpu}
    put(out / 'INPUT_PREPARATION_RECEIPT.json', canonical(record) + b'\n')
    signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
