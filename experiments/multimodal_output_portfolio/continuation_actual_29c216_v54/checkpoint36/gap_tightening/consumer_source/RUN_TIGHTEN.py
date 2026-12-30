"""Bounded saved-only tightening of the fixed, independently checked 3dd6 traces.

This file never imports or invokes the original solver, model, or checker.
It creates no alpha, gradient evaluation, or square-root bracket.
"""
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import re
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile

KEY = 'ndu-allocation-gap-tightening-29c21622-v1'
PROFILE = 'ndu.allocation-gap-tightening.saved-only.v1'
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks') / KEY
SOURCE = ROOT / 'source_package'
OUTPUT = ROOT / 'first_saved_v1'
FLAGS = ('mathematical_upper_bounds_reviewed',
         'complete_historical_actual_and_source_reviewed',
         'bounded_saved_only_execution_reviewed')
START = time.monotonic()
WORK_END = START + 45
ABSOLUTE_END = START + 60
CLOSE_END = None
CHECKS = 0
INPUT_READ_BYTES = 0
POINTS = 0
COMPLETED = []
MIB = 1 << 20
MAX_SOURCE = 1 * MIB
MAX_INPUT_READ = 32 * MIB
MAX_MEMBER = 8 * MIB
MAX_RETAINED = 40 * MIB
MAX_ARCHIVE = 48 * MIB
MAX_ROWS = 969
MAX_ROW_BYTES = 32768


def need(ok, message):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(message)


def begin_close():
    global CLOSE_END
    if CLOSE_END is None:
        CLOSE_END = min(ABSOLUTE_END, time.monotonic() + 15)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        signal.setitimer(signal.ITIMER_REAL, max(.001, CLOSE_END - time.monotonic()))


def alarm(_signum, _frame):
    if CLOSE_END is not None:
        os._exit(124)
    begin_close()
    raise TimeoutError('Saved-only work or CPU deadline; closing once')


def guard():
    now = time.monotonic()
    if CLOSE_END is not None:
        if now >= CLOSE_END:
            os._exit(124)
    elif now >= WORK_END:
        begin_close()
        raise TimeoutError('Saved-only absolute work deadline')


def setup():
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.001, WORK_END - time.monotonic()))
    limits = ((resource.RLIMIT_AS, (256*MIB, 256*MIB)),
              (resource.RLIMIT_CPU, (30, 45)), (resource.RLIMIT_FSIZE, (64*MIB, 64*MIB)),
              (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0)))
    for kind, wanted in limits:
        old = resource.getrlimit(kind)
        resource.setrlimit(kind, tuple(w if p == resource.RLIM_INFINITY else min(w, p)
                                      for w, p in zip(wanted, old)))
    allowed = sorted(os.sched_getaffinity(0))
    need(bool(allowed), 'Nonempty actual allowed CPU set')
    os.sched_setaffinity(0, {allowed[0]})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 15:
        os.nice(15 - nice)
    return {'allowed_before': allowed, 'affinity': sorted(os.sched_getaffinity(0)),
            'nice': os.getpriority(os.PRIO_PROCESS, 0),
            'rlimits': {n: list(resource.getrlimit(getattr(resource, 'RLIMIT_'+n)))
                        for n in ('AS', 'CPU', 'FSIZE', 'NOFILE', 'CORE')},
            'normal_host': 'rog', 'cloud_attestation': None}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pair(value):
    return {k: value[k] for k in ('bytes', 'sha256')}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                       allow_nan=False) + '\n').encode('utf-8')


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'No duplicate JSON key')
            result[k] = v
        return result
    def bad(value):
        raise ValueError('Nonfinite JSON number: '+value)
    need(type(raw) is bytes and len(raw) <= MAX_MEMBER, 'Bounded complete JSON bytes')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def token(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def relative(name):
    need(type(name) is str and 0 < len(name) <= 240, 'Bounded relative name')
    p = PurePosixPath(name)
    need(not p.is_absolute() and p.as_posix() == name and
         all(x not in ('', '.', '..') for x in p.parts), 'Canonical relative path')
    return p


def parents(path):
    need(path.is_absolute(), 'Absolute original path')
    for p in reversed(path.parents):
        s = p.lstat()
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode),
             'No symlink in original ancestry')


def read_file(path, cap, expected=None, counted=True):
    global INPUT_READ_BYTES
    guard(); path = Path(path); parents(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
         'Bounded regular original: '+str(path))
    if counted:
        need(INPUT_READ_BYTES + before.st_size <= MAX_INPUT_READ, 'Total original read cap')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        need(token(os.fstat(fd)) == token(before), 'Path/open descriptor equality')
        chunks = []; size = 0
        while True:
            guard(); chunk = os.read(fd, min(65536, cap + 1 - size))
            if not chunk:
                break
            size += len(chunk); need(size <= cap, 'Complete read cap')
            chunks.append(chunk)
        need(token(os.fstat(fd)) == token(before) == token(path.lstat()),
             'Original token stable through EOF')
    finally:
        os.close(fd)
    raw = b''.join(chunks)
    need(len(raw) == before.st_size, 'Complete original EOF')
    if expected is not None:
        need(pin(raw) == pair(expected), 'Exact original size/SHA')
    if counted:
        INPUT_READ_BYTES += len(raw)
    return raw, token(before)


def sync_dir(path):
    guard(); fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    def __init__(self):
        self.bytes = 0; self.completed = set(); self.rows = {}; self.created_dirs = {OUTPUT}

    def ensure_parent(self, path):
        for p in reversed(path.parents):
            if p == OUTPUT or OUTPUT in p.parents:
                if p not in self.created_dirs:
                    p.mkdir(mode=0o700); sync_dir(p.parent); self.created_dirs.add(p)

    def put(self, name, raw):
        guard(); relative(name)
        need(type(raw) is bytes and len(raw) <= MAX_MEMBER and
             self.bytes + len(raw) <= MAX_RETAINED, 'Complete retained byte cap')
        path = OUTPUT / name; self.ensure_parent(path)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            os.fchmod(fd, 0o600); offset = 0
            while offset < len(raw):
                guard(); n = os.write(fd, raw[offset:offset+65536])
                need(n > 0, 'Complete retained write'); offset += n
            os.fsync(fd)
        finally:
            os.close(fd)
        sync_dir(path.parent)
        returned, _ = read_file(path, MAX_MEMBER, pin(raw), counted=False)
        need(returned == raw, 'Retained whole-byte equality')
        self.bytes += len(raw); self.completed.add(name)
        return dict(path=name, **pin(raw))

    def obj(self, name, value):
        return self.put(name, encode(value))

    def open_rows(self, name):
        relative(name); path = OUTPUT / name; self.ensure_parent(path)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.fchmod(fd, 0o600); os.fsync(fd); sync_dir(path.parent)
        self.rows[name] = {'fd': fd, 'bytes': 0, 'records': 0, 'complete': False}

    def row(self, name, value):
        guard(); raw = encode(value); r = self.rows[name]
        need(len(raw) <= MAX_ROW_BYTES and r['records'] < 140 and
             self.bytes + len(raw) <= MAX_RETAINED, 'Complete candidate-row cap')
        offset = 0
        while offset < len(raw):
            guard(); n = os.write(r['fd'], raw[offset:]); need(n > 0, 'Complete row write'); offset += n
        os.fsync(r['fd'])
        r['bytes'] += len(raw); r['records'] += 1; self.bytes += len(raw)

    def finish_rows(self, name):
        r = self.rows[name]; os.fsync(r['fd']); os.close(r['fd']); r['fd'] = None
        raw, _ = read_file(OUTPUT/name, MAX_MEMBER, counted=False)
        need(len(raw) == r['bytes'] and raw.endswith(b'\n') and
             len(raw.splitlines()) == r['records'], 'Whole candidate stream/EOF')
        r['complete'] = True; self.completed.add(name)
        return dict(path=name, records=r['records'], **pin(raw))

    def close_rows(self):
        errors = []
        for name, r in self.rows.items():
            if r['fd'] is not None:
                try:
                    os.fsync(r['fd'])
                except BaseException as exc:
                    errors.append({'stage': 'row_fsync:'+name, 'error': repr(exc)})
                finally:
                    os.close(r['fd']); r['fd'] = None
        return errors


def unzip(raw, expected):
    need(pin(raw) == pair(expected), 'Exact whole historical ZIP')
    need(len(raw) >= 22, 'ZIP EOCD present')
    end = struct.unpack('<4s4H2LH', raw[-22:])
    need(end[0] == b'PK\x05\x06' and end[1:3] == (0, 0) and
         end[3] == end[4] == expected['members'] and end[7] == 0 and
         end[5] + end[6] + 22 == len(raw), 'Single-disk complete ZIP EOCD, no suffix')
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(0 < len(infos) <= 256 and len(infos) == len({x.filename for x in infos})
             == expected['members'], 'All unique bounded archive members')
        total = 0; next_header = 0
        for item in infos:
            guard(); relative(item.filename)
            need(not item.is_dir() and not item.flag_bits & 1 and
                 item.compress_type == zipfile.ZIP_STORED and item.compress_size == item.file_size
                 and item.file_size <= MAX_MEMBER and item.header_offset == next_header,
                 'Original stored member, bounded size and contiguous local headers')
            h = struct.unpack('<4s5H3L2H', raw[item.header_offset:item.header_offset+30])
            need(h[0] == b'PK\x03\x04', 'Original local file header')
            next_header = item.header_offset + 30 + h[-2] + h[-1] + item.compress_size
            content = z.read(item)  # zipfile verifies the complete member CRC at EOF.
            need(len(content) == item.file_size, 'Complete member length/CRC/EOF')
            result[item.filename] = content; total += len(content)
        need(next_header == end[6] and total == expected['expanded'] <= MAX_RETAINED + MAX_MEMBER,
             'Complete local member range and expanded-byte cap')
    need({n: pin(b) for n, b in result.items()} == expected['member_pins'],
         'Every frozen historical member pin')
    idx = parse(result['FILE_INDEX.json'])
    need(set(result) == set(idx['files']) | {'FILE_INDEX.json'}, 'Exact historical file index')
    for name, entry in idx['files'].items():
        need(pin(result[name]) == entry['pin'] and len(entry['token']) == 9 and
             entry['token'][6] == len(result[name]), 'Indexed pin and original token size')
    return result


def source_snapshot(expected, store=None):
    mf, mt = read_file(SOURCE/'SOURCE_MANIFEST.json', 128<<10, expected)
    manifest = parse(mf); rows = dict(manifest['files'])
    need('SOURCE_MANIFEST.json' not in rows and 1 <= len(rows) <= 48, 'Finite source manifest')
    rows['SOURCE_MANIFEST.json'] = pin(mf)
    found = set(); directories = 0
    for base, dirs, files in os.walk(SOURCE, followlinks=False):
        guard(); directories += 1; need(directories <= 32, 'Source directory cap')
        for d in dirs:
            need(not (Path(base)/d).is_symlink(), 'No source directory symlink')
        for n in files:
            found.add((Path(base)/n).relative_to(SOURCE).as_posix())
    need(found == set(rows), 'All and only frozen installed source files')
    total = 0; snapshot = {}; bodies = {}
    for name, desc in sorted(rows.items()):
        relative(name); raw, tok = read_file(SOURCE/name, MAX_SOURCE, desc)
        total += len(raw); need(total <= MAX_SOURCE, 'Complete source total cap')
        snapshot[name] = {'pin': pin(raw), 'token': tok}; bodies[name] = raw
        if store is not None:
            store.put('source/'+name, raw)
    need(snapshot['SOURCE_MANIFEST.json']['token'] == mt, 'Stable manifest through source pass')
    return {'manifest': pin(mf), 'total_bytes': total, 'files': snapshot}, bodies


def unwrap(raw):
    value = parse(raw)
    need(type(value) is dict and value.get('isError') is False and
         len(value['content']) == 1 and value['content'][0]['type'] == 'text',
         'Exact saved MCP text envelope')
    return parse(value['content'][0]['text'].encode('utf-8'))


def normal(role, originals, files, h):
    req = parse(originals['request']); start = unwrap(originals['start'])
    status = unwrap(originals['status']); logs = unwrap(originals['logs'])
    job = h[role+'_job_id']; old = h['old_root']
    need(req['host'] == 'rog' and req['executable'] == '/usr/bin/python3'
         and req['cwd'] == old and req['args'] == ['-I', '-B', '-u', old+'/source_package/HOST_RUN.py',
         '--role', role, '--source-sha', h['carrier_manifest']['sha256']], 'Original role/source normal')
    need(req['cpu_quota_percent'] == 100 and req['nice'] == 15 and
         req['memory_max_bytes'] == 512*MIB and 0 < req['timeout_seconds'] <= 300,
         'Original finite host normal resources')
    need(start['job']['id'] == status['job_id'] == logs['job_id'] == job
         and start['reused'] is False and start['job']['launch_state'] == 'launched',
         'Same actual job, single original launch')
    for name in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
        need(start['job'][name] == req[name], 'Original request/start equality: '+name)
    need(status['state'] == 'succeeded' and status['exit_code'] == 0 and
         status['output_complete'] is True and status['output_durable'] is True and
         all(status[k] is False for k in ('timed_out', 'automatic_retry', 'cancelled')),
         'Actual successful complete durable normal')
    streams = {}
    for key in ('stdout', 'stderr'):
        s = logs[key]; need(type(s['bytes_hex']) is str and len(s['bytes_hex']) <= 262144,
                           'Bounded exact stream hex')
        raw = bytes.fromhex(s['bytes_hex']); streams[key] = raw
        need(s['offset'] == 0 and s['eof'] is True and s['size'] == s['next_offset'] == len(raw),
             'Whole original stdout/stderr EOF')
        need(status['log_bytes'][key] == {'seen': len(raw), 'stored': len(raw)} and
             status['log_synced'][key] is True and status['log_truncated'][key] is False and
             status['log_errors'][key] is None, 'Durable complete stream/status relation')
    need(streams['stderr'] == b'', 'Empty successful historical stderr')
    receipt = parse(streams['stdout'])
    need(receipt['passed'] is True and receipt['error'] is None and not receipt['preservation_errors']
         and receipt['role'] == role and receipt['automatic_retry'] is False,
         'Historical authoritative whole-close receipt')
    need(pair(receipt['archive']) == pair(h['archives'][role]) and
         receipt['archive']['members'] == h['archives'][role]['members'] and
         receipt['archive']['path'] == h['archives'][role]['path'] and
         receipt['source_manifest'] == h['carrier_manifest'] and
         receipt['math_manifest'] == h['math_manifest'], 'Receipt/archive/source identity')
    need(receipt['producer_launch_attempts'] == int(role == 'producer') and
         receipt['saved_checker_launch_attempts'] == int(role == 'saved'), 'Historical launch counts')
    need(files['INPUT.original.json'] == req['stdin'].encode('utf-8'), 'Original complete stdin bytes')
    request = parse(files['REQUEST.json'])
    need(request['argv'] == req['args'][3:] and request['input'] == pin(files['INPUT.original.json'])
         and request['source_manifest'] == h['carrier_manifest'] and
         request['math_manifest'] == h['math_manifest'] and request['role'] == role,
         'Archive request / actual normal / input')
    return receipt, streams


def original_sources(files, h):
    before = parse(files['SOURCE_BEFORE.json']); after = parse(files['SOURCE_AFTER.json'])
    need(before == after, 'Historical complete source-before/source-after tokens')
    for prefix, part, mf in [('source/', 'carrier', h['carrier_manifest']),
                              ('math_source/', 'mathematics', h['math_manifest'])]:
        tree = {n[len(prefix):]: b for n, b in files.items() if n.startswith(prefix)}
        need(pin(tree['SOURCE_MANIFEST.json']) == mf, 'Exact original manifest')
        rows = parse(tree['SOURCE_MANIFEST.json'])['files']
        need(set(tree) == set(rows) | {'SOURCE_MANIFEST.json'}, 'Full transitive original source tree')
        for name, expected in rows.items():
            relative(name); need(pin(tree[name]) == expected, 'Every original source body')
        need(before[part]['manifest'] == mf and
             set(before[part]['files']) == set(tree), 'Original source snapshot namespace')
        need(before[part]['root'] == h['old_root'] +
             ('/source_package' if part == 'carrier' else '/math_source'), 'Historical logical source root')
        for name, body in tree.items():
            row = before[part]['files'][name]
            need(row['pin'] == pin(body) and len(row['token']) == 9 and row['token'][6] == len(body),
                 'Original source snapshot pin/token relation')
    need(files['source/provenance/MATH_SOURCE_MANIFEST.json'] == files['math_source/SOURCE_MANIFEST.json'],
         'Carrier provenance mathematical manifest')
    nested = files['source/provenance/MATH_SOURCE_ORIGINALS.zip']
    with zipfile.ZipFile(io.BytesIO(nested)) as z:
        tree = {n[12:]: b for n, b in files.items() if n.startswith('math_source/')}
        need(len(z.infolist()) == len(set(z.namelist())) == len(tree) and set(z.namelist()) == set(tree),
             'Complete nested mathematics source ZIP')
        for item in z.infolist():
            guard(); need(item.file_size == len(tree[item.filename]) and
                          z.read(item) == tree[item.filename], 'Nested source whole-byte CRC equality')


def child(role, files, h):
    request = parse(files['CHILD_REQUEST.json']); result = parse(files['CHILD_PROCESS.json'])
    old = h['old_root']; argv = ['/usr/bin/python3', '-E', '-s', '-S', '-B', '-u',
                                 old+'/math_source/'+('allocation_run.py' if role == 'producer' else 'check_saved.py')]
    if role == 'saved':
        argv += ['--originals', old+'/first_producer_v1/run/math_output']
    argv += ['--output', old+'/first_'+role+'_v1/run/math_output']
    need(request['argv'] == result['argv'] == argv and request['cwd'] == old+'/math_source'
         and request['stdin'] == 'DEVNULL' and request['automatic_retry'] is False
         and request['source_manifest'] == h['math_manifest'], 'Actual child source and role')
    need(result['started'] is True and result['return_code'] == 0 and result['launch_attempts'] == 1
         and result['error'] is None and result['timed_out'] is False and result['automatic_retry'] is False
         and type(result['pid']) is int and result['pid'] > 0, 'Actual original child finished once')
    for key in ('stdout', 'stderr'):
        need(result[key] == pin(files['child.'+key]), 'Exact complete original child stream')
    need(files['child.stderr'] == b'', 'Original child empty successful stderr')
    process = parse(files['PROCESS.json'])
    need(process['error'] is None and not process['preservation_errors'] and
         process['producer_launch_attempts'] == int(role == 'producer') and
         process['saved_checker_launch_attempts'] == int(role == 'saved'), 'Historical work/close outcome')
    return parse(files['child.stdout'])


def admit(producer, saved, source, h, store):
    for files in (producer, saved):
        original_sources(files, h)
    for prefix in ('source/', 'math_source/'):
        need({n: b for n, b in producer.items() if n.startswith(prefix)} ==
             {n: b for n, b in saved.items() if n.startswith(prefix)}, 'Both exact original source trees')
    originals = {k: source['provenance/SAVED_'+v+'.original.json'] for k, v in
                 [('request', 'REQUEST'), ('start', 'START'), ('status', 'STATUS'), ('logs', 'LOGS')]}
    for name, expected in h['originals'].items():
        need(pin(source['provenance/'+name]) == expected, 'Frozen full provenance original')
    sr, ss = normal('saved', originals, saved, h)
    po = {k: saved['producer_originals/NORMAL_'+k+'.original.json']
          for k in ('request', 'start', 'status', 'logs')}
    pr, ps = normal('producer', po, producer, h)
    need(ps['stdout'] == saved['producer_originals/RECEIPT.json'], 'Producer original receipt/normal stdout')
    report = parse(saved['producer_originals/ARCHIVE_REPORT.json'])
    need(report['passed'] is True and report['whole_SHA_CRC_EOF'] is True and
         report['archive'] == pr['archive'] and report['gzip'] == pr['gzip'] and
         report['member_pins'] == {n: pin(b) for n, b in producer.items()}, 'Full producer archival report')
    req = parse(saved['INPUT.original.json']); pa = req['producer_actual']
    need(pair(pa['archive']) == pair(h['archives']['producer']) and
         pa['expected_job_id'] == h['producer_job_id'], 'Saved checker exact producer input binding')
    for name in ('request', 'start', 'status', 'logs'):
        need(pair(pa['normal_originals'][name]) == pin(po[name]), 'Saved input / complete producer normal')
    for name, raw in [('receipt', ps['stdout']), ('archive_report', saved['producer_originals/ARCHIVE_REPORT.json'])]:
        need(pair(pa[name]) == pin(raw), 'Saved input / producer closing original')
    pstdout = child('producer', producer, h); sstdout = child('saved', saved, h)
    state = parse(producer['math_output/STATE.json']); math = parse(producer['math_output/RESULT.json'])
    need(pstdout == state and state['passed'] is True and state['error'] is None and
         'preservation_error' not in state and state['completed_cases'] == 8, 'Complete original solver STATE')
    outputs = {n[12:]: b for n, b in producer.items() if n.startswith('math_output/')}
    need(len(outputs) == 12 and set(outputs) == set(state['outputs']) | {'STATE.json'},
         'All twelve original numerical output files')
    for name, expected in state['outputs'].items():
        need(pin(outputs[name]) == expected, 'Original STATE every complete output')
    need(outputs['SOURCE_BEFORE.json'] == outputs['SOURCE_AFTER.json'], 'Original mathematical source after')
    need(parse(outputs['SOURCE_BEFORE.json']) ==
         {n[12:]: pin(b) for n, b in producer.items() if n.startswith('math_source/')},
         'Original mathematics before/after complete byte tree')
    checked = parse(saved['math_output/RESULT.json'])
    need(sstdout['passed'] is True and sstdout['error'] is None and
         sstdout['preservation_error'] is None and sstdout['RESULT'] == pin(saved['math_output/RESULT.json']),
         'Independent checker stdout/full RESULT')
    need(checked['passed'] is True and checked['error'] is None and checked['checks'] == h['saved_checks']
         and checked['original_pins'] == {n: pin(b) for n, b in outputs.items()},
         'Actual independent checker binds every original byte')
    for name in ('producer_imports', 'new_solver_points', 'new_sqrt_searches', 'physical_model_kernel_codec_calls'):
        need(type(checked[name]) is int and checked[name] == 0, 'Original saved-only scope: '+name)
    need(math['passed'] is True and math['source_manifest'] == h['math_manifest'] and
         math['input'] == pin(producer['math_source/CASES.json']) and math['case_count'] == 8
         and math['records'] == h['actual_points'] == 333 and math['updates'] == h['actual_updates'],
         'Exact original result/source/case/record counts')
    need(math['full_W_global_optimum_claim'] is False and math['hard_codec_gain_claim'] is False,
         'Original conditional scope preserved')
    cases = parse(producer['math_source/CASES.json'])['cases']
    need(len(cases) == len(math['cases']) == len(checked['cases']) == 8 and
         len({c['id'] for c in cases}) == 8, 'All eight original case identities')
    for raw, summary, check in zip(cases, math['cases'], checked['cases']):
        need(raw['id'] == summary['case'] == check['case'] and
             check == {'case': summary['case'], 'status': summary['status'],
                       'gap_upper': summary['global_conditional_gap_upper'],
                       'records': summary['records'], 'updates': summary['updates']},
             'Every original checked case summary and HOLD')
    need(sum(x['status'] == 'CONDITIONAL_GAP_CERTIFIED' for x in math['cases']) == 5 and
         sum(x['status'] == 'BUDGET_HOLD' for x in math['cases']) == 3, 'Unchanged original five/three labels')
    need(parse(producer['RESULT.json'])['result'] == pin(outputs['RESULT.json']) and
         parse(saved['RESULT.json'])['result'] == pin(saved['math_output/RESULT.json']), 'Carrier/result joins')
    root = parse(source['provenance/ROOT_COMPLETE_ADMISSION.original.json'])
    need(root['passed'] is True and root['all_actual_normal_source_input_and_archive_joins_verified'] is True
         and root['producer_archive'] == pair(h['archives']['producer'])
         and root['saved_archive'] == pair(h['archives']['saved'])
         and root['source_manifest'] == h['carrier_manifest'] and root['math_manifest'] == h['math_manifest']
         and root['independent_saved_checks'] == 40147 and root['records'] == 333
         and root['producer_job_id'] == h['producer_job_id'] and root['saved_job_id'] == h['saved_job_id']
         and root['producer_members'] == 52 and root['saved_members'] == 48
         and root['case_count'] == 8 and root['original_target_pass_count'] == 5
         and root['original_HOLD_count'] == 3,
         'Exact historical root admission, separate from new root review')
    store.obj('HISTORICAL_ADMISSION.json', {'passed': True, 'producer_job': h['producer_job_id'],
              'saved_job': h['saved_job_id'], 'member_counts': [len(producer), len(saved)],
              'all_twelve_original_pins': checked['original_pins'], 'checks_of_original_checker': 40147,
              'old_labels': [x['status'] for x in math['cases']],
              'new_solver_points': 0, 'new_gradients': 0, 'new_sqrt_searches': 0})
    store.put('old/PRODUCER.stdout.original', ps['stdout'])
    store.put('old/SAVED.stdout.original', ss['stdout'])
    return cases, math


def bounded(value):
    need(type(value) is F and max(value.numerator.bit_length(), value.denominator.bit_length()) <= 32768,
         'Finite exact arithmetic intermediate cap')
    return value


def rat(value):
    need(type(value) is str and len(value) <= 400 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)/[1-9][0-9]*', value), 'Required operand rational schema')
    n, d = map(int, value.split('/'))
    need(max(n.bit_length(), d.bit_length()) <= 512, 'Required saved operand bit cap')
    q = F(n, d); need(value == text(q), 'Reduced original operand')
    return q


def text(q):
    bounded(q)
    return str(q.numerator)+'/'+str(q.denominator)


def vector(values):
    need(type(values) is list and len(values) == 4, 'Four exact original coordinates')
    return [rat(x) for x in values]


def tighten(raw, summary, trace, trace_pin, case_index, store):
    global POINTS
    need(trace.endswith(b'\n') and pin(trace) == trace_pin, 'Original whole trace and EOF')
    lines = trace.splitlines(keepends=True)
    need(len(lines) == summary['records'] and 1 <= len(lines) <= 130 and
         POINTS + len(lines) <= MAX_ROWS, 'Complete bounded point population')
    case = raw['id']; mu = rat(summary['bounds']['strong_concavity_lower'])
    lower = rat(summary['feasible_value_lower']); old_upper = rat(summary['global_conditional_upper'])
    old_gap = rat(summary['global_conditional_gap_upper']); target = rat(summary['target_gap'])
    need(mu >= 0 and target > 0 and target == rat(raw['target_gap']) and old_upper-lower == old_gap >= 0,
         'Original certified global interval')
    need(rat(raw['c']) > 0 and rat(raw['beta']) >= 0, 'Original nonnegative risk assumptions')
    expected_indices = [list(c) for k in range(1, 5) for c in combinations(range(4), k)]
    for name in ('minus_B', 'cost_C', 'Q'):
        rows = summary['principal_minors'][name]
        need([x['indices'] for x in rows] == expected_indices and
             all(rat(x['determinant']) >= 0 for x in rows), 'Checked full-space PSD principal-minor witnesses')
    filename = 'cases/'+format(case_index, '02d')+'/UPPER_SOURCES.jsonl'
    store.open_rows(filename); best = old_upper; winner = {'kind': 'original_upper'}; candidates = 0
    store.row(filename, {'kind': 'original_upper', 'case': case, 'upper': summary['global_conditional_upper'],
                        'origin': summary['upper_record'], 'original_summary_index': case_index})
    candidates += 1
    r = vector(raw['r']); d = vector(raw['d']); k = rat(raw['constant'])
    need(type(raw['planes']) is list and 1 <= len(raw['planes']) <= 8, 'All original cost planes, finite')
    for j, plane in enumerate(raw['planes']):
        guard(); a = vector(plane['a']); b = rat(plane['b'])
        coefficients = [bounded(r[i]-d[i]-a[i]) for i in range(4)]
        candidate = bounded(k-b+max(coefficients))
        store.row(filename, {'kind': 'original_cost_plane', 'case': case, 'plane': j,
                            'constant': raw['constant'], 'plane_b': plane['b'],
                            'linear_coefficients': [text(v) for v in coefficients],
                            'upper': text(candidate), 'full_space_PSD_from_original_checked_summary': True})
        candidates += 1
        if candidate < best:
            best = candidate; winner = {'kind': 'original_cost_plane', 'plane': j}
    mu_applied = 0
    for i, line in enumerate(lines):
        guard(); need(len(line) <= 65537 and line.endswith(b'\n'), 'Complete original trace row')
        rec = parse(line)
        need(rec['schema'] == 'four_modal_allocation.point.v1' and rec['case'] == case and
             type(rec['index']) is int and rec['index'] == i, 'Every original point once, contiguous order')
        p = rec['point']; alpha = vector(p['alpha']); g = vector(p['approximate_gradient'])
        need(min(alpha) >= 0 and sum(alpha, F(0)) == 1, 'Original feasible point')
        need(type(p['value']) is list and len(p['value']) == 2, 'Original value interval')
        lo, u = map(rat, p['value']); e = rat(p['gradient_error_inf'])
        need(lo <= u and e >= 0 and len(p['supergradient']) == 4, 'Original value and error domains')
        for j, interval in enumerate(p['supergradient']):
            need(type(interval) is list and len(interval) == 2, 'Same saved supergradient coordinate')
            gl, gu = map(rat, interval)
            need(gl <= gu and e >= max(abs(gl-g[j]), abs(gu-g[j])), 'Simultaneous same-gradient error cover')
        source = {'trace': 'TRACE_'+format(case_index, '02d')+'.jsonl', 'trace_pin': trace_pin,
                  'record': i, 'record_original': pin(line), 'kind': rec['kind']}
        if i == summary['lower_record']:
            need(p['alpha'] == summary['best_alpha'] and p['value'][0] == summary['feasible_value_lower'],
                 'Best point and lower remain exact original strings')
            store.put('cases/'+format(case_index, '02d')+'/BEST_POINT.original.json', line)
        if mu == 0:
            store.row(filename, {'kind': 'strong_concavity_skipped', 'case': case, 'source': source,
                                'mu': summary['bounds']['strong_concavity_lower'],
                                'reason': 'original_global_mu_is_zero', 'upper': None})
        else:
            total = bounded(sum(g, F(0))); mean = bounded(total/4)
            projected = [bounded(x-mean) for x in g]
            norm2 = bounded(sum((bounded(x*x) for x in projected), F(0)))
            cross = bounded(sum((bounded(x*x) for x in g), F(0))-bounded(total*total)/4)
            need(norm2 == cross and norm2 >= 0, 'Independent exact projected-norm identity')
            correction = bounded(norm2/(2*mu)); error = bounded(2*e)
            candidate = bounded(u+correction+error)
            store.row(filename, {'kind': 'strong_concavity_tangent', 'case': case, 'source': source,
                                'u': p['value'][1], 'gradient': p['approximate_gradient'],
                                'e': p['gradient_error_inf'], 'mu': summary['bounds']['strong_concavity_lower'],
                                'gradient_mean': text(mean), 'projected_gradient': [text(v) for v in projected],
                                'projected_norm_squared': text(norm2), 'norm_cross_identity': text(cross),
                                'curvature_term': text(correction), 'error_term': text(error), 'upper': text(candidate)})
            mu_applied += 1; candidates += 1
            if candidate < best:
                best = candidate; winner = {'kind': 'strong_concavity_tangent', 'record': i}
        POINTS += 1
    need(type(summary['lower_record']) is int and 0 <= summary['lower_record'] < len(lines),
         'Original best-point owner exists')
    gap = bounded(best-lower)
    need(0 <= gap <= old_gap and best <= old_upper, 'Tightened interval valid; no negative-gap clamping')
    upper_sources = store.finish_rows(filename)
    result = {'case': case, 'original_status': summary['status'], 'original_summary': summary,
              'unchanged_lower': summary['feasible_value_lower'], 'unchanged_best_alpha': summary['best_alpha'],
              'unchanged_target_gap': summary['target_gap'], 'new_upper': text(best), 'new_gap': text(gap),
              'status': 'REFINED_GAP_AT_TARGET' if gap <= target else 'REFINED_HOLD',
              'upper_source': winner, 'complete_upper_sources': upper_sources,
              'original_points_consumed': len(lines), 'mu_positive_points_applied': mu_applied,
              'all_original_planes_consumed': len(raw['planes']), 'upper_candidates': candidates,
              'new_points': 0, 'new_gradient_evaluations': 0, 'new_sqrt_searches': 0,
              'full_W_global_optimum_claim': False, 'hard_codec_gain_claim': False}
    desc = store.obj('cases/'+format(case_index, '02d')+'/RESULT.json', result)
    COMPLETED.append({'case': case, 'result': desc, 'original_status': summary['status'],
                      'status': result['status'], 'new_gap': result['new_gap']})
    return result


def archive_output(store):
    files = {}; expanded = 0
    for base, dirs, names in os.walk(OUTPUT, followlinks=False):
        guard()
        for d in dirs:
            need(not (Path(base)/d).is_symlink(), 'No output directory symlink')
        for n in names:
            p = Path(base)/n; name = p.relative_to(OUTPUT).as_posix(); relative(name)
            need(name not in ('ORIGINALS.zip', 'ARCHIVE_REPORT.json', 'RECEIPT.json', 'FILE_INDEX.json'),
                 'Create-only closing paths unoccupied')
            raw, tok = read_file(p, MAX_MEMBER, counted=False); expanded += len(raw)
            need(expanded <= MAX_RETAINED and len(files) < 192, 'Entire failure/success prefix bounded')
            files[name] = {'pin': pin(raw), 'token': tok, 'write_completed': name in store.completed}
    store.obj('FILE_INDEX.json', {'schema': PROFILE+'.file-index', 'files': files,
                                'candidate_streams': {n: {k: v for k, v in r.items() if k != 'fd'}
                                                      for n, r in store.rows.items()}})
    index, tok = read_file(OUTPUT/'FILE_INDEX.json', MAX_MEMBER, counted=False)
    members = dict(files, **{'FILE_INDEX.json': {'pin': pin(index), 'token': tok, 'write_completed': True}})
    fd = os.open(OUTPUT/'ORIGINALS.zip', os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w+b') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for name, row in sorted(members.items()):
                guard(); raw, tok = read_file(OUTPUT/name, MAX_MEMBER, row['pin'], counted=False)
                need(tok == row['token'], 'Closing prefix file remains unchanged')
                zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_STORED
                zi.external_attr = 0o100600 << 16; z.writestr(zi, raw)
        stream.flush(); os.fsync(stream.fileno())
    sync_dir(OUTPUT)
    raw, tok = read_file(OUTPUT/'ORIGINALS.zip', MAX_ARCHIVE, counted=False)
    expected = dict(pin(raw), members=len(members), expanded=sum(x['pin']['bytes'] for x in members.values()),
                    member_pins={n: x['pin'] for n, x in members.items()})
    verified = unzip(raw, expected)
    need(len(verified) == len(members), 'Entire output archive CRC/EOF verified')
    descriptor = dict(path=str(OUTPUT/'ORIGINALS.zip'), token=tok, **pair(expected),
                      members=len(members), expanded=expected['expanded'])
    report = store.obj('ARCHIVE_REPORT.json', {'passed': True, 'whole_SHA_CRC_EOF': True,
                       'archive': descriptor, 'member_pins': expected['member_pins']})
    return report, descriptor


def main():
    args = argparse.ArgumentParser(); args.add_argument('--source-sha', required=True)
    args = args.parse_args()
    store = None; before = None; history = None; source_expected = None; resources = None
    original_tokens = {}; error = None; closing_errors = []; result = None; archive = None
    try:
        resources = setup()
        need(Path(__file__).absolute() == SOURCE/'RUN_TIGHTEN.py', 'Fixed independent installed entry')
        parents(OUTPUT); need(stat.S_ISDIR(ROOT.lstat().st_mode), 'Existing dedicated installed root')
        OUTPUT.mkdir(mode=0o700); sync_dir(ROOT); store = Store()
        raw_input = sys.stdin.buffer.read((64<<10)+1)
        need(len(raw_input) <= 64<<10, 'Complete bounded normal stdin')
        store.put('INPUT.original.json', raw_input); inp = parse(raw_input)
        need(set(inp) == {'schema', 'profile', 'host', 'source_manifest', 'root_review'} and
             inp['schema'] == PROFILE+'.input' and inp['profile'] == PROFILE and inp['host'] == 'rog',
             'Exact new saved-only input schema')
        source_expected = inp['source_manifest']
        need(source_expected['sha256'] == args.source_sha and re.fullmatch('[0-9a-f]{64}', args.source_sha),
             'Exact source/normal identity')
        review = inp['root_review']
        need(set(review) == {'passed', 'flags', 'actual'} and review['passed'] is True and
             set(review['flags']) == set(FLAGS) and all(x is True for x in review['flags'].values())
             and review['actual'] is None, 'Explicit root review; no future actual prefill')
        store.obj('REQUEST.json', {'argv': sys.argv, 'input': pin(raw_input), 'profile': PROFILE,
                                  'source_manifest': source_expected, 'automatic_retry': False})
        store.obj('RESOURCES.json', resources)
        before, source = source_snapshot(source_expected, store)
        store.obj('SOURCE_BEFORE.json', before); history = parse(source['data/HISTORY.json'])
        data = {}
        for role in ('producer', 'saved'):
            desc = history['archives'][role]
            raw, tok = read_file(desc['path'], 4*MIB, desc); original_tokens[role] = tok
            store.put('originals/'+role+'.ORIGINALS.zip', raw)
            data[role] = unzip(raw, desc)
        cases, original = admit(data['producer'], data['saved'], source, history, store)
        outputs = []
        for i, (raw, summary) in enumerate(zip(cases, original['cases'])):
            name = 'TRACE_'+format(i, '02d')+'.jsonl'
            outputs.append(tighten(raw, summary, data['producer']['math_output/'+name],
                                   original['traces'][name], i, store))
        need(POINTS == history['actual_points'] == sum(x['records'] for x in original['cases']),
             'All 333 original points consumed exactly once')
        result = {'schema': PROFILE+'.result', 'passed': True, 'authority': 'final RECEIPT includes closing',
                  'original_producer': pair(history['archives']['producer']),
                  'original_saved': pair(history['archives']['saved']), 'original_checker_checks': 40147,
                  'case_count': len(outputs), 'original_points_consumed': POINTS, 'cases': outputs,
                  'original_target_count': 5, 'original_HOLD_count': 3,
                  'refined_target_count': sum(x['status'] == 'REFINED_GAP_AT_TARGET' for x in outputs),
                  'refined_HOLD_count': sum(x['status'] == 'REFINED_HOLD' for x in outputs),
                  'new_points': 0, 'new_gradient_evaluations': 0, 'new_sqrt_searches': 0,
                  'original_project_imports': 0, 'H_or_native_calls': 0,
                  'scope': 'same eight conditional allocation models only',
                  'full_W_global_optimum_claim': False, 'hard_codec_gain_claim': False}
        store.obj('RESULT.json', result)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        begin_close()
        if store is not None:
            closing_errors.extend(store.close_rows())
            if before is not None:
                try:
                    after, _ = source_snapshot(source_expected)
                    store.obj('SOURCE_AFTER.json', after)
                    need(after == before, 'New reader whole source before/after unchanged')
                except BaseException as exc:
                    closing_errors.append({'stage': 'source_after', 'error': repr(exc)})
            if history is not None:
                for role, tok in original_tokens.items():
                    try:
                        desc = history['archives'][role]
                        raw, now = read_file(desc['path'], 4*MIB, desc)
                        need(now == tok, 'Historical whole archive unchanged after arithmetic')
                        store.obj('ORIGINAL_'+role.upper()+'_AFTER.json', {'pin': pin(raw), 'token': now})
                    except BaseException as exc:
                        closing_errors.append({'stage': 'original_after:'+role, 'error': repr(exc)})
            try:
                if error is not None or closing_errors:
                    store.obj('FAILED_PREFIX.json', {'error': error, 'closing_errors': closing_errors,
                              'completed_cases': COMPLETED, 'original_points_consumed': POINTS,
                              'partial_is_not_full': True})
                usage = resource.getrusage(resource.RUSAGE_SELF)
                store.obj('PROCESS.json', {'profile': PROFILE, 'error': error, 'preservation_errors': closing_errors,
                          'elapsed_before_archive_seconds': time.monotonic()-START,
                          'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
                          'max_rss_kib': usage.ru_maxrss, 'input_read_bytes': INPUT_READ_BYTES,
                          'work_wall_cap': 45, 'closing_wall_cap': 15, 'absolute_wall_cap': 60,
                          'close_end_from_start': CLOSE_END-START, 'resources': resources,
                          'completed_cases': COMPLETED, 'checks': CHECKS, 'automatic_retry': False,
                          'original_solver_or_checker_launches': 0,
                          'hard_close_guarantees_only_already_fsynced_prefix': True})
                _, archive = archive_output(store)
            except BaseException as exc:
                closing_errors.append({'stage': 'archive_or_failure_preservation', 'error': repr(exc)})
        receipt = {'schema': PROFILE+'.receipt', 'passed': error is None and not closing_errors and archive is not None,
                   'error': error, 'preservation_errors': closing_errors, 'archive': archive,
                   'result': None if result is None else pin(encode(result)),
                   'completed_cases': len(COMPLETED), 'original_points_consumed': POINTS,
                   'elapsed_seconds': time.monotonic()-START, 'checks': CHECKS, 'automatic_retry': False,
                   'new_points': 0, 'new_gradients': 0, 'new_sqrt_searches': 0, 'original_checker_calls': 0}
        raw = encode(receipt)
        if store is not None:
            try:
                store.put('RECEIPT.json', raw)
            except BaseException as exc:
                receipt['passed'] = False
                receipt['preservation_errors'].append({'stage': 'receipt', 'error': repr(exc)})
                raw = encode(receipt)
        guard(); sys.stdout.buffer.write(raw); sys.stdout.buffer.flush(); guard()
        os._exit(0 if receipt['passed'] else 1)


if __name__ == '__main__':
    main()
