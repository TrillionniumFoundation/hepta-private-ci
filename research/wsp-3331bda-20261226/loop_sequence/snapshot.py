"""Use only checksum-verified local inputs, loaded at runtime."""
import os
for key in ('MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
import sys
sys.dont_write_bytecode=True
from pathlib import Path
import importlib.util
import json
from hashlib import sha256
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('LOOPED_WSP_ROOT','/tmp/loop-wsp-faa5fa4f'))
PINS=json.loads((HERE.parent/'looped'/'pins.json').read_text())
assert PINS['commit']=='faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd'
assert PINS['repo']=='mbzuai-oryx/LoopedWSP'
assert sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest()==(
    '8426ce0e656f808eccf2e15d8f32fa9ca13ad3fc354c89f8106d6cb64a833eaa')
if not __debug__:
    raise RuntimeError('Enable invariant checks')
VERIFIED={}
for file in ['weights/run.py']+['weights/networks/'+name+'.'+ext
                 for name in ('checker','hanoi','parity') for ext in ('npz','json')]:
    VERIFIED[file]=sha256((ROOT/file).read_bytes()).hexdigest()
    assert VERIFIED[file]==PINS['sha256'][file]
spec=importlib.util.spec_from_file_location('official_sequence_runner',ROOT/'weights/run.py')
up=importlib.util.module_from_spec(spec)
spec.loader.exec_module(up)


def sources(*keys):
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ('snapshot.py',*keys)}


def arrays(task):
    data={}
    with np.load(ROOT/'weights/networks'/(task+'.npz'),allow_pickle=False) as arc:
        for key in arc.files:
            if not key.endswith('.shape'):
                continue
            name=key[:-6]
            a=np.zeros(tuple(arc[key]))
            i=arc[name+'.idx']
            assert len(i)==len(np.unique(i))
            a.flat[i]=arc[name+'.val']
            assert np.isfinite(a).all()
            data[name]=a
    return data
