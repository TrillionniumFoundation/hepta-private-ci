"""Standard-library consumer for fixed, signed Q24, mode-major representative keys."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import zlib

HERE = Path(__file__).resolve().parent
MODES = ('pen', 'optical', 'voice')
Q = 1 << 24
SIZE = 3 * 4 * 10 * 384 * 4


def need(x):
    if not x:
        raise ValueError('invalid signed representative readout')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def opened(folder, expected_lock_sha256):
    """Host supplies a separately retained lock, never the file's self-assertion."""
    root = Path(folder)
    raw = (root / 'LOCK.json').read_bytes()
    need(sha(raw) == expected_lock_sha256)
    lock = json.loads(raw)
    text = (root / 'KEYS.i32.z.base64').read_bytes()
    need(sha(text) == lock['base64_sha256'])
    data = base64.b64decode(text.strip(), validate=True)
    need(sha(data) == lock['compressed_sha256'])
    values = zlib.decompress(data)
    need(len(values) == SIZE and sha(values) == lock['raw_sha256'])
    return values


def read(keys, mode, vector, count):
    """Return ten pre-activation scores, with a null leader at a highest-score tie."""
    need(type(keys) is bytes and len(keys) == SIZE and mode in MODES)
    need(type(count) is int and 1 <= count <= 4 and len(vector) == 384)
    need(all(type(v) is int and -Q <= v <= Q for v in vector))
    out = []
    for d in range(10):
        group = []
        for k in range(count):
            pos = ((MODES.index(mode)*4 + k)*10 + d)*384*4
            w = struct.unpack_from('<384i', keys, pos)
            need(all(-Q <= v <= Q for v in w))
            group.append(sum(x*y for x, y in zip(w, vector, strict=True)))
        out.append(max(group))
    best = max(out)
    return dict(scores_q48=out, leader=out.index(best) if out.count(best)==1 else None,
                authority='DENY_ALL')
