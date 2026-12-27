"""Read pinned R16 inputs for the R18 exact-real reachability verification.

Only source artifacts are read.  No live model or trading control is changed.
Run on the authorized checkpoint host with config JSON on standard input and
an isolated output directory as argv[1].
"""
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path
import numpy as np

SHA = lambda data: hashlib.sha256(data).hexdigest()


def pinned(path, digest):
    data = Path(path).read_bytes()
    assert SHA(data) == digest
    return data


def tensor(data, key):
    n = int.from_bytes(data[:8], 'little')
    header = json.loads(data[8:8+n])
    item = header[key]
    lo, hi = item['data_offsets']
    dtype = {'F16':'<f2', 'F32':'<f4', 'F64':'<f8'}[item['dtype']]
    return np.frombuffer(data[8+n+lo:8+n+hi], dtype=dtype).reshape(item['shape']).copy()


def base_row(path):
    with Path(path).open('rb')as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
        f.seek(0);n=int.from_bytes(f.read(8),'little');header=json.loads(f.read(n))
        item=header['scorer.3.weight'];lo,hi=item['data_offsets']
        dtype={'F16':'<f2','F32':'<f4'}[item['dtype']]
        f.seek(8+n+lo)
        return np.frombuffer(f.read(hi-lo),dtype=dtype).reshape(item['shape']).copy()


cfg = json.load(sys.stdin)
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
adapter = pinned(cfg['adapter'], '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0')
w = (tensor(adapter, 'model.scorer.3.B').astype('float64') @
     tensor(adapter, 'model.scorer.3.A').astype('float64') +
     base_row(cfg['base']).astype('float64'))[0]
rows = []
provenance = []
root = Path(cfg['cache'])
for directory, digest in (
    (root, 'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
    (root/'merged', '3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175'),
):
    doc = json.loads(gzip.decompress(pinned(directory/'panel1248.gz', digest)))
    assert doc['meta']['adapter'] == SHA(adapter)
    assert doc['inputs'] == SHA((directory/'inputs.json').read_bytes())
    source_rows = {r['slot']:r for r in doc['rows']}
    for filename, digest in doc['blocks']:
        raw = pinned(directory/filename, digest)
        provenance.append(digest)
        with np.load(io.BytesIO(raw), allow_pickle=False) as block:
            for ix,x,s,h in zip(block['ix'],block['Z'],block['S'],block['H'],strict=True):
                r=source_rows.pop(int(ix))
                rows.append((int(ix),int(r['anchor_ms']),x,s,h,r['z'][:7]))
    assert not source_rows
rows.sort(key=lambda r:r[0])
ix,anchor,x,s,h,z=[np.asarray(a) for a in zip(*rows,strict=True)]
z=z.astype('float32')
raw=pinned(Path(cfg['workspace'])/'private.npz',cfg['settled'])
with np.load(io.BytesIO(raw),allow_pickle=False) as private:
    assert np.array_equal(private['ix'],ix) and np.array_equal(private['anchor'],anchor)
    y=private['y'][:,0]
assert len(ix)==len(set(ix))==935
selection=(np.arange(len(ix))>=453)&(y>=0)
assert int(selection.sum())==426
dest=out/'inputs.npz'
with dest.open('xb')as f:
    np.savez(f,x=x[selection],s=s[selection],h=h[selection],z=z[selection],
             y=y[selection],w=w,ix=ix[selection])
record=dict(schema='hepta.wsp.real-extension-inputs.v1',rows=426,
    model_sha256='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204',
    adapter_sha256=SHA(adapter),settlement_sha256=cfg['settled'],
    block_sha256=provenance,export_sha256=SHA(dest.read_bytes()),
    constants='stored F32 x/s/h/z and stored F64 effective row interpreted exactly',
    scope='full four-row real relaxation; retrospective labels; not a live edit')
(out/'inputs.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
