"""Replay the single-head experiment on an independent precomputed input projection."""
import base64
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import zlib
import hashlib

import numpy as np


def need(v, reason):
    if not v:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bound(path, sha):
    need(digest(path.read_bytes()) == sha, path.name)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(study, handoff, reader, windows):
    s = bound(study,'884c43becf5d9f7e596d5087499694099ad7c597b870e29a7e51ec7577f1976c')
    transport = bound(handoff,'3fa1b1b506010e0d6aa17f529981f627cd5db7ecd44b3fcefe050dd2e5151cdb')
    binary = digest(reader.read_bytes())
    need(binary == 'ae3e9d5243c51d2942b4a2e014203665ef7f15ce0b64be0352271d21811d9668', 'consumer')
    status = s.local(windows, 'desktop.b64', 'models')
    need(status == 'complete','four fits')
    body = Path('desktop.b64').read_bytes()
    data = json.loads(zlib.decompress(base64.b64decode(body,validate=True)))
    x, y, g, k = s.windows(windows)
    need([digest(a.tobytes()) for a in (x,y,g,k)] == data['projection'], 'input')
    runs = []
    for f in range(4):
        outer = data['outer'][f]['arms'][2]
        packed = (Path('models')/f'M{f}.bin').read_bytes()
        need(len(packed) == 11164 and digest(packed) == data['locked'][f]['models'][2], 'stored')
        dense = packed[:144] + struct.pack('<2755d',*struct.unpack('<2755f',packed[144:]))
        mask = (g-1)//2 == f
        raw = np.ascontiguousarray(x[mask],dtype='<f4')
        need(len(raw) == 2280 and np.array_equal(y[mask],np.repeat(np.arange(19),120)), 'fold')
        with tempfile.TemporaryDirectory(dir='/dev/shm') as td:
            base = Path(td)
            (base/'model').write_bytes(dense)
            raw.tofile(base/'windows')
            pred, record = transport.read(reader,base/'model',base/'windows',len(raw))
        changed = pred == y[mask]
        hits = int(changed.sum())
        need(hits == outer['hits'] and record['pred'] == outer['pred'], 'native classifications')
        runs.append(dict(fold=f, packed=digest(packed), expanded=digest(dense),
                         inputs=digest(raw.tobytes()), hits=hits, record=record))
    print(json.dumps(dict(receipt=digest(body),reader=binary,folds=runs),sort_keys=True))


if __name__=='__main__':
    run(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
