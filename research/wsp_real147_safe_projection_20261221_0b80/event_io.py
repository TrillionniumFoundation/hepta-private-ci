"""Bounded output custody and explicit scientific-input open scope."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import sys
from export_inputs import need, pin


def json_bytes(value):
    output = io.BytesIO()
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'), allow_nan=False)
    for fragment in encoder.iterencode(value):
        raw = fragment.encode()
        need(output.tell()+len(raw)+1 <= 16*1024**2, 'single expanded JSON output cap')
        output.write(raw)
    output.write(b'\n')
    return output.getvalue()


class Writer:
    def __init__(self, root, total=64*1024**2, reserve=1024**2):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.total, self.reserve, self.size, self.records = total, reserve, 0, []

    def save(self, name, raw, terminal=False):
        need(type(raw) is bytes and len(raw) <= 4*1024**2, 'single stored output cap')
        need(not name.startswith('/') and '..' not in Path(name).parts, 'relative output filename')
        cap = self.total-(0 if terminal else self.reserve)
        need(self.size+len(raw) <= cap, 'whole output precharge/reserve')
        self.size += len(raw)
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        record = dict(name=name, **pin(raw))
        self.records.append(record)
        return record

    def json(self, name, value, terminal=False):
        raw = json_bytes(value)
        return self.save(name, gzip.compress(raw, mtime=0) if name.endswith('.gz') else raw, terminal)


def install_scope(read_paths, output_root):
    allowed = {os.path.abspath(str(path)) for path in read_paths}
    root = os.path.abspath(str(output_root))
    summary = dict(read_open_events=0, write_open_events=0, other_open_events=0)
    accesses = {}

    def audit(event, args):
        if event == 'open':
            path, mode, flags = args
            need(isinstance(path, (str, bytes, os.PathLike)), 'no arbitrary descriptor opens after scope')
            name = os.path.abspath(os.fsdecode(path))
            writing = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            need(name.startswith(root+os.sep) if writing else name in allowed, 'closed Python open scope: '+name)
            kind = 'write_open_events' if writing else 'read_open_events'
            summary[kind] += 1
            need(len(accesses) < 4000 or name in accesses, 'bounded open path map')
            counts = accesses.setdefault(name, dict(reads=0, writes=0))
            counts['writes' if writing else 'reads'] += 1
        elif event.startswith(('socket.', 'subprocess.')) or event in ('os.system', 'os.fork', 'os.posix_spawn', 'os.exec'):
            raise ValueError('no external execution/network in scientific phase')
    sys.addaudithook(audit)
    return summary, accesses
