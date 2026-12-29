"""Bounded, independent reads of already-produced Q13 evidence. No execution API."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import time
import zipfile

MF_SHA = 'b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871'
CORE_SHA = '50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad'
ARCHIVE_SHA = '580776193c4545467cf309dc246f74c6b45dd965056d5d70223fb995be1ede65'
RECEIPT_SHA = 'fb513246115df717e3f4600b5ceccc8f50bc9abe36c1cef7fa89a82ccff7e586'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d:
                raise ValueError('duplicate JSON key')
            d[k] = v
        return d
    def bad(value):
        raise ValueError('nonfinite JSON token: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def stable(path, cap, expected=None):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError('bounded regular evidence required')
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(fd, min(1 << 20, remaining))
            if not chunk:
                raise ValueError('premature evidence EOF')
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise ValueError('evidence grew during read')
        after = os.fstat(fd)
        attrs = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        if any(getattr(before, k) != getattr(after, k) for k in attrs):
            raise ValueError('evidence identity changed')
        raw = b''.join(chunks)
        if expected is not None and pin(raw) != {k: expected[k] for k in ('bytes', 'sha256')}:
            raise ValueError('evidence whole bytes/SHA mismatch: ' + str(path))
        return raw
    finally:
        os.close(fd)


def name_ok(name):
    if type(name) is not str or len(name) > 512 or '\\' in name or '\x00' in name:
        return False
    p = PurePosixPath(name)
    return not p.is_absolute() and str(p) == name and all(x not in ('', '.', '..') for x in name.split('/')) and len(p.parts) <= 12


class Audit:
    def __init__(self, output):
        self.output = Path(output)
        self.output.mkdir(mode=0o700, parents=False, exist_ok=False)
        syncdir(self.output.parent)
        self.started = time.monotonic()
        self.count = 0
        self.stage = 'initial'
        self.last = None
        self.check_stream = (self.output / 'CHECKS.jsonl').open('xb')

    def bound(self):
        if time.monotonic() - self.started > 45:
            raise TimeoutError('readonly cooperative 45 seconds')

    def check(self, name, value, detail=None):
        self.bound()
        self.count += 1
        self.last = {'index': self.count, 'stage': self.stage, 'name': name, 'passed': bool(value)}
        if detail is not None:
            self.last['detail'] = detail
        row = encoded(self.last)
        if self.check_stream.tell() + len(row) > 16 << 20:
            raise ValueError('bounded check log exceeded')
        self.check_stream.write(row)
        if self.count % 256 == 0 or not value:
            self.check_stream.flush()
            os.fsync(self.check_stream.fileno())
        if not value:
            raise AssertionError(name)

    def save(self, name, value, raw=False):
        if not name_ok(name) or '/' in name:
            raise ValueError('flat owned report name')
        data = value if raw else encoded(value)
        if len(data) > 8 << 20:
            raise ValueError('bounded report')
        path = self.output / name
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        syncdir(self.output)
        if stable(path, 8 << 20) != data:
            raise ValueError('owned report readback')
        return pin(data)

    def close(self):
        self.check_stream.flush()
        os.fsync(self.check_stream.fileno())
        self.check_stream.close()
        syncdir(self.output)


class Archive:
    def __init__(self, path, expected, audit):
        self.path = Path(path)
        self.audit = audit
        self.raw_pin = pin(stable(path, 80 << 20, expected))
        self.file = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb')
        self.before = os.fstat(self.file.fileno())
        self.z = zipfile.ZipFile(self.file)
        self.members = {}
        infos = self.z.infolist()
        audit.check('archive_member_bound', 0 < len(infos) <= 5000)
        audit.check('archive_no_comment', self.z.comment == b'')
        total = 0
        for info in infos:
            audit.check('archive_namespace:' + info.filename, name_ok(info.filename) and info.filename not in self.members)
            mode = (info.external_attr >> 16) & 0xFFFF
            audit.check('archive_plain:' + info.filename, not info.is_dir() and not (info.flag_bits & 1) and not stat.S_ISLNK(mode) and info.file_size <= 2 << 20)
            total += info.file_size
            audit.check('archive_raw_cap:' + info.filename, total <= 80 << 20)
            h = hashlib.sha256()
            size = 0
            with self.z.open(info) as f:
                while True:
                    data = f.read(1 << 16)
                    if not data:
                        break
                    size += len(data)
                    h.update(data)
                    if size > info.file_size:
                        raise ValueError('ZIP member overrun')
                audit.check('archive_EOF_CRC:' + info.filename, not f.read(1) and size == info.file_size)
            self.members[info.filename] = {'bytes': size, 'sha256': h.hexdigest()}
        self.total = total
        audit.save('ARCHIVE_INVENTORY.json', {'archive': self.raw_pin, 'members': self.members, 'raw_bytes': total, 'CRC_EOF_all': True})

    def read(self, name):
        if name not in self.members:
            raise ValueError('missing archive member: ' + name)
        with self.z.open(name) as f:
            raw = f.read(self.members[name]['bytes'] + 1)
            self.audit.check('member_original:' + name, pin(raw) == self.members[name] and not f.read(1))
            return raw

    def json(self, name):
        return parse(self.read(name))

    def descriptor(self, name, relative=None):
        return {'path': name if relative is None else relative, **self.members[name]}

    def close(self):
        self.z.close()
        after = os.fstat(self.file.fileno())
        attrs = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        self.audit.check('archive_file_unchanged', all(getattr(self.before, k) == getattr(after, k) for k in attrs))
        self.file.close()
        self.audit.check('archive_final_whole_SHA', pin(stable(self.path, 80 << 20)) == self.raw_pin)


def unwrap(value):
    # Saved Promise.allSettled and raw MCP wrappers are distinct from payload.
    if set(value) == {'status', 'value'}:
        if value['status'] != 'fulfilled':
            raise ValueError('failed saved tool invocation')
        value = value['value']
    if 'content' not in value or value.get('isError') is True:
        raise ValueError('complete successful tool wrapper required')
    blocks = value['content']
    if len(blocks) != 1 or blocks[0].get('type') != 'text':
        raise ValueError('one complete original JSON text block')
    result = parse(blocks[0]['text'])
    if value.get('structuredContent') is not None and value['structuredContent'] != result:
        raise ValueError('tool structured/text representations disagree')
    return result


def read_normal(binding, audit):
    originals = {}
    for label in ['request', 'start', 'status', 'logs']:
        d = binding['normal'][label]
        raw = stable(d['path'], 2 << 20, d)
        audit.save('NORMAL_' + label.upper() + '.original.json', raw, raw=True)
        originals[label] = parse(raw) if label == 'request' else unwrap(parse(raw))
    req, start, status, logs = [originals[k] for k in ['request', 'start', 'status', 'logs']]
    audit.check('normal_job_identity', start['job']['id'] == status['job_id'] == logs['job_id'] == binding['job_id'])
    audit.check('normal_launch_once', start['launch']['ok'] is True and start['reused'] is False)
    for key in ['args', 'cwd', 'executable', 'host', 'idempotency_key']:
        audit.check('normal_start_request:' + key, start['job'][key] == req[key])
    audit.check('normal_original_entry', req['args'] == ['-I', '-B', '-u', binding['source_root'] + '/source/run_once.py', binding['source_root'], binding['output_root']])
    audit.check('normal_original_identity', req['idempotency_key'] == binding['idempotency_key'] and req['host'] == 'rog' and req['executable'] == '/usr/bin/python3.14')
    audit.check('normal_original_resources', req['timeout_seconds'] == 150 and req['memory_max_bytes'] == 1 << 30 and req['cpu_quota_percent'] == 100 and req['nice'] == 15)
    audit.check('normal_terminal', status['state'] in ['succeeded', 'failed'] and status['output_complete'] is True and status['output_durable'] is True and status['terminal_publication_confirmed'] is True)
    audit.check('normal_no_retry_timeout_cancel', all(status[k] is False for k in ['automatic_retry', 'timed_out', 'cancelled']))
    streams = {}
    for label in ['stdout', 'stderr']:
        stream = logs[label]
        raw = bytes.fromhex(stream['bytes_hex'])
        audit.check('normal_full_stream:' + label, stream['offset'] == 0 and stream['size'] == stream['next_offset'] == len(raw) and stream['eof'] is True and stream['text'].encode() == raw and len(raw) <= 1 << 20)
        audit.check('normal_stream_durable:' + label, status['log_bytes'][label] == {'seen': len(raw), 'stored': len(raw)} and status['log_errors'][label] is None and status['log_synced'][label] is True and status['log_truncated'][label] is False)
        audit.save('normal_' + label + '.original', raw, raw=True)
        streams[label] = raw
    audit.save('ORIGINAL_NORMAL_SUMMARY.json', {'job_id': binding['job_id'], 'state': status['state'], 'exit_code': status['exit_code'], 'streams': {k: pin(v) for k, v in streams.items()}, 'source_normal_not_rewritten': True})
    return originals, streams
