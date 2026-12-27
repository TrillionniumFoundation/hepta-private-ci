"""Create-only bounded original evidence. Any failed write poisons the stream."""
from pathlib import Path
import hashlib
import json
import os


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def write_once(path, raw):
    path = Path(path)
    with path.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        done = 0
        while done < len(raw):
            n = f.write(raw[done:])
            if not n:
                raise OSError('short terminal write')
            done += n
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError('terminal readback')


class Evidence:
    def __init__(self, root, unresolved_type):
        self.root = Path(root)
        self.limit_error = unresolved_type
        self.poison = None
        self.written = {'RELATIONS.jsonl': 0, 'TARGETS.bin': 0}
        self.streams = {}
        self.objects = []
        self.closed = False
        for name in self.written:
            p = self.root / name
            self.streams[name] = p.open('xb', buffering=0)
            os.fchmod(self.streams[name].fileno(), 0o600)

    def _append(self, name, raw, cap):
        if self.closed or self.poison:
            raise OSError('evidence stream is closed or poisoned')
        if self.written[name] + len(raw) > cap:
            raise self.limit_error('evidence_cap:' + name)
        old = self.written[name]
        try:
            at = 0
            f = self.streams[name]
            while at < len(raw):
                n = f.write(raw[at:])
                if not n:
                    raise OSError('partial record write')
                at += n
                self.written[name] += n
            os.fsync(f.fileno())
        except BaseException as exc:
            self.poison = {'name': name, 'offset': old, 'written_prefix_bytes': self.written[name]-old,
                           'error': type(exc).__name__, 'complete_record': False}
            raise
        self.objects.append({'file': name, 'offset': old, 'bytes': len(raw),
                             'sha256': hashlib.sha256(raw).hexdigest()})

    def target(self, column, values):
        if len(values) != 4 or not 0 <= column < 504:
            raise ValueError('target framing')
        raw = column.to_bytes(4, 'little') + b'\0' * 4
        for v in values:
            if abs(v).bit_length() > 564:
                raise ValueError('fixed target capacity')
            raw += bytes([v < 0]) + b'\0' * 7 + abs(v).to_bytes(72, 'little')
        if len(raw) != 328:
            raise ValueError('target exact frame')
        self._append('TARGETS.bin', raw, 165312)

    def record(self, value):
        raw = json_bytes(value)
        if len(raw) > 2097152:
            raise self.limit_error('single_record_2MiB')
        self._append('RELATIONS.jsonl', raw, 16777216)

    def witness(self, value):
        if self.poison or self.closed:
            raise OSError('witness after incomplete stream')
        raw = json_bytes(value)
        if len(raw) > 2097152:
            raise self.limit_error('witness_2MiB')
        write_once(self.root / 'INCOMPATIBILITY_WITNESS.json', raw)

    def finish(self):
        errors = []
        for name, stream in self.streams.items():
            try:
                stream.close()
            except BaseException as exc:
                errors.append({'name': name, 'error': type(exc).__name__})
        self.closed = True
        files = []
        for name in self.written:
            p = self.root / name
            raw = p.read_bytes()
            if len(raw) != self.written[name]:
                raise OSError('stream actual extent')
            for o in (x for x in self.objects if x['file'] == name):
                part = raw[o['offset']:o['offset']+o['bytes']]
                if len(part) != o['bytes'] or hashlib.sha256(part).hexdigest() != o['sha256']:
                    raise OSError('complete object readback')
            files.append({'name': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        result = {'schema': 'pocket4.rank4-compatibility.evidence-index.v1', 'files': files,
                  'objects': self.objects, 'poison': self.poison, 'close_errors': errors,
                  'only_indexed_records_are_complete': True}
        encoded = json_bytes(result)
        if len(encoded) > 262144:
            raise OSError('evidence index cap')
        write_once(self.root / 'EVIDENCE_INDEX.json', encoded)
        if self.poison or errors:
            raise OSError('incomplete evidence streams')
        return result
