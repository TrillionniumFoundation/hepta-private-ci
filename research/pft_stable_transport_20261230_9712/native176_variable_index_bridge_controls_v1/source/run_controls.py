"""One frozen 40-call qualification; no Hepta/native/model invocation."""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time

SOURCE_PINS = {
    'native176_geometry.py': (6864, '3bd81b50f0b546bd55e2b8398b30cdcd81d1f2ef168510117c9833ea1bb314bb'),
    'hia_index_wire.py': (7178, 'e9b68fc13c02652de39b73ea190e628c3efe32afbcc6ff9837f955bfb29632fc'),
}
DATA_PINS = {
    'NATIVE176_GEOMETRY_6528.bin': (6528, '031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d'),
    'NATIVE176_CANDIDATE_ROWS_18432.bin': (18432, 'b7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a'),
    'PARENT_ROWS_1536.bin': (1536, 'c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab'),
    'QUALIFIED_ROUTER_22224.elf': (22224, '4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2'),
}
REPORT_CAP = 262144
LEDGER = {'api_attempted': 0, 'api_returned': 0, 'api_raised': 0,
          'cases_validated': 0, 'assertions': 0, 'reads_attempted': 0,
          'reads_returned': 0, 'bytes_read_returned': 0, 'reads_validated': 0,
          'independent_quantizations': 0, 'independent_distance_coordinates': 0}
RECORDS = []


class ControlFailure(ValueError):
    pass


def need(ok, code):
    LEDGER['assertions'] += 1
    if not ok:
        raise ControlFailure(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def ready(value):
    if type(value) is bytes:
        # Full original bytes are retained inputs; new packed bytes are a file.
        return {'retained_bytes_identity': pin(value)}
    if type(value) in (str, int, bool) or value is None:
        return value
    if type(value) in (list, tuple):
        return [ready(x) for x in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'STRING_JSON_KEYS')
        if set(value) == {'bytes_hex'}:
            return {'retained_bytes_hex_identity': pin(bytes.fromhex(value['bytes_hex']))}
        return {k: ready(v) for k, v in value.items()}
    raise ControlFailure('UNDECLARED_RESULT_TYPE')


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, indent=2) + '\n').encode('utf-8')


def read_pinned(path, expected):
    need(path.is_absolute() and path.resolve(strict=True) == path,
         'CANONICAL_READ_PATH')
    LEDGER['reads_attempted'] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected[0],
             'INPUT_TYPE_SIZE')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(expected[0] + 1)
            LEDGER['reads_returned'] += 1
            LEDGER['bytes_read_returned'] += len(raw)
        after = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(key(before) == key(after), 'READ_CHANGED')
        need((len(raw), hashlib.sha256(raw).hexdigest()) == expected, 'READ_PIN')
        LEDGER['reads_validated'] += 1
        return raw
    finally:
        os.close(fd)


def write_new(path, raw, cap):
    need(type(raw) is bytes and len(raw) <= cap, 'OUTPUT_CAP')
    with path.open('xb') as stream:
        need(stream.write(raw) == len(raw), 'SHORT_WRITE')
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def invoke(label, fn, args, error=None, check=None, with_trace=False):
    need(LEDGER['api_attempted'] < 40, 'API_CALL_CAP')
    before = encoded(ready(args))
    trace = {} if with_trace else None
    rec = {'case': len(RECORDS) + 1, 'label': label,
           'input': ready(args), 'input_before': pin(before),
           'expected_error': error, 'validated': False, 'trace': trace,
           'origin': 'FROZEN_CONTROL_NOT_AN_ACTUAL_NATIVE_RECEIPT'}
    RECORDS.append(rec)
    LEDGER['api_attempted'] += 1
    value = None
    try:
        try:
            value = fn(*(args + ((trace,) if with_trace else ())))
        except BaseException as exc:
            LEDGER['api_raised'] += 1
            rec['raised'] = {'type': type(exc).__name__, 'message': str(exc)[:2048]}
            need(error is not None and rec['raised'] ==
                 {'type': error[0], 'message': error[1]}, 'UNEXPECTED_EXCEPTION')
        else:
            LEDGER['api_returned'] += 1
            rec['returned'] = ready(value)
            need(error is None, 'UNEXPECTED_RETURN')
            if check is not None:
                check(value)
        need(encoded(ready(args)) == before, 'CALL_INPUT_MUTATED')
        rec['validated'] = True
        LEDGER['cases_validated'] += 1
        return value
    finally:
        rec['input_after'] = pin(encoded(ready(args)))


def oracle_q16(word):
    # Different implementation: normal significand shifted at e-134.
    e, m = (word >> 23) & 255, word & 0x7fffff
    need((word & 0x7fffffff) <= 0x43800000, 'ORACLE_DOMAIN')
    if e == 0:
        result = 0
    else:
        m |= 1 << 23
        shift = e - 134
        if shift >= 0:
            result = m << shift
        else:
            cut = -shift
            result = m >> cut
            discarded = m & ((1 << cut) - 1)
            result += int(discarded > (1 << (cut - 1)) or
                          (discarded == (1 << (cut - 1)) and result & 1))
    LEDGER['independent_quantizations'] += 1
    return -result if word >> 31 else result


def verify_packing(raw, packed, trace):
    need(len(packed) == 6272, 'PACKED_LENGTH')
    need(packed[:32] == (b'PFTGIV2\0' + (2).to_bytes(4, 'little') +
         (12).to_bytes(4, 'little') + (2).to_bytes(8, 'little') +
         (128).to_bytes(4, 'little') + bytes(4)), 'PACKED_HEADER_LITERAL')
    centers, radii = [], []
    for i in range(12):
        q = []
        for j in range(128):
            v = oracle_q16(int.from_bytes(raw[544*i+4*j:544*i+4*j+4], 'little'))
            q.append(v)
            need(int.from_bytes(packed[32+520*i+4*j:36+520*i+4*j], 'little')
                 == v + (1 << 24), 'PACKED_CENTER')
        centers.append(q)
        original = raw[544*i+536:544*i+544]
        need(packed[32+520*i+512:32+520*i+520] == original, 'PACKED_RADIUS_BYTES')
        radii.append(int.from_bytes(original, 'little'))
    k = 0
    for i in range(12):
        for j in range(i+1, 12):
            d = 0
            for a, b in zip(centers[i], centers[j]):
                d += (a-b)**2
                LEDGER['independent_distance_coordinates'] += 1
            a = d-radii[i]-radii[j]
            expected = {'left': i+1, 'right': j+1, 'distance_squared': str(d),
                        'separation': str(a), 'lhs': str(a*a),
                        'rhs': str(4*radii[i]*radii[j]),
                        'strictly_disjoint': a > 0 and a*a > 4*radii[i]*radii[j]}
            need(trace['pair_certificates'][k] == expected and expected['strictly_disjoint'],
                 'PAIR_CERTIFICATE')
            k += 1
    need(k == 66 and len(trace['pair_certificates']) == 66, 'PAIR_COUNT')
    for key, value in {'words_returned': 1536, 'coordinates_returned': 8448,
                       'pairs_returned': 66, 'packed_centers_returned': 1536,
                       'model_calls': 0, 'HIA_calls': 0,
                       'candidate_constructions': 0, 'candidate_RNE_calls': 0}.items():
        need(type(trace[key]) is int and trace[key] == value, 'PACKED_LEDGER')
    need(trace['generation'] == '2' and trace['expected_generation_lo'] == 2 and
         trace['expected_generation_hi'] == 0 and trace['output'] == pin(packed),
         'PACKED_GENERATION_AND_PIN')


def expected_call(elf, query, body, generation, lo, hi):
    ep, bp, qp = pin(elf), pin(body), pin(query)
    entry = 'q16_cell_index_bounded_v2'
    return {'signatures': {entry: {
        'abi': 'hepta.hia.agent.borrowed-byte-snapshots.v1', 'max_buffer_bytes': 33312,
        'params': ['readbuf', 'readbuf', 'u32', 'u32'], 'returns': ['u32']}},
        'cases': [{'function': entry, 'arguments': [
            {'bytes_hex': query.hex()}, {'bytes_hex': body.hex()}, lo, hi]}],
        'kwargs': {'warmup': 0, 'repetitions': 1, 'timeout_ms': 1,
                   'memory_bytes': 268435456,
                   'foreign_buffer_exports': ((entry, 33312),), 'capture_buffers': False},
        'expected_buffers': [
            {'argument': 0, 'kind': 'readbuf', 'byte_length': 512, 'sha256': qp['sha256']},
            {'argument': 1, 'kind': 'readbuf', 'byte_length': 6272, 'sha256': bp['sha256']}],
        'generation': generation, 'elf_identity': ep, 'body_identity': bp,
        'query_identity': qp}


def synthetic_result(query, body, code):
    # Literal producer schema, independent of make_call's returned object.
    buffers = [{'argument': 0, 'kind': 'readbuf', 'byte_length': 512,
                'sha256': hashlib.sha256(query).hexdigest()},
               {'argument': 1, 'kind': 'readbuf', 'byte_length': 6272,
                'sha256': hashlib.sha256(body).hexdigest()}]
    return {'status': 'returned', 'termination_confirmed': True, 'started': True,
        'returncode': 0, 'wall_ns': '1', 'stdout_sha256': '0'*64,
        'stderr_sha256': hashlib.sha256(b'').hexdigest(),
        'buffer_snapshots': [{'case': 0, 'buffers': copy.deepcopy(buffers)}],
        'report': {'schema': 'hepta.hia.agent.native-observation.v1',
          'artifact_sha256': DATA_PINS['QUALIFIED_ROUTER_22224.elf'][1],
          'complete': True, 'planned_cases': 1, 'completed_cases': 1,
          'warmup': 0, 'repetitions': 1, 'measured_calls': 1,
          'total_native_ns': '0', 'observations': [{
             'status': 'returned', 'values': [code], 'mismatch': False,
             'elapsed_ns': '0', 'buffers': buffers}]}}


def controls(g, w, data, output, report):
    geometry = data['NATIVE176_GEOMETRY_6528.bin']
    candidate = data['NATIVE176_CANDIDATE_ROWS_18432.bin']
    parent = data['PARENT_ROWS_1536.bin']
    elf = data['QUALIFIED_ROUTER_22224.elf']
    literals = [(0x00000000, 0), (0x80000000, 0), (0x007fffff, 0),
                (0x37000000, 0), (0x37c00000, 2), (0xb7c00000, -2),
                (0x38200000, 2), (0x43800000, 16777216), (0xc3800000, -16777216),
                (0x43800001, None), (0x7f800000, None), (0x7fc00000, None)]
    for word, value in literals:
        invoke('G1_q16_' + format(word, '08x'), g['_q16'], (word,),
               error=('GeometryRejected', 'CENTER_DOMAIN') if value is None else None,
               check=None if value is None else lambda got, want=value:
               need(type(got) is int and got == want, 'Q16_LITERAL'))

    packed, pack_trace = invoke('G2_fixed_geometry_once', g['pack_geometry'],
        (geometry, '2'), with_trace=True,
        check=lambda v: verify_packing(geometry, v[0], v[1]))
    report['packed_body'] = write_new(output/'PACKED_BODY_6272.bin', packed, 6272)
    report['geometry_trace'] = pack_trace
    invoke('G2_extent', g['pack_geometry'], (geometry[:-1], '2'),
           error=('GeometryRejected', 'GEOMETRY_EXTENT'), with_trace=True)
    changed = bytes([geometry[0] ^ 1]) + geometry[1:]
    invoke('G2_sha', g['pack_geometry'], (changed, '2'),
           error=('GeometryRejected', 'GEOMETRY_SHA256'), with_trace=True)
    invoke('G2_noncanonical_generation', g['pack_geometry'], (geometry, '01'),
           error=('GeometryRejected', 'GENERATION_CANONICAL_U64'), with_trace=True)

    invoke('G3_weights_original', g['verify_stored_weights'], (candidate, parent),
           check=lambda got: need(got == {'candidate': pin(candidate),
                                        'parent_rows': pin(parent)}, 'WEIGHT_PINS'))
    invoke('G3_candidate_changed', g['verify_stored_weights'],
           (bytes([candidate[0] ^ 1]) + candidate[1:], parent),
           error=('GeometryRejected', 'NATIVE176_CANDIDATE_IDENTITY'))
    invoke('G3_parent_changed', g['verify_stored_weights'],
           (candidate, bytes([parent[0] ^ 1]) + parent[1:]),
           error=('GeometryRejected', 'PARENT_ROWS_IDENTITY'))

    query = bytes(512)
    call = invoke('G4_generation_2', w['make_call'],
        (elf, query, packed, '2', pin(packed), 1),
        check=lambda got: need(got == expected_call(elf, query, packed, '2', 2, 0),
                               'CALL_LITERAL_GEN2'))
    report['full_call_gen2'] = write_new(output/'CALL_GEN2.json', encoded(call), 65536)
    high = packed[:16] + (8589934593).to_bytes(8, 'little') + packed[24:]
    high_call = invoke('G4_SYNTHETIC_HEADER_ONLY_hi2_lo1', w['make_call'],
        (elf, query, high, '8589934593', pin(high), 1),
        check=lambda got: need(got == expected_call(elf, query, high, '8589934593', 1, 2),
                               'CALL_LITERAL_HIGH_HALF'))
    report['full_call_synthetic_high'] = write_new(
        output/'CALL_SYNTHETIC_HIGH.json', encoded(high_call), 65536)
    cases = [
        ('ELF', (bytes([elf[0] ^ 1]) + elf[1:], query, packed, '2', pin(packed), 1),
         'QUALIFIED_ELF_IDENTITY'),
        ('query_extent', (elf, query[:-1], packed, '2', pin(packed), 1), 'QUERY_EXTENT'),
        ('body_extent', (elf, query, packed[:-1], '2', pin(packed), 1), 'BODY_EXTENT'),
        ('generation', (elf, query, packed, '3', pin(packed), 1), 'PACKED_HEADER_BINDING'),
        ('bool_timeout', (elf, query, packed, '2', pin(packed), True), 'REMAINING_NATIVE_TIME')]
    for label, args, code in cases:
        invoke('G4_' + label, w['make_call'], args, error=('WireRejected', code))

    def route_check(value, route, reason):
        need(value['status'] == 'accepted_route_only' and value['returned'] is True and
             type(value['route']) is int and value['route'] == route and
             value['cell_index'] == (route-1 if route else None) and
             value['reason'] == reason and value['retry_allowed'] is False and
             value['actual_model_execution'] is False and
             value['same_model_full_head_completed'] is False and
             value['parent_restored'] is False and value['generation'] == '2',
             'ACCEPT_ROUTE_ONLY_SCOPE')

    for label, code, route, reason in [
        ('miss', 0, 0, 'miss'), ('last_cell', 12, 12, 'cell_hit'),
        ('invalid_domain', 0x80000000, 0, 'invalid_query_domain_parent')]:
        invoke('G5_' + label, w['accept_result'], (synthetic_result(query, packed, code), call),
               with_trace=True, check=lambda got, rr=route, why=reason:
               route_check(got, rr, why))
    for code, name in [(0x80000001, 'INVALID_BODY'), (0x80000002, 'ALLOCATION_FAILURE'),
                       (0x80000003, 'GENERATION_MISMATCH'), (13, 'UNDECLARED_CORE_RESULT')]:
        invoke('G5_code_' + hex(code), w['accept_result'],
               (synthetic_result(query, packed, code), call),
               error=('WireRejected', name), with_trace=True)

    bad = synthetic_result(query, packed, 0)
    row = bad['report']['observations'][0]
    del row['values']
    row.update(status='abi_rejected', abi_status=1)
    invoke('G5_high32_ABI_error', w['accept_result'], (bad, call),
           error=('WireRejected', 'ABI_OR_NATIVE_OBSERVATION_REJECTED'), with_trace=True)
    mutations = [
        ('unknown', 'termination_confirmed', False, 'TERMINATION_UNKNOWN'),
        ('late', 'status', 'budget_exceeded', 'NATIVE_NOT_RETURNED')]
    for label, key, value, code in mutations:
        bad = synthetic_result(query, packed, 0); bad[key] = value
        invoke('G5_' + label, w['accept_result'], (bad, call),
               error=('WireRejected', code), with_trace=True)
    bad = synthetic_result(query, packed, 0)
    old = bad['buffer_snapshots'][0]['buffers'][0]['sha256']
    bad['buffer_snapshots'][0]['buffers'][0]['sha256'] = ('0' if old[0] != '0' else '1') + old[1:]
    invoke('G5_postexit_mismatch', w['accept_result'], (bad, call),
           error=('WireRejected', 'READBUF_POSTEXIT_IDENTITY'), with_trace=True)
    bad = synthetic_result(query, packed, 0); bad['report']['measured_calls'] = 2
    invoke('G5_duplicate_count', w['accept_result'], (bad, call),
           error=('WireRejected', 'NATIVE_CALL_COUNT'), with_trace=True)
    for label, code in [('bool', True), ('overflow_u32', 4294967296)]:
        invoke('G5_' + label, w['accept_result'], (synthetic_result(query, packed, code), call),
               error=('WireRejected', 'CORE_U32_RETURN'), with_trace=True)
    need((LEDGER['api_attempted'], LEDGER['api_returned'], LEDGER['api_raised'],
          LEDGER['cases_validated']) == (40, 16, 24, 40), 'FIXED_CONTROL_COUNTS')
    need(LEDGER['independent_quantizations'] == 1536 and
         LEDGER['independent_distance_coordinates'] == 8448, 'ORACLE_COUNTS')


def verify_bundle(package, expected_sha):
    path = package/'SOURCE_FREEZE_V1.json'
    size = path.stat().st_size
    need(size <= 65536 and re.fullmatch('[0-9a-f]{64}', expected_sha), 'FREEZE_BOUND')
    raw = read_pinned(path, (size, expected_sha))
    obj = json.loads(raw)
    need(obj['schema'] == 'pft.native176.bridge.controls.source-freeze.v1' and
         type(obj['files']) is dict and 1 <= len(obj['files']) <= 20, 'FREEZE_SCHEMA')
    observed, total = {}, 0
    for name, record in obj['files'].items():
        rel = Path(name)
        need(type(name) is str and not rel.is_absolute() and '..' not in rel.parts and
             str(rel) == name and '\\' not in name, 'FREEZE_RELATIVE')
        need(type(record) is dict and set(record) == {'bytes', 'sha256'} and
             type(record['bytes']) is int and 0 <= record['bytes'] <= 131072 and
             type(record['sha256']) is str and re.fullmatch('[0-9a-f]{64}', record['sha256']),
             'FREEZE_ENTRY')
        total += record['bytes']; need(total <= 1048576, 'FREEZE_TOTAL')
        observed[name] = pin(read_pinned(package/rel, (record['bytes'], record['sha256'])))
    return {'freeze': pin(raw), 'files': observed}


def scope_guard(event, args):
    if event in ('subprocess.Popen', 'os.fork', 'os.posix_spawn', 'ctypes.dlopen') or event.startswith('socket.'):
        raise ControlFailure('NO_CHILD_NATIVE_OR_NETWORK_FROM_CONTROLS')
    if event == 'import' and args and str(args[0]).split('.')[0] in {
            'torch', 'numpy', 'transformers', 'safetensors', 'hepta'}:
        raise ControlFailure('NO_PRODUCT_IMPORT')


def main():
    wall, cpu = time.monotonic(), time.process_time()
    report = {'schema': 'pft.native176.bridge.controls.result.v1', 'status': 'entered',
        'cases': RECORDS, 'errors': [], 'source_only_preparation_was_not_execution': True,
        'native_runner_calls': 0, 'Core_VM_ELF_calls': 0, 'model_calls': 0,
        'old_qualification_replayed': False, 'synthetic_native_receipts_are_not_actual': True}
    output = None
    status = 1
    package = None
    expected_sha = None
    try:
        need(len(sys.argv) == 4, 'ARGUMENTS')
        package, output, expected_sha = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
        need(package.is_absolute() and package.resolve(strict=True) == package and
             output.is_absolute() and output.resolve(strict=True) == output and
             output.is_dir() and not any(output.iterdir()), 'CANONICAL_EMPTY_OUTPUT')
        report['runtime'] = {'pid': os.getpid(), 'ppid': os.getppid(),
            'session': os.getsid(0), 'python': sys.version,
            'cpu_limit': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'as_limit': list(resource.getrlimit(resource.RLIMIT_AS)),
            'file_limit': list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            'affinity': sorted(os.sched_getaffinity(0))}
        need(report['runtime']['cpu_limit'] == [9, 10] and
             report['runtime']['as_limit'] == [134217728, 134217728] and
             report['runtime']['file_limit'] == [262144, 262144] and
             len(report['runtime']['affinity']) == 1 and os.getsid(0) == os.getpid(),
             'OWNED_CHILD_RESOURCE_CONTRACT')
        report['source_and_inputs_before'] = verify_bundle(package, expected_sha)
        source = {n: read_pinned(package/'source'/n, p) for n, p in SOURCE_PINS.items()}
        data = {n: read_pinned(package/'inputs'/n, p) for n, p in DATA_PINS.items()}
        report['input_files'] = {n: pin(b) for n, b in data.items()}
        report['source_modules'] = {n: pin(b) for n, b in source.items()}
        sys.addaudithook(scope_guard)
        modules = {}
        for name, raw in source.items():
            namespace = {'__name__': 'frozen_subject_' + name[:-3],
                         '__file__': str(package/'source'/name)}
            exec(compile(raw, namespace['__file__'], 'exec'), namespace)
            modules[name] = namespace
        controls(modules['native176_geometry.py'], modules['hia_index_wire.py'], data, output, report)
        report['status'] = 'CONTROLS_PASSED'
        status = 0
    except BaseException as exc:
        report['status'] = 'CONTROLS_FAILED'
        report['errors'].append({'type': type(exc).__name__, 'message': str(exc)[:4096]})
    finally:
        if package is not None and expected_sha is not None:
            try:
                report['source_and_inputs_after'] = verify_bundle(package, expected_sha)
                need(report.get('source_and_inputs_before') == report['source_and_inputs_after'],
                     'SOURCE_OR_INPUT_CHANGED')
            except BaseException as exc:
                report['status'] = 'CONTROLS_FAILED'; status = 1
                report['errors'].append({'point': 'post_identity', 'type': type(exc).__name__,
                                         'message': str(exc)[:4096]})
        report['ledger'] = dict(LEDGER)
        report['process_prefix_observation'] = {
            'cpu_seconds': time.process_time()-cpu, 'wall_seconds': time.monotonic()-wall,
            'cutoff': 'before final report serialization/write and stdout; whole child wait4 belongs to owner'}
        if output is not None:
            try:
                result_pin = write_new(output/'CONTROL_RESULTS_V1.json', encoded(report), REPORT_CAP)
                receipt = {'schema': 'pft.native176.bridge.controls.child-receipt.v1',
                           'status': report['status'], 'result': result_pin,
                           'api_attempted': LEDGER['api_attempted'],
                           'cases_validated': LEDGER['cases_validated']}
                raw = encoded(receipt); need(len(raw) <= 4096, 'STDOUT_RECEIPT_CAP')
                need(os.write(1, raw) == len(raw), 'STDOUT_SHORT_WRITE')
            except BaseException as exc:
                status = 1
                msg = encoded({'status': 'FINAL_RETENTION_FAILED', 'type': type(exc).__name__,
                               'message': str(exc)[:2048]})
                os.write(2, msg[:8192])
    return status


if __name__ == '__main__':
    raise SystemExit(main())
