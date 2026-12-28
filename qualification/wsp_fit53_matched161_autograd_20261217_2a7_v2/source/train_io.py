"""Narrow round-local training reader; no evaluator or compiler imports."""
from pathlib import Path
import hashlib,io,json,os
import numpy as np

def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def save(p,x):
    p=Path(p)
    with p.open('xb') as f:f.write(canonical(x)+b'\n');f.flush();os.fsync(f.fileno())

class RoundInputs:
    ALLOWED={'R_HEAD.npz','REPRESENTATIONS.npz','GROUPS.json'}
    def __init__(self,directory,expected):
        self.root=Path(directory);raw=(self.root/'TRAIN_INPUT_MANIFEST.json').read_bytes()
        if sha(raw)!=expected:raise ValueError('round training manifest pin')
        m=json.loads(raw);self.records={r['path']:r for r in m['files']};self.ledger=[]
        if set(self.records)!=self.ALLOWED or len(m['files'])!=3:raise ValueError('strict training allowlist')
    def raw(self,name):
        if name not in self.ALLOWED:raise PermissionError('forbidden training input '+name)
        p=self.root/'train_inputs'/name
        if not p.resolve().is_relative_to((self.root/'train_inputs').resolve()):raise ValueError('training symlink escape')
        b=p.read_bytes();r=self.records[name]
        if (len(b),sha(b))!=(r['bytes'],r['sha256']):raise ValueError('training input changed')
        self.ledger.append({'path':name,'role':'round-train','bytes':len(b),'sha256':sha(b)})
        return b
    def json(self,name):return json.loads(self.raw(name))
    def npz(self,name):
        with np.load(io.BytesIO(self.raw(name)),allow_pickle=False) as a:return {k:a[k].copy() for k in a.files}

def protocol(root,expected):
    raw=(root/'PROTOCOL_FROZEN.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('protocol pin')
    p=json.loads(raw)
    for name,pin in p['source_pins'].items():
        if sha((root/name).read_bytes())!=pin:raise ValueError('source pin '+name)
    return p
