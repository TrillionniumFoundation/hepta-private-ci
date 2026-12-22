"""Bounded deterministic event I/O and exact displays."""
from pathlib import Path
import gzip
import hashlib
import json
import os
from fractions import Fraction as F

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

def read(path, identity=None):
    raw = Path(path).read_bytes()
    if identity is not None:
        need(pin(raw) == identity, 'input pin '+str(path))
    return raw

def json_read(path, identity=None):
    raw = read(path, identity)
    return json.loads(gzip.decompress(raw) if str(path).endswith('.gz') else raw)

class Writer:
    def __init__(self, root, cap=536870912):
        self.root, self.cap, self.bytes, self.manifest = Path(root), cap, 0, []
        self.root.mkdir(exist_ok=False, parents=True)

    def save(self, name, raw):
        need(self.bytes+len(raw) <= self.cap, 'output cap')
        path = self.root/name
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        self.bytes += len(raw)
        result = dict(name=name, **pin(raw))
        self.manifest.append(result)
        return result

    def json(self, name, value):
        raw = jb(value)
        return self.save(name, gzip.compress(raw, mtime=0) if name.endswith('.gz') else raw)

    def finish(self):
        return self.json('OUTPUT_MANIFEST.json', self.manifest.copy())

def scalar(x):
    return dict(exact=str(x), display=float(x))

def compare(values, baseline):
    delta = [a-b for a,b in zip(values, baseline)]
    return dict(root=scalar(delta[0]), negative_states=sum(x<0 for x in delta),
                positive_states=sum(x>0 for x in delta), zero_states=sum(x==0 for x in delta),
                minimum=scalar(min(delta)), negative_indices=[i for i,x in enumerate(delta) if x<0])

def values(path, identity=None):
    return list(map(F, json_read(path, identity)['values_exact']))
