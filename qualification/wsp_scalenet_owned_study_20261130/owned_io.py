"""Private, bounded, whole-byte artifacts for one externally owned study phase.

This does not establish provider ownership, execution-profile qualification, or
successful external fetch. The enclosing runtime supplies those authorities.
"""
import contextlib
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
import zipfile
import numpy as np

ARRAY_CAP = 30 << 20
ARCHIVE_CAP = 32 << 20
JSON_CAP = 4 << 20
EVENT_CAP = 8 << 20
FILE_CAP = 20000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def safe_relative(name):
    p = Path(name)
    if type(name) is not str or not name or p.is_absolute() or '..' in p.parts or str(p) != name:
        raise ValueError('normalized owned relative file name')
    return p


class Store:
    def __init__(self, root):
        self.root = Path(root)
        if not self.root.is_absolute() or self.root.resolve() != self.root:
            raise ValueError('absolute canonical owned output directory')
        self.root.mkdir(mode=0o700, exist_ok=False)
        fsync_dir(self.root)
        fsync_dir(self.root.parent)
        self.files = {}
        self.array_bytes = dict(observations=0, weights=0, causal=0)
        self.started_cpu, self.started_wall = time.process_time(), time.monotonic()
        self.events_bytes = 0
        self.sequence = 0
        self.encoding_work = dict(array_words_copied=0, array_bytes_hashed=0,
                                  durable_file_writes=0, durable_events=0)
        self.current_counter = 0
        self.current_pin = None

    def parents(self, directory):
        relative = directory.relative_to(self.root)
        cursor = self.root
        for component in relative.parts:
            parent, cursor = cursor, cursor / component
            try:
                cursor.mkdir(mode=0o700)
            except FileExistsError:
                if cursor.is_symlink() or not cursor.is_dir():
                    raise ValueError('owned regular directory required')
            else:
                # Persist both the new directory inode and its parent's link
                # before any nested raw artifact can receive an acknowledgment.
                fsync_dir(cursor)
                fsync_dir(parent)

    def sync_ancestors(self, directory):
        directory.relative_to(self.root)
        while True:
            fsync_dir(directory)
            if directory == self.root:
                break
            directory = directory.parent

    def write(self, name, raw, bucket='observations'):
        if type(raw) is not bytes or bucket not in self.array_bytes or len(raw) > ARCHIVE_CAP:
            raise ValueError('bounded owned whole bytes and bucket')
        relative = safe_relative(name)
        if len(self.files) >= FILE_CAP:
            raise ValueError('owned file cap')
        target = self.root / relative
        if target.parent != self.root:
            self.parents(target.parent)
            if target.parent.resolve() != target.parent:
                raise ValueError('owned file parent symlink')
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(raw)
                out.flush()
                os.fsync(out.fileno())
            fsync_dir(target.parent)
        except BaseException:
            # Preserve any partial original write for the external owner.
            raise
        actual = target.read_bytes()
        if actual != raw:
            raise ValueError('whole written artifact changed')
        record = dict(path=name, bucket=bucket, **pin(actual))
        self.files[name] = record
        self.encoding_work['durable_file_writes'] += 1
        return record

    def array(self, value, bucket='observations'):
        torch = sys.modules.get('torch')
        if torch is not None and isinstance(value, torch.Tensor):
            value = value.detach().cpu().contiguous().numpy()
        if not isinstance(value, np.ndarray) or value.dtype.hasobject or value.dtype.kind not in 'biuf':
            raise ValueError('plain finite numeric artifact array')
        if value.dtype.byteorder == '>':
            raise ValueError('little-endian artifact words')
        value = np.ascontiguousarray(value)
        raw = value.tobytes()
        if len(raw) > ARRAY_CAP:
            raise ValueError('individual array cap')
        self.encoding_work['array_words_copied'] += value.size
        self.encoding_work['array_bytes_hashed'] += len(raw)
        identity = pin(raw)
        name = 'arrays/' + bucket + '/' + identity['sha256'] + '.bin'
        if name not in self.files:
            if self.array_bytes[bucket] + len(raw) > ARRAY_CAP:
                raise ValueError('complete ' + bucket + ' raw-array bucket cap')
            self.write(name, raw, bucket)
            self.array_bytes[bucket] += len(raw)
        elif self.read(name) != raw:
            raise ValueError('retained array word identity changed')
        return dict(kind='raw-array-v1', path=name, shape=list(value.shape),
                    dtype=value.dtype.str, finite=bool(np.isfinite(value).all()), **identity)

    def encode(self, value, bucket='observations'):
        torch = sys.modules.get('torch')
        if isinstance(value, np.ndarray) or (torch is not None and isinstance(value, torch.Tensor)):
            return self.array(value, bucket)
        if isinstance(value, np.generic):
            return self.encode(value.item(), bucket)
        if value is None or type(value) in (bool, int, str):
            return value
        if type(value) is float:
            if not math.isfinite(value):
                raise ValueError('finite scalar artifact')
            return value
        if type(value) is bytes:
            name = 'bytes/' + bucket + '/' + hashlib.sha256(value).hexdigest() + '.bin'
            if name not in self.files:
                self.write(name, value, bucket)
            return dict(kind='whole-bytes-v1', path=name, **pin(value))
        if isinstance(value, (list, tuple)):
            return [self.encode(x, bucket) for x in value]
        if isinstance(value, dict) and all(type(k) is str for k in value):
            return {k: self.encode(v, bucket) for k, v in value.items()}
        raise TypeError('unsupported artifact value ' + type(value).__name__)

    def json(self, name, value, bucket='observations'):
        encoded = self.encode(value, bucket)
        raw = canonical(encoded) + b'\n'
        if len(raw) > JSON_CAP:
            raise ValueError('whole JSON cap')
        record = self.write(name, raw, bucket)
        return dict(value=encoded, artifact=record)

    def read(self, name):
        path = self.root / safe_relative(name)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > ARCHIVE_CAP:
                raise ValueError('bounded regular owned file')
            raw = stream.read(ARCHIVE_CAP + 1)
        if name in self.files and pin(raw) != {k: self.files[name][k] for k in ('bytes', 'sha256')}:
            raise ValueError('whole retained artifact pin differs')
        return raw

    def adopt(self, name, bucket='observations'):
        if name in self.files or bucket not in self.array_bytes:
            raise ValueError('new externally written owned artifact only')
        raw = self.read(name)
        with (self.root / name).open('rb') as stream:
            os.fsync(stream.fileno())
        self.sync_ancestors((self.root / name).parent)
        record = dict(path=name, bucket=bucket, **pin(raw))
        self.files[name] = record
        return record

    def event(self, kind, value, bucket='observations'):
        encoded = self.encode(value, bucket)
        record = dict(sequence=self.sequence, kind=kind, value=encoded)
        raw = canonical(record) + b'\n'
        if len(raw) > JSON_CAP or self.events_bytes + len(raw) > EVENT_CAP:
            raise ValueError('durable event cap')
        path = self.root / 'EVENTS.jsonl'
        flags = os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW
        if self.sequence == 0:
            flags |= os.O_CREAT | os.O_EXCL
        fd = os.open(path, flags, 0o600)
        with os.fdopen(fd, 'ab') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if self.sequence == 0:
            fsync_dir(self.root)
        self.events_bytes += len(raw)
        self.sequence += 1
        self.encoding_work['durable_events'] += 1
        return encoded

    def current(self, value):
        raw = canonical(self.encode(value)) + b'\n'
        if len(raw) > JSON_CAP:
            raise ValueError('bounded progress receipt')
        target = self.root / 'CURRENT.json'
        temporary = self.root / ('CURRENT.%d.tmp' % self.current_counter)
        self.current_counter += 1
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if self.current_pin is not None and pin(target.read_bytes()) != self.current_pin:
            raise ValueError('previous owned progress changed')
        if self.current_pin is None and target.exists():
            raise ValueError('foreign progress file')
        os.replace(temporary, target)
        fsync_dir(self.root)
        self.current_pin = pin(raw)

    def prefix(self, name, bucket='observations'):
        store = self
        class Prefix(list):
            def append(self, record):
                store.event(name, record, bucket)
                super().append(record)
        return Prefix()

    def pack(self, bucket):
        if bucket not in self.array_bytes:
            raise ValueError('fixed pack bucket')
        for name in ('EVENTS.jsonl', 'CURRENT.json'):
            path = self.root / name
            if path.exists():
                raw = path.read_bytes()
                self.files[name] = dict(path=name, bucket='observations', **pin(raw))
        # Retain bounded partial writes and the original financial quote too.
        # Their existence never upgrades an incomplete phase to COMPLETED.
        for path in self.root.rglob('*'):
            if not path.is_file():
                continue
            name = str(path.relative_to(self.root))
            if name.endswith('.zip') or name in self.files:
                continue
            parts = Path(name).parts
            assigned = parts[1] if len(parts) >= 3 and parts[0] in ('arrays', 'bytes') else 'observations'
            if assigned not in self.array_bytes:
                raise ValueError('unclassified original partial file')
            self.adopt(name, assigned)
        members = sorted((x for x in self.files.values() if x['bucket'] == bucket), key=lambda x: x['path'])
        manifest = dict(schema='hepta-scalenet-owned-pack-v1', bucket=bucket, files=members,
                        complete_raw_bytes=sum(x['bytes'] for x in members))
        raw_manifest = canonical(manifest) + b'\n'
        name = bucket.upper() + '.zip'
        target = self.root / name
        with zipfile.ZipFile(target, mode='x', compression=zipfile.ZIP_STORED) as archive:
            archive.writestr('PACK_MANIFEST.json', raw_manifest)
            for item in members:
                archive.writestr(item['path'], self.read(item['path']))
        if target.stat().st_size > ARCHIVE_CAP:
            raise ValueError('whole owned pack exceeds32MiB input contract')
        with target.open('rb') as stream:
            os.fsync(stream.fileno())
        fsync_dir(self.root)
        raw = target.read_bytes()
        with zipfile.ZipFile(target) as archive:
            if archive.testzip() is not None or len(archive.infolist()) != len(members) + 1:
                raise ValueError('whole original pack CRC/member failure')
            if archive.read('PACK_MANIFEST.json') != raw_manifest:
                raise ValueError('whole original pack manifest failure')
            for item in members:
                if pin(archive.read(item['path'])) != {k: item[k] for k in ('bytes', 'sha256')}:
                    raise ValueError('whole original pack member hash failure')
        return dict(path=name, **pin(raw), manifest_sha256=hashlib.sha256(raw_manifest).hexdigest(),
                    member_count=len(members) + 1, every_crc_and_member_checked=True)


class Budget:
    def __init__(self, store, cpu_seconds, wall_seconds, origins=None):
        if not (0 < cpu_seconds <= 3300 and 0 < wall_seconds <= 3300):
            raise ValueError('fixed research-profile cooperative bounds')
        self.store, self.cpu_limit, self.wall_limit = store, cpu_seconds, wall_seconds
        self.cpu_start, self.wall_start = (store.started_cpu, store.started_wall) if origins is None else origins
        self.scope, self.work, self.last_stamp, self.last_current = None, None, None, 0.0
        self.all_work = {}

    def __call__(self):
        cpu = time.process_time() - self.cpu_start
        wall = time.monotonic() - self.wall_start
        # This is cooperative; the enclosing runtime still owns the hard wall,
        # process-group cleanup and conservative costs after interruption.
        if self.work is not None:
            stamp = tuple(self.work.get(k) for k in ('steps_started', 'optimizer_updates',
                'paired_rows_attempted', 'optimizer_updates_completed'))
            now = time.monotonic()
            if stamp != self.last_stamp or now - self.last_current >= 1.0:
                self.store.current(dict(scope=self.scope, work=dict(self.work),
                    cpu_seconds=cpu, wall_seconds=wall, incomplete_phase=True))
                self.last_stamp, self.last_current = stamp, now
        if cpu >= self.cpu_limit or wall >= self.wall_limit:
            raise TimeoutError('owned study cooperative budget exhausted')

    @contextlib.contextmanager
    def phase(self, name):
        if name in self.all_work:
            raise ValueError('unique owned phase')
        parent_scope, parent_work, parent_stamp = self.scope, self.work, self.last_stamp
        work = {}
        self.all_work[name] = work
        self.scope, self.work, self.last_stamp = name, work, None
        self.store.event('PHASE_STARTED', dict(name=name, parent=parent_scope))
        cpu, wall = time.process_time(), time.monotonic()
        completed = False
        try:
            self()
            yield work
            self()
            self.store.event('PHASE_COMPLETED', dict(name=name, work=work))
            completed = True
        except BaseException as exc:
            self.store.event('PHASE_FAILED', dict(name=name, error_type=type(exc).__name__,
                message=str(exc)[:512], work=work, remaining_work_unknown=True))
            raise
        finally:
            work['outer_phase_cpu_seconds'] = time.process_time() - cpu
            work['outer_phase_wall_seconds'] = time.monotonic() - wall
            work['parent_phase'] = parent_scope
            work['outer_phase_cpu_excluding_children'] = max(0.0, work['outer_phase_cpu_seconds'] - work.get('nested_phase_cpu_seconds', 0.0))
            work['outer_phase_wall_excluding_children'] = max(0.0, work['outer_phase_wall_seconds'] - work.get('nested_phase_wall_seconds', 0.0))
            self.store.current(dict(scope=name, work=work, incomplete_phase=not completed))
            if parent_work is not None:
                parent_work['nested_phase_cpu_seconds'] = parent_work.get('nested_phase_cpu_seconds', 0.0) + work['outer_phase_cpu_seconds']
                parent_work['nested_phase_wall_seconds'] = parent_work.get('nested_phase_wall_seconds', 0.0) + work['outer_phase_wall_seconds']
            self.scope, self.work, self.last_stamp = parent_scope, parent_work, parent_stamp


class Pack:
    def __init__(self, path, expected, bucket):
        self.path = Path(path)
        if self.path.is_symlink() or not self.path.is_file() or self.path.stat().st_size > ARCHIVE_CAP:
            raise ValueError('bounded whole original pack')
        raw = self.path.read_bytes()
        if pin(raw) != expected:
            raise ValueError('whole external pack commitment differs')
        # Use the very bytes whose external whole-file commitment was checked.
        self.archive = zipfile.ZipFile(io.BytesIO(raw))
        names = self.archive.namelist()
        if len(names) != len(set(names)) or len(names) > FILE_CAP:
            raise ValueError('complete original ZIP names')
        for info in self.archive.infolist():
            safe_relative(info.filename)
            if info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 1 or info.file_size > ARCHIVE_CAP:
                raise ValueError('bounded whole stored original members')
        if self.archive.testzip() is not None:
            raise ValueError('complete original ZIP CRC')
        manifest_raw = self.archive.read('PACK_MANIFEST.json')
        if len(manifest_raw) > JSON_CAP:
            raise ValueError('bounded whole manifest')
        self.manifest = json.loads(manifest_raw)
        if canonical(self.manifest) + b'\n' != manifest_raw:
            raise ValueError('canonical unambiguous original manifest')
        if self.manifest.get('schema') != 'hepta-scalenet-owned-pack-v1' or self.manifest.get('bucket') != bucket:
            raise ValueError('pack schema/bucket')
        self.files = {r['path']: r for r in self.manifest['files']}
        if len(self.files) != len(self.manifest['files']) or set(names) != set(self.files) | {'PACK_MANIFEST.json'}:
            raise ValueError('complete original exact member set')
        for name in self.files:
            safe_relative(name)
            self.read(name)
        if sum(r['bytes'] for r in self.files.values()) != self.manifest['complete_raw_bytes']:
            raise ValueError('pack complete raw byte count')

    def read(self, name):
        safe_relative(name)
        if name not in self.files:
            raise ValueError('undeclared original pack member')
        info = self.archive.getinfo(name)
        record = self.files[name]
        if (info.file_size != record['bytes'] or info.file_size > ARCHIVE_CAP
                or info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 1):
            raise ValueError('whole stored unencrypted member')
        raw = self.archive.read(name)
        if pin(raw) != {k: record[k] for k in ('bytes', 'sha256')}:
            raise ValueError('whole original member hash differs')
        return raw

    def json(self, name):
        raw = self.read(name)
        if len(raw) > JSON_CAP:
            raise ValueError('bounded complete JSON member')
        return json.loads(raw)

    def array(self, descriptor):
        if descriptor.get('kind') != 'raw-array-v1':
            raise ValueError('raw array descriptor')
        raw = self.read(descriptor['path'])
        if pin(raw) != {k: descriptor[k] for k in ('bytes', 'sha256')}:
            raise ValueError('array descriptor commitment')
        dtype = np.dtype(descriptor['dtype'])
        shape = descriptor['shape']
        if dtype.hasobject or dtype.kind not in 'biuf' or dtype.byteorder == '>' or any(type(n) is not int or n < 0 for n in shape):
            raise ValueError('numeric bounded array metadata')
        if math.prod(shape) * dtype.itemsize != len(raw):
            raise ValueError('complete array extent')
        value = np.frombuffer(raw, dtype=dtype).reshape(shape).copy()
        if value.dtype.kind == 'f' and not np.isfinite(value).all():
            raise ValueError('finite original artifact array')
        value.flags.writeable = False
        return value

    def close(self):
        self.archive.close()
