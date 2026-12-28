"""Copy already retained gzip array pages into bounded immutable input frames.

Preparation only: no gzip page decompression, float decoding, matrix analysis,
model imports, solver calls, new targets, or candidate generation.
"""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(15)

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94/configured_host_successor_v95/afteronly_collection/local_verified_originals'
OUT = ROOT / 'inputs'
ARCHIVE_PIN = {'bytes': 9603105, 'sha256': '72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'}
OLD_PREFIX = 'work/wsp601614-q147-joint-q8-proposal-20261220-v94-a/'
HEADER = struct.Struct('<8sIIQ32s8s')
START_CPU, START_WALL = time.process_time(), time.monotonic()


def need(value, why):
    if not value:
        raise ValueError(why)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as handle:
        a = os.fstat(handle.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap, 'bounded regular original')
        raw = handle.read(cap + 1)
        b = os.fstat(handle.fileno())
        need(len(raw) == a.st_size and all(getattr(a, k) == getattr(b, k) for k in
             ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'stable original')
        return raw


def write(name, raw):
    need(name == Path(name).name and len(raw) <= 4194304, 'one prepared input')
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(read(OUT / name, 4194304) == raw, 'complete prepared readback')
    return dict(name=name, **pin(raw))


def budget():
    need(time.process_time() - START_CPU < 7 and time.monotonic() - START_WALL < 13,
         'preparation cooperative budget')


os.umask(0o077)
OUT.mkdir(mode=0o700, exist_ok=False)
raw_archive = read(OLD / 'V95_A_COMPLETE_ORIGINALS.private.zip', 10000000)
need(pin(raw_archive) == ARCHIVE_PIN, 'same closed V95 originals')
closed = json.loads(read(OLD / 'LOCAL_BYTE_CLOSURE_RESULT.json', 100000), parse_float=str)
need(closed['completed'] and closed['archive'] == ARCHIVE_PIN and
     closed['original_count'] == 37 and closed['frames'] == 733, 'retained closure identity')
rows = {item['name']: item for item in closed['originals']}
with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
    need(len(archive.namelist()) == len(set(archive.namelist())) == 37 and
         set(archive.namelist()) == set(rows), 'original archive membership')
    data = {}
    for name, expected in rows.items():
        budget()
        info = archive.getinfo(name)
        need(info.file_size == expected['bytes'], 'original member extent')
        raw = archive.read(name)
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'original member bytes')
        data[name] = raw

problem_raw = read(OLD / 'decoded_JOINT_ACTUAL_PROBLEM.json', 1048576)
problem = json.loads(problem_raw, parse_float=str)
need(problem['rows'] == 18561 and problem['columns'] == 311 and
     problem['original_comparison_rows'] == 18251 and len(problem['matrix_pages']) == 146,
     'saved problem metadata only')
wanted, ordered = {}, []
for page in problem['matrix_pages']:
    for key in ('A', 'b'):
        for piece in page[key]['gzip_parts']:
            expected = piece['gzip']
            need(expected['name'] not in wanted, 'unique actual gzip payload')
            wanted[expected['name']] = expected
            ordered.append(expected['name'])
for piece in problem['objective']['gzip_parts']:
    expected = piece['gzip']
    need(expected['name'] not in wanted, 'unique actual objective gzip payload')
    wanted[expected['name']] = expected
    ordered.append(expected['name'])
need(len(ordered) == 438, 'fixed original gzip pieces')
index = json.loads(data[OLD_PREFIX + 'EVIDENCE_INDEX.json'], parse_float=str)
need(not index['poisoned'] and not index['io_errors'] and
     index['record_attempts'] == index['completed_records'] == len(index['records']) == 733,
     'closed original frame stream')
stream = b''.join(data[OLD_PREFIX + ('EVIDENCE_PART_%02d.bin' % i)] for i in range(28))
need(pin(stream) == {'bytes': index['stream_actual_prefix_bytes'],
                    'sha256': index['stream_actual_prefix_sha256']}, 'full original stream')
found, cursor, matched_problem = {}, 0, False
for ordinal, record in enumerate(index['records']):
    budget()
    magic, number, n, size, digest, reserved = HEADER.unpack_from(stream, cursor)
    need(magic == b'HTAPF002' and number == ordinal and reserved == bytes(8) and
         n <= 120 and size <= 2097152 and cursor == record['offset'], 'original frame header')
    name = stream[cursor + 64:cursor + 64 + n].decode('ascii')
    payload = stream[cursor + 64 + n:cursor + 64 + n + size]
    need(name == record['name'] and hashlib.sha256(payload).digest() == digest and
         pin(payload) == {k: record[k] for k in ('bytes', 'sha256')}, 'original frame bytes')
    if name == 'JOINT_ACTUAL_PROBLEM.json':
        need(payload == problem_raw and not matched_problem, 'exact original problem bytes')
        matched_problem = True
    if name in wanted:
        value = json.loads(payload, parse_float=str)
        need(value['schema'] == 'exact-raw-bytes-base64-v1', 'actual raw wrapper')
        raw = base64.b64decode(value['base64'], validate=True)
        need(value['raw'] == dict(name=name, complete=True, **pin(raw)) and
             pin(raw) == {k: wanted[name][k] for k in ('bytes', 'sha256')} and
             name not in found, 'same retained gzip bytes')
        found[name] = raw
    cursor += 64 + n + size
need(cursor == len(stream) and matched_problem and set(found) == set(wanted), 'whole fixed input selection')
packet = bytearray()
payload_records = []
for ordinal, name in enumerate(ordered):
    budget()
    raw, nb = found[name], name.encode('ascii')
    offset = len(packet)
    packet.extend(HEADER.pack(b'HLPR0001', ordinal, len(nb), len(raw), hashlib.sha256(raw).digest(), bytes(8)))
    packet.extend(nb)
    packet.extend(raw)
    payload_records.append(dict(name=name, ordinal=ordinal, offset=offset, **pin(raw)))
need(len(packet) <= 4194304, 'one bounded packed array input')
inputs = [write('SAVED_GZIP_ARRAY_PAGES.packet', bytes(packet)),
          write('JOINT_ACTUAL_PROBLEM.original.json', problem_raw)]
context = {
    'schema': 'v97-after-only-source-input-origin-v1',
    'source_archive': ARCHIVE_PIN,
    'source_closed_archive_member_count': 37,
    'source_frame_count': 733,
    'source_control_controller': '1a29ddfa9a8-d253-a7e1',
    'source_solver_status': 'iteration_limit_nit1000_x_null',
    'original_problem': pin(problem_raw),
    'original_gzip_records': payload_records,
    'original_science_result': pin(read(OLD / 'decoded_A_SCIENTIFIC_RESULT.json', 16384)),
    'original_solver_return': pin(read(OLD / 'decoded_SOLVER_RETURN_ORIGINAL.json', 16384)),
    'actual_arrays_not_reassembled_from_features': True,
    'new_float_decodes': 0, 'new_matrix_analysis': 0,
    'new_solver_calls': 0, 'new_model_calls': 0,
}
inputs.append(write('ORIGINAL_INPUT_CONTEXT.json', encode(context)))
budget()
result = {'schema': 'v97-saved-byte-input-preparation-v1', 'completed': True,
          'inputs': inputs, 'all_input_bytes': sum(x['bytes'] for x in inputs),
          'copied_gzip_pieces': len(ordered), 'scientific_calls': 0,
          'gzip_page_decompressions': 0, 'F64_decodes': 0,
          'source': pin(read(Path(__file__), 20000)),
          'cpu_seconds_before_result': time.process_time()-START_CPU,
          'wall_seconds_before_result': time.monotonic()-START_WALL}
identity = write('PREPARATION_RESULT.json', encode(result))
budget()
print(json.dumps({'completed': True, 'result': identity, 'inputs': inputs,
                  'scientific_calls': 0, 'cpu_seconds': time.process_time()-START_CPU,
                  'wall_seconds': time.monotonic()-START_WALL}, sort_keys=True))
