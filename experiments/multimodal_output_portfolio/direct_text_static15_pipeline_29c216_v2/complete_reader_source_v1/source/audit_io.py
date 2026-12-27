"""Finite byte/namespace/normal evidence checks, with no execution API."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import time
import zipfile

WORK_SECONDS = 360
OUTPUT_CAP = 96 << 20
REPORT_CAP = 16 << 20
CHECK_CAP = 16 << 20


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError('duplicate JSON key')
            result[k] = v
        return result
    def bad(value):
        raise ValueError('nonfinite JSON token')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('utf8')


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def file_state(s):
    return {k: getattr(s, k) for k in
            ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')}


def stable(path, cap, expected=None, *, keep=True, single_link=True):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap
                or (single_link and before.st_nlink != 1)):
            raise ValueError('bounded regular immutable input')
        h = hashlib.sha256()
        chunks = []
        remaining = before.st_size
        while remaining:
            b = os.read(fd, min(1 << 20, remaining))
            if not b:
                raise ValueError('premature original EOF')
            h.update(b)
            if keep:
                chunks.append(b)
            remaining -= len(b)
        if os.read(fd, 1) or file_state(os.fstat(fd)) != file_state(before):
            raise ValueError('original file changed during read')
        p = {'bytes': before.st_size, 'sha256': h.hexdigest()}
        if expected is not None and p != {k: expected[k] for k in ('bytes', 'sha256')}:
            raise ValueError('whole input byte/SHA identity differs: ' + str(path))
        return b''.join(chunks) if keep else p
    finally:
        os.close(fd)


def name_ok(name):
    if type(name) is not str or not name or len(name) > 1024 or '\\' in name or '\x00' in name:
        return False
    p = PurePosixPath(name)
    return (not p.is_absolute() and str(p) == name and len(p.parts) <= 16
            and all(x not in ('', '.', '..') for x in name.split('/')))


class Audit:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(mode=0o700, exist_ok=False)
        syncdir(self.output.parent)
        self.started = time.monotonic()
        self.count = 0
        self.stage = 'initial'
        self.last = None
        self.saved = {}
        self.bytes_saved = 0
        self.stream = (self.output / 'CHECKS.jsonl').open('xb')
        self.events = {}

    def bound(self):
        if time.monotonic() - self.started > WORK_SECONDS:
            raise TimeoutError('readonly cooperative work boundary')

    def check(self, name, condition, detail=None):
        self.bound()
        self.count += 1
        row = {'index': self.count, 'stage': self.stage, 'name': name, 'passed': bool(condition)}
        if detail is not None:
            row['detail'] = detail
        raw = encoded(row)
        if self.stream.tell() + len(raw) > CHECK_CAP:
            raise ValueError('bounded readonly check stream')
        self.stream.write(raw)
        self.last = row
        if self.count % 128 == 0 or not condition:
            self.flush()
        if not condition:
            raise AssertionError(name)

    def flush(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())

    def save(self, name, value, *, raw=False):
        if not name_ok(name) or '/' in name:
            raise ValueError('flat owned output filename')
        b = value if raw else encoded(value)
        if type(b) is not bytes or len(b) > REPORT_CAP or self.bytes_saved + len(b) > OUTPUT_CAP:
            raise ValueError('bounded owned output')
        p = self.output / name
        with p.open('xb') as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        syncdir(self.output)
        if stable(p, REPORT_CAP) != b:
            raise ValueError('owned output full readback differs')
        result = pin(b)
        self.saved[name] = result
        self.bytes_saved += len(b)
        return result

    def event(self, name, value):
        if not name_ok(name) or '/' in name or not name.endswith('.jsonl'):
            raise ValueError('owned finite event stream')
        if name not in self.events:
            self.events[name] = (self.output/name).open('xb')
        f = self.events[name]
        raw = encoded(value)
        if f.tell()+len(raw)>REPORT_CAP:
            raise ValueError('event stream bound')
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

    def close(self):
        for f in self.events.values():
            if not f.closed:
                f.flush();os.fsync(f.fileno());f.close()
        if not self.stream.closed:
            self.flush()
            self.stream.close()
            syncdir(self.output)


class Archive:
    """One original fd, every member streamed completely before selected reads."""
    def __init__(self, role, descriptor, audit):
        self.role, self.descriptor, self.audit = role, descriptor, audit
        self.file = os.fdopen(os.open(descriptor['path'], os.O_RDONLY | os.O_NOFOLLOW), 'rb')
        before_stat = os.fstat(self.file.fileno())
        self.before = file_state(before_stat)
        if not stat.S_ISREG(before_stat.st_mode) or before_stat.st_nlink != 1 or before_stat.st_size > 96 << 20:
            self.file.close()
            raise ValueError('bounded original archive file')
        digest = hashlib.sha256()
        size = 0
        while True:
            b = self.file.read(1 << 20)
            if not b:break
            size += len(b);digest.update(b)
        self.raw_pin = {'bytes':size,'sha256':digest.hexdigest()}
        if (self.raw_pin != {k:descriptor[k] for k in ('bytes','sha256')}
                or file_state(os.fstat(self.file.fileno())) != self.before):
            self.file.close()
            raise ValueError('same-fd original archive whole SHA/EOF')
        self.file.seek(-22, os.SEEK_END)
        end = self.file.read(22)
        audit.check(role + '.EOCD_at_exact_EOF', len(end) == 22 and end[:4] == b'PK\x05\x06'
                    and end[-2:] == b'\x00\x00')
        self.file.seek(0)
        self.z = zipfile.ZipFile(self.file)
        infos = self.z.infolist()
        audit.check(role + '.member_count', len(infos) == descriptor['members'])
        audit.check(role + '.no_archive_comment', self.z.comment == b'')
        self.members = {}
        offsets = set()
        total = 0
        for info in infos:
            n = info.filename
            audit.check(role + '.namespace:' + n, name_ok(n) and n not in self.members
                        and not info.is_dir() and info.header_offset not in offsets)
            offsets.add(info.header_offset)
            mode = (info.external_attr >> 16) & 0xffff
            audit.check(role + '.regular:' + n, stat.S_IFMT(mode) in (0, stat.S_IFREG)
                        and not info.flag_bits & 1 and info.compress_type in (0, 8)
                        and 0 <= info.file_size <= 18 << 20)
            total += info.file_size
            audit.check(role + '.expanded_cap:' + n, total <= 96 << 20)
            digest, size = hashlib.sha256(), 0
            with self.z.open(info) as f:
                while True:
                    b = f.read(1 << 20)
                    if not b:
                        break
                    size += len(b)
                    if size > info.file_size:
                        raise ValueError('ZIP member overrun')
                    digest.update(b)
                audit.check(role + '.CRC_EOF:' + n, size == info.file_size and f.read(1) == b'',
                            {'bytes':size,'sha256':digest.hexdigest()})
            self.members[n] = {'bytes': size, 'sha256': digest.hexdigest()}
        self.total = total
        audit.save(role.upper() + '_ARCHIVE_INVENTORY.json', {
            'original': descriptor, 'members': self.members, 'total_bytes': total,
            'all_member_SHA_CRC_EOF': True, 'no_members_executed_or_extracted': True})

    def read(self, name, cap=16 << 20):
        if name not in self.members or self.members[name]['bytes'] > cap:
            raise ValueError('missing or over-bound saved member: ' + name)
        with self.z.open(name) as f:
            b = f.read(self.members[name]['bytes'] + 1)
            if f.read(1) or pin(b) != self.members[name]:
                raise ValueError('saved member identity changed: ' + name)
        return b

    def json(self, name, cap=16 << 20):
        return parse(self.read(name, cap))

    def close(self):
        if self.file.closed:
            return
        self.z.close()
        current = file_state(os.fstat(self.file.fileno()))
        self.file.close()
        self.audit.check(self.role + '.fd_state_after', current == self.before)
        self.audit.check(self.role + '.whole_SHA_after', stable(self.descriptor['path'], 96 << 20,
                          keep=False) == self.raw_pin)


def unwrap(value):
    if type(value) is dict and set(value) == {'status', 'value'}:
        if value['status'] != 'fulfilled':
            raise ValueError('failed saved tool invocation')
        value = value['value']
    if type(value) is not dict or value.get('isError') is True or 'content' not in value:
        raise ValueError('successful original tool wrapper required')
    blocks = value['content']
    if len(blocks) != 1 or blocks[0].get('type') != 'text':
        raise ValueError('one original JSON text block required')
    result = parse(blocks[0]['text'])
    if value.get('structuredContent') is not None and value['structuredContent'] != result:
        raise ValueError('tool text/structured representations disagree')
    return result


def normal(binding, audit):
    values = {}
    for key in ('request', 'start', 'status', 'logs'):
        descriptor = binding['normal'][key]
        raw = stable(descriptor['path'], 2 << 20, descriptor)
        audit.save('NORMAL_' + key.upper() + '.original.json', raw, raw=True)
        values[key] = parse(raw) if key == 'request' else unwrap(parse(raw))
    req, start, status, logs = (values[k] for k in ('request', 'start', 'status', 'logs'))
    audit.check('normal.job', start['job']['id'] == status['job_id'] == logs['job_id'] == binding['job_id'])
    audit.check('normal.launch', start['launch']['ok'] is True and start['reused'] is False)
    audit.check('normal.exact_original_request', req == binding['original_normal_request'])
    for k in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        audit.check('normal.request_field:' + k, start['job'][k] == req[k])
    audit.check('normal.success', status['state'] == 'succeeded' and type(status['exit_code']) is int
                and status['exit_code'] == 0 and status['output_complete'] is True
                and status['output_durable'] is True and status['terminal_publication_confirmed'] is True)
    audit.check('normal.no_retry_timeout_cancel', all(status[k] is False for k in
                ('automatic_retry', 'timed_out', 'cancelled')))
    streams = {}
    for key in ('stdout', 'stderr'):
        rec = logs[key]
        raw = bytes.fromhex(rec['bytes_hex'])
        audit.check('normal.stream:' + key, rec['offset'] == 0 and rec['next_offset'] == rec['size'] == len(raw)
                    and rec['eof'] is True and rec['text'].encode('utf8') == raw)
        audit.check('normal.durable:' + key, status['log_bytes'][key] == {'seen': len(raw), 'stored': len(raw)}
                    and status['log_synced'][key] is True and status['log_errors'][key] is None
                    and status['log_truncated'][key] is False)
        audit.save('normal_' + key + '.original', raw, raw=True)
        streams[key] = raw
    audit.check('normal.648_0', len(streams['stdout']) == 648 and streams['stderr'] == b'')
    audit.save('ORIGINAL_NORMAL_SUMMARY.json', {'job_id': binding['job_id'],
        'state': status['state'], 'exit_code': status['exit_code'],
        'streams': {k: pin(v) for k, v in streams.items()},
        'original_science_not_replayed': True})
    return values, streams
