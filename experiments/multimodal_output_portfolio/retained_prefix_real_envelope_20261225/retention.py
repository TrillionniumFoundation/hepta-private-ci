"""Create-only bounded originals and a synchronous attempted-work journal."""
import hashlib
import json
import os
import time
from pathlib import Path
from interval_core import wire

RAW_CAP = 120*1024*1024
FAILURE_RESERVE = 8*1024*1024


def json_bytes(value):
    return (json.dumps(wire(value), ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False)+'\n').encode('utf-8')


class Store:
    def __init__(self, root, seconds):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        self.started, self.seconds = time.monotonic(), seconds
        self.bytes, self.sequence = 0, 0
        self.journal = (self.root/'JOURNAL.jsonl').open('xb')

    def write(self, name, raw):
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Output paths must remain within this attempt')
        if self.bytes+len(raw) > RAW_CAP:
            raise RuntimeError('Fixed raw-output cap exhausted; no numerical conclusion')
        path = self.root/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        self.bytes += len(raw)

    def save_json(self, name, value):
        self.write(name, json_bytes(value))

    def event(self, event, **data):
        if {'sequence', 'event', 'elapsed_seconds'} & data.keys():
            raise ValueError('Journal metadata names must not be overwritten')
        elapsed = time.monotonic()-self.started
        self.sequence += 1
        row = {'sequence': self.sequence, 'event': event, 'elapsed_seconds': elapsed, **data}
        raw = (json.dumps(wire(row), ensure_ascii=False, sort_keys=True,
                          separators=(',', ':'), allow_nan=False)+'\n').encode('utf-8')
        if self.bytes+len(raw) > RAW_CAP:
            raise RuntimeError('Fixed journal-output cap exhausted')
        self.journal.write(raw); self.journal.flush(); os.fsync(self.journal.fileno())
        self.bytes += len(raw)
        if time.monotonic()-self.started >= self.seconds:
            raise TimeoutError('Cooperative deadline observed after journal retention')

    def failure(self, details):
        raw = json_bytes(details)
        if len(raw) > FAILURE_RESERVE:
            raise RuntimeError('Failure metadata exceeded its separate fixed reserve')
        with (self.root/'FAILURE.json').open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())

    def close(self):
        self.journal.close()


def file_manifest(root):
    answer = {}
    for path in sorted(Path(root).rglob('*')):
        if path.is_file():
            data = path.read_bytes()
            answer[str(path.relative_to(root))] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    return answer
