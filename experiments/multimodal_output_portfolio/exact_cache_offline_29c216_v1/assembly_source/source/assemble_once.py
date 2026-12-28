"""One saved-data assembly of 39 exact wheels and five small model assets."""
import argparse
import math
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import stat
import sys
import time
import traceback
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_io as io
from saved_normal import normal

AIROOT = '/home/qq/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3'
PLAN_PIN = {'bytes': 50619, 'sha256': 'c2f20052f2dd3c47b513028b8c450b279249b0e8364bd8562a8070de946823aa'}
REQUESTS_PIN = {'bytes': 70558, 'sha256': '2d6cdd5cdacf541db0f5c028787fd358876f059dbeb35d9bce289f99e1231f60'}
WORKER_PIN = {'bytes': 17351, 'sha256': '65bb6e4f8e11600eb245cb4157ba1fcbbd21521a9df451e74fd7a45bc3292c94'}
INPUTS = {}
ORIGINS = {}
WORKER_RETURNS = []
ASSEMBLED = []
CHECK = None
META_BYTES = 0


def remember(path, slug, cap=1 << 20):
    global META_BYTES
    raw = io.read(path, cap, CHECK)
    META_BYTES += len(raw)
    io.need(META_BYTES <= 16 << 20, 'Complete retained metadata budget')
    row = io.write(io.OUTPUT / 'inputs' / slug, raw, CHECK)
    INPUTS[str(path)] = io.pin(raw)
    return raw, row


def source_snapshot(expected, check):
    mf = io.read(io.SOURCE / 'SOURCE_MANIFEST.json', 1 << 20, check)
    io.need(io.pin(mf)['sha256'] == expected, 'Exact assembly source MF')
    files = io.parse(mf)['files']
    io.need(type(files) is dict and len(files) <= 32, 'Finite complete source namespace')
    names = set()
    for p in io.SOURCE.rglob('*'):
        check()
        io.need(not p.is_symlink(), 'No source alias')
        if p.is_file():
            names.add(p.relative_to(io.SOURCE).as_posix())
        io.need(len(names) <= 33, 'No extra source file')
    io.need(names == set(files) | {'SOURCE_MANIFEST.json'}, 'Entire source set')
    out = {}
    for name, wanted in files.items():
        rel = PurePosixPath(name)
        io.need(not rel.is_absolute() and str(rel) == name and '..' not in rel.parts,
                'Safe manifest member')
        out[name] = io.scan(io.SOURCE / name, 1 << 20, check, wanted)[0]
    out['SOURCE_MANIFEST.json'] = io.pin(mf)
    return out


def normal_request(binding_sha):
    return {'host': 'desktop', 'executable': '/usr/bin/python3',
            'args': ['-I', '-B', '-u', str(io.SOURCE / 'source/assemble_once.py'),
                     '--binding', str(io.ROOT / 'ASSEMBLY_BINDING.json'),
                     '--binding-sha256', binding_sha],
            'cwd': str(io.ROOT), 'idempotency_key': io.KEY, 'timeout_seconds': 420,
            'memory_max_bytes': 1 << 30, 'cpu_quota_percent': 100, 'nice': 15}


def finite_time(value, upper):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= upper


def original_pin(value, expected_path, raw):
    io.need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'}
            and value == {'path': expected_path, **io.pin(raw)},
            'Transferred bytes match the actual original remote path and whole pin')


def admit_response(meta, segment):
    headers = meta['headers']
    def one(name):
        values = headers[name]
        io.need(type(values) is list and len(values) <= 1, 'Unambiguous HTTP header')
        return None if not values else values[0].strip()
    encoding, length, crange = one('Content-Encoding'), one('Content-Length'), one('Content-Range')
    io.need(encoding in (None, '', 'identity'), 'Original identity body encoding')
    if length is not None:
        io.need(length.isdigit() and int(length) == segment['bytes'], 'Original segment Content-Length')
    if meta['status'] == 206:
        io.need(crange == 'bytes %d-%d/%d' % (segment['start'], segment['end_exclusive'] - 1,
                                             segment['total_bytes']), 'Original exact Content-Range')
    else:
        io.need(meta['status'] == 200 and segment['start'] == 0
                and segment['end_exclusive'] == segment['total_bytes'] and crange is None,
                'Original 200 only for complete small object')


def admit_segment(segment, expected_request, obj):
    index = segment['segment_id']
    label = 'segment_%04d' % index
    folder = io.INPUT / label
    remote = AIROOT + '/segments/' + label
    raw = {}
    for name in ('REQUEST', 'RESPONSE', 'RESULT', 'RECEIPT'):
        raw[name], _ = remember(folder / (name + '.json'), label + '.' + name + '.json')
    q, response, result, receipt = (io.parse(raw[k]) for k in ('REQUEST', 'RESPONSE', 'RESULT', 'RECEIPT'))
    normal_raw = {}
    for key in ('request', 'start', 'status', 'logs'):
        p = io.ROOT / 'service_originals' / label / (key.upper() + '.original.json')
        normal_raw[key], _ = remember(p, label + '.NORMAL_' + key.upper() + '.original.json')
    admitted = normal(normal_raw, expected_request)
    terminal = io.parse(admitted['streams']['stdout'])
    io.need(set(terminal) == {'passed', 'receipt'} and terminal['passed'] is True,
            'Actual successful worker terminal, without reconstructed acceptance')
    original_pin(terminal['receipt'], remote + '/RECEIPT.json', raw['RECEIPT'])
    io.need(receipt['schema'] == 'ndu.exact-range-receipt.v3' and receipt['passed'] is True
            and receipt['absolute_work_seconds'] == 90 and receipt['absolute_total_seconds'] == 100
            and finite_time(receipt['elapsed_seconds'], 100), 'Original successful finite receipt')
    for key in ('request', 'response', 'result'):
        original_pin(receipt[key], remote + '/' + key.upper() + '.json', raw[key.upper()])
    io.need(result['schema'] == 'ndu.exact-range-result.v3' and result['passed'] is True
            and result['scope'] == 'one_public_byte_segment_only'
            and type(result['segment_id']) is int and result['segment_id'] == index
            and io.canonical(result['segment']) == io.canonical(segment)
            and result['errors'] == [] and result['response_eof'] is True
            and result['observed_body_bytes'] == result['returned_body_bytes'] == segment['bytes']
            and result['pending_unwritten_bytes'] == 0 and result['retry_count'] == 0
            and result['http_initial_requests'] == 1
            and result['http_total_requests'] == 1 + len(result['http_redirects']) <= 6
            and result['whole_object_verified'] is False
            and all(result[k] == 0 for k in ('model_calls', 'install_commands',
                                             'old_cache_reads', 'private_input_reads'))
            and result['source_before'] == result['source_after'] == WORKER_PIN
            and result['plan_before'] == result['plan_after'] == PLAN_PIN
            and finite_time(result['elapsed_seconds_at_result'], 100),
            'Original complete range return and unchanged worker/plan')
    for key in ('request', 'response'):
        original_pin(result[key], remote + '/' + key.upper() + '.json', raw[key.upper()])
    io.need(q['schema'] == 'ndu.exact-range-request.v3'
            and io.canonical(q['segment']) == io.canonical(segment)
            and q['object_whole_pin'] == {k: obj[k] for k in ('bytes', 'sha256')}
            and q['worker_source'] == {'path': AIROOT + '/frozen/source/range_worker.py', **WORKER_PIN}
            and q['fixed_plan'] == {'path': AIROOT + '/frozen/data/FIXED_RANGE_PLAN.json', **PLAN_PIN}
            and all(q[k] == 0 for k in ('private_inputs', 'model_calls', 'install_commands')),
            'Original requested whole-object and executable identities')
    admit_response(response, segment)
    io.need(response['redirects'] == result['http_redirects'], 'Original redirect trace bound')
    expected_body = result['body']
    io.need(expected_body == receipt['body'] and type(expected_body) is dict
            and set(expected_body) == {'path', 'bytes', 'sha256'}
            and expected_body['path'] == remote + '/' + segment['output_name']
            and expected_body['bytes'] == segment['bytes'], 'Actual response body pin')
    body_path = folder / segment['output_name']
    observed, _, file_token = io.scan(body_path, segment['bytes'], CHECK, expected_body)
    INPUTS[str(body_path)] = observed
    row = {'segment_id': index, 'job_id': admitted['job_id'], 'normal': admitted['originals'],
           'body': {'path': str(body_path), **observed}, 'origin_path': expected_body['path'],
           'stable_token_before': list(file_token), 'http_requests': result['http_total_requests'],
           'worker_elapsed_seconds': receipt['elapsed_seconds'],
           'whole_object_still_requires_final_sha': True}
    WORKER_RETURNS.append(row)
    return row


def admit_old_origin(obj):
    row = obj['complete_cache'] or obj['original_prefix']
    if row is None:
        return None
    p = io.safe(row['path'], True)
    expected = row if obj['complete_cache'] is not None else None
    observed, _, before = io.scan(p, row['bytes'], CHECK, expected)
    io.need(observed['bytes'] == row['bytes'], 'Exact declared original prefix length')
    if obj['original_prefix'] is not None and row['historical_sha256'] is not None:
        io.need(observed['sha256'] == row['historical_sha256'], 'Historical prefix where actually saved')
    result = {'path': str(p), **observed, 'stable_token_before': list(before),
              'kind': 'complete_fixed_wheel' if expected is not None else 'current_complete_prefix',
              'whole_wheel_verified': expected is not None}
    ORIGINS[obj['object_id']] = result
    return result


def assemble_object(obj, segments, actual):
    old = ORIGINS.get(obj['object_id'])
    pieces = []
    cursor = 0
    if old is not None:
        pieces.append(old)
        cursor = old['bytes']
    for index in obj['segments']:
        s = segments[index]
        io.need(s['object_id'] == obj['object_id'] and s['start'] == cursor
                and s['total_bytes'] == obj['bytes'] and s['url'] == obj['url'],
                'Contiguous exact old-prefix plus frozen suffix partition')
        pieces.append(actual[index]['body'])
        cursor = s['end_exclusive']
    io.need(cursor == obj['bytes'] and pieces, 'Every fixed object byte covered once')
    if obj['kind'] == 'wheel':
        io.need('/' not in obj['filename'] and obj['filename'].endswith('.whl'), 'Fixed wheel name')
        destination = io.CACHE / 'wheelhouse' / obj['filename']
    else:
        rel = PurePosixPath(obj['name'])
        io.need(not rel.is_absolute() and '..' not in rel.parts and len(rel.parts) <= 2,
                'Fixed small model member')
        destination = io.CACHE / 'model_small' / obj['name']
        if not destination.parent.exists():
            io.mkdir(destination.parent, CHECK)
    io.safe(destination)
    consumed = []
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb', buffering=0) as out:
        for piece in pieces:
            observed, _, before = io.scan(piece['path'], piece['bytes'], CHECK, piece, sink=out)
            if 'stable_token_before' in piece:
                io.need(list(before) == piece['stable_token_before'], 'Original cache file remained unchanged')
            consumed.append({'path': piece['path'], **observed})
        io.need(out.tell() == obj['bytes'], 'Complete assembled object length')
        os.fsync(out.fileno())
    io.syncdir(destination.parent, CHECK)
    observed, _, before = io.scan(destination, obj['bytes'], CHECK, obj)
    fd = os.open(destination, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        io.need(io.token(os.fstat(fd)) == before, 'Seal only the same fully verified inode')
        os.fchmod(fd, 0o444)
        os.fsync(fd)
    finally:
        os.close(fd)
    io.syncdir(destination.parent, CHECK)
    final = io.scan(destination, obj['bytes'], CHECK, obj)[0]
    io.need(final == observed, 'Full post-seal original SHA readback')
    row = {'object_id': obj['object_id'], 'kind': obj['kind'], 'name': obj['name'],
           'filename': obj['filename'], 'path': str(destination), **final,
           'parts': consumed, 'whole_fixed_object_verified': True, 'mode': 0o444}
    ASSEMBLED.append(row)
    return row


def preserved_cache_prefixes(check):
    rows = {}
    if not io.CACHE.exists():
        return rows
    for p in sorted(io.CACHE.rglob('*')):
        check()
        io.need(not p.is_symlink(), 'No cache failure alias')
        if p.is_file():
            io.need(len(rows) < 45, 'Finite created cache prefix count')
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                before = os.fstat(fd)
                io.need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid() and before.st_nlink == 1
                        and 0 <= before.st_size <= 256 << 20,
                        'Exact owned failed-prefix inode before durability publication')
                check()
                os.fsync(fd)
                io.need(io.token(before) == io.token(os.fstat(fd)) == io.token(p.lstat()),
                        'Same prefix inode through fsync')
            finally:
                os.close(fd)
            io.syncdir(p.parent, check)
            observed, _, after = io.scan(p, 256 << 20, check)
            io.need(io.token(before) == after, 'The fsynced prefix inode is the hashed prefix inode')
            rows[p.relative_to(io.CACHE).as_posix()] = observed
    return rows


def archive_evidence(check):
    names = []
    for p in io.OUTPUT.rglob('*'):
        check()
        io.need(not p.is_symlink(), 'No evidence alias')
        if p.is_file():
            names.append(p.relative_to(io.OUTPUT).as_posix())
        io.need(len(names) <= 750, 'Finite complete evidence file count')
    target = io.ROOT / 'assembly_once_v1.original.zip'
    total = 0
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(names):
            check()
            raw = io.read(io.OUTPUT / name, 16 << 20, check)
            total += len(raw)
            io.need(total <= 32 << 20, 'Complete metadata archive expanded cap')
            z.writestr(name, raw)
    with target.open('rb') as f:
        os.fsync(f.fileno())
    io.syncdir(target.parent, check)
    inventory = {}
    with zipfile.ZipFile(target) as z:
        io.need(z.namelist() == sorted(names), 'Archive exact complete member set/order')
        for name in sorted(names):
            check()
            raw = z.read(name)
            io.need(raw == io.read(io.OUTPUT / name, 16 << 20, check), 'Every archived CRC/EOF/original byte')
            inventory[name] = io.pin(raw)
    result = io.scan(target, 32 << 20, check)[0]
    return {'path': str(target), **result, 'members': inventory, 'expanded_bytes': total}


def main():
    global CHECK
    budget = io.Budget()
    CHECK = budget.work
    os.umask(0o077)
    claimed = False
    before = None
    binding = None
    artifact = None
    complete_cache = None
    report = {'schema': 'ndu.exact-wheel-cache-assembly-result.v1', 'passed': False,
              'host': 'desktop', 'http_requests': 0, 'model_calls': 0, 'pip_commands': 0}
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--binding', required=True)
        parser.add_argument('--binding-sha256', required=True)
        args = parser.parse_args()
        io.need(Path(__file__).resolve() == io.SOURCE / 'source/assemble_once.py'
                and Path.cwd().resolve() == io.ROOT
                and args.binding == str(io.ROOT / 'ASSEMBLY_BINDING.json')
                and sys.executable == '/usr/bin/python3'
                and platform.python_version() == '3.12.3', 'Fixed Desktop assembly entry')
        raw_binding = io.read(args.binding, 1 << 20, CHECK)
        io.need(io.pin(raw_binding)['sha256'] == args.binding_sha256, 'Exact actual assembly binding')
        binding = io.parse(raw_binding)
        io.need(set(binding) == {'schema', 'assembly_authorized', 'source_manifest_sha256',
                                 'normal_request_path'}
                and binding['schema'] == 'ndu.exact-wheel-cache-assembly-binding.v1'
                and binding['assembly_authorized'] is True
                and binding['normal_request_path'] == str(io.ROOT / 'ASSEMBLY.NORMAL_REQUEST.json'),
                'Metadata-only assembly authorization and exact source')
        before = source_snapshot(binding['source_manifest_sha256'], CHECK)
        normal_raw = io.read(binding['normal_request_path'], 1 << 20, CHECK)
        io.need(io.canonical(io.parse(normal_raw)) == io.canonical(normal_request(args.binding_sha256)),
                'Exact actual assembly normal request and finite resource contract')
        io.mkdir(io.OUTPUT, CHECK)
        claimed = True
        io.mkdir(io.OUTPUT / 'inputs', CHECK)
        io.write(io.OUTPUT / 'BINDING.original.json', raw_binding, CHECK)
        io.write(io.OUTPUT / 'NORMAL_REQUEST.original.json', normal_raw, CHECK)
        io.write(io.OUTPUT / 'SOURCE_BEFORE.json', io.canonical(before), CHECK)
        disk = os.statvfs(io.ROOT)
        io.need(disk.f_bavail * disk.f_frsize >= 1 << 30, 'One GiB current assembly free disk')
        plan_raw = io.read(io.SOURCE / 'data/FIXED_RANGE_PLAN.json', PLAN_PIN['bytes'], CHECK, PLAN_PIN)
        requests_raw = io.read(io.SOURCE / 'data/ALL75_NORMAL_REQUESTS.original.json', REQUESTS_PIN['bytes'],
                               CHECK, REQUESTS_PIN)
        plan, requests = io.parse(plan_raw), io.parse(requests_raw)
        io.need(len(plan['objects']) == 44 and len(plan['segments']) == len(requests) == 75,
                'Original complete 39-wheel/five-small-asset/75-range plan')
        objects = {x['object_id']: x for x in plan['objects']}
        io.need(len(objects) == 44 and sum(x['bytes'] for x in plan['segments']) == 226687266,
                'Full original object set and response byte budget')
        for obj in plan['objects']:
            admit_old_origin(obj)
        io.need(len(ORIGINS) == 21
                and sum(x['bytes'] for x in ORIGINS.values()) == 63116969,
                'All16 full originals and all5 stable prefixes before assembly')
        io.write(io.OUTPUT / 'ORIGINAL_CACHE_BEFORE.json', io.canonical(ORIGINS), CHECK)
        actual = {}
        for index, segment in enumerate(plan['segments']):
            io.need(segment['segment_id'] == requests[index]['segment_id'] == index,
                    'All75 fixed ordinal identities')
            actual[index] = admit_segment(segment, requests[index]['request'], objects[segment['object_id']])
        io.need(len({x['job_id'] for x in actual.values()}) == 75,
                '75 distinct real normal jobs; first segment is not rerun or counted twice')
        io.write(io.OUTPUT / 'RANGES_ADMITTED.json', io.canonical(WORKER_RETURNS), CHECK)
        io.mkdir(io.CACHE, CHECK)
        io.mkdir(io.CACHE / 'wheelhouse', CHECK)
        io.mkdir(io.CACHE / 'model_small', CHECK)
        for obj in plan['objects']:
            assemble_object(obj, plan['segments'], actual)
        io.need(len(ASSEMBLED) == 44
                and sum(x['bytes'] for x in ASSEMBLED if x['kind'] == 'wheel') == 289775794
                and sum(x['bytes'] for x in ASSEMBLED if x['kind'] == 'model_small') == 28441,
                'All39 fixed whole wheel SHA and five fixed whole small-asset SHA')
        for p, wanted in INPUTS.items():
            io.scan(p, max(1, wanted['bytes']), CHECK, wanted)
        for row in ORIGINS.values():
            _, _, after = io.scan(row['path'], row['bytes'], CHECK, row)
            io.need(list(after) == row['stable_token_before'], 'All original cache inodes/bytes unchanged')
        source_after = source_snapshot(binding['source_manifest_sha256'], CHECK)
        io.need(source_after == before, 'Full assembly source unchanged')
        io.write(io.OUTPUT / 'SOURCE_AFTER.json', io.canonical(source_after), CHECK)
        manifest = {'schema': 'ndu.exact-public-cache.v1', 'passed': True,
                    'assembly_source_manifest_sha256': binding['source_manifest_sha256'],
                    'range_worker_source': WORKER_PIN, 'fixed_range_plan': PLAN_PIN,
                    'objects': ASSEMBLED, 'old_originals': ORIGINS, 'ranges': WORKER_RETURNS,
                    'whole_wheel_count': 39, 'small_asset_count': 5,
                    'weights_downloaded_or_copied': 0, 'assembly_network_calls': 0,
                    'actual_initial_range_requests': 75,
                    'actual_range_http_requests_with_redirects': sum(x['http_requests'] for x in WORKER_RETURNS),
                    'downloaded_new_body_bytes': 226687266,
                    'old_failure_costs_retained_not_zeroed': True,
                    'environment_qualified': False, 'model_called': False}
        complete_cache = io.write(io.CACHE / 'COMPLETE_CACHE.json', io.canonical(manifest), CHECK, readonly=True)
        report.update(passed=True, complete_cache=complete_cache,
                      source_manifest_sha256=binding['source_manifest_sha256'],
                      actual_normal_jobs=[x['job_id'] for x in WORKER_RETURNS],
                      fixed_wheel_count=39, fixed_small_asset_count=5,
                      explicit_bytes_read_before_close=io.BYTES_READ,
                      copied_public_object_bytes=289804235, copied_model_weight_bytes=0)
    except BaseException as exc:
        budget.close()
        report['error'] = {'type': type(exc).__name__, 'message': str(exc),
                           'traceback': traceback.format_exc()}
    budget.close()
    CHECK = budget.check
    closing_errors = []
    if claimed:
        try:
            io.write(io.OUTPUT / 'INPUT_IDENTITIES.json', io.canonical(INPUTS), CHECK)
            io.write(io.OUTPUT / 'ORIGINAL_CACHE_IDENTITIES.json', io.canonical(ORIGINS), CHECK)
            io.write(io.OUTPUT / 'RANGE_RETURNS.json', io.canonical(WORKER_RETURNS), CHECK)
            io.write(io.OUTPUT / 'ASSEMBLED_OBJECTS.json', io.canonical(ASSEMBLED), CHECK)
            prefixes = preserved_cache_prefixes(CHECK)
            io.write(io.OUTPUT / 'CREATED_CACHE_PREFIXES.json', io.canonical(prefixes), CHECK)
            if before is not None:
                post = source_snapshot(binding['source_manifest_sha256'], CHECK)
                io.need(post == before, 'Original full source unchanged through closing')
                if not (io.OUTPUT / 'SOURCE_AFTER.json').exists():
                    io.write(io.OUTPUT / 'SOURCE_AFTER.json', io.canonical(post), CHECK)
                io.mkdir(io.OUTPUT / 'source_originals', CHECK)
                for name in sorted(before):
                    target = io.OUTPUT / 'source_originals' / name
                    missing = []
                    parent = target.parent
                    while not parent.exists():
                        missing.append(parent)
                        parent = parent.parent
                    for p in reversed(missing):
                        io.mkdir(p, CHECK)
                    raw = io.read(io.SOURCE / name, 1 << 20, CHECK, before[name])
                    io.write(target, raw, CHECK)
            report['elapsed_seconds_at_report'] = time.monotonic() - budget.started
            report['explicit_scan_bytes_through_report'] = io.BYTES_READ
            io.write(io.OUTPUT / 'REPORT.json', io.canonical(report), CHECK)
            artifact = archive_evidence(CHECK)
        except BaseException as exc:
            closing_errors.append({'type': type(exc).__name__, 'message': str(exc),
                                   'traceback': traceback.format_exc()})
    CHECK()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    ok = report['passed'] is True and artifact is not None and not closing_errors
    receipt = {'schema': 'ndu.exact-wheel-cache-assembly-receipt.v1', 'passed': ok,
               'complete_cache': complete_cache, 'artifact': artifact,
               'source_manifest_sha256': binding['source_manifest_sha256'] if binding else None,
               'report': {'path': str(io.OUTPUT / 'REPORT.json'),
                          **io.scan(io.OUTPUT / 'REPORT.json', 16 << 20, CHECK)[0]}
                         if claimed and (io.OUTPUT / 'REPORT.json').exists() else None,
               'closing_errors': closing_errors, 'work_seconds': 300, 'total_seconds': 360,
               'elapsed_seconds': time.monotonic() - budget.started,
               'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
               'max_rss_kib': usage.ru_maxrss, 'explicit_scan_bytes': io.BYTES_READ,
               'http_requests': 0, 'model_calls': 0, 'pip_commands': 0}
    if claimed:
        original = io.write(io.ROOT / 'assembly_once_v1.RECEIPT.json', io.canonical(receipt), CHECK)
        sys.stdout.write(io.canonical({'passed': ok, 'receipt': original}).decode())
    else:
        sys.stdout.write(io.canonical({'passed': False, 'output_claimed': False,
                                      'error': report.get('error')}).decode())
    sys.stdout.flush()
    CHECK()
    os._exit(0 if ok else 1)


if __name__ == '__main__':
    main()
