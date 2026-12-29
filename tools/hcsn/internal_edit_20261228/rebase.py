"""Reconstruct a specific internal version without importing the phrase weight program."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np

from .local import Local
from .infer import Reader
from .route import route


def reconstruct(parent,edits,lanes,identities,prefix):
    d = parent.shape[0]
    if (type(prefix) is not int or not 0<=prefix<61 or parent.shape!=(d,d)
            or edits.shape!=(64,d) or lanes.shape!=(64,) or identities.shape!=(61,)
            or parent.dtype!=np.float32 or edits.dtype!=np.float32
            or not np.array_equal(lanes,np.arange(64)%4) or not np.isfinite(edits).all()):
        raise ValueError('invalid prefix or payload')
    w = parent.copy()
    for i in range(prefix+4):
        row = 2*int(lanes[i])
        w[row::8] += edits[i]
        w[row+1::8] -= edits[i]
    if sha256(w.tobytes()).hexdigest()!=identities[prefix]:
        raise ValueError('wrong replayed matrix identity')
    return w


class Version(Local):
    def weight(self,name):
        if name=='blocks.0.drive.weight':
            self.modified.add(name)
            self.used.add(name)
            return self.current
        return Reader.weight(self,name)

    def load_edits(self,path,pin):
        data = path.read_bytes()
        if sha256(data).hexdigest()!=pin:
            raise ValueError('wrong journal')
        with np.load(BytesIO(data),allow_pickle=False) as z:
            self.rows,self.lanes,self.fingerprints = z['deltas'],z['lanes'],z['fingerprints']
        self.parent_drive = Reader.weight(self,'blocks.0.drive.weight')
        self.current = self.parent_drive
        self.epoch = 0

    def select(self,prefix,expected):
        if expected!=self.epoch:
            raise ValueError('stale local generation')
        candidate = reconstruct(self.parent_drive,self.rows,self.lanes,self.fingerprints,prefix)
        self.current = candidate
        self.epoch += 1
        return self.epoch


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('models','root','receipts'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    p.add_argument('prefix',type=int,nargs='+')
    p.add_argument('--text',action='append')
    a = p.parse_args()
    pins = {r['size']:r['manifest'] for r in map(json.loads,(a.receipts/'build.jsonl').read_text().splitlines())}
    journal = json.loads((a.receipts/'diagnostic.json').read_bytes())[a.size]['journal']['file_sha256']
    with Version(a.models/a.size,a.root/'drive'/a.size,pins[a.size]) as model:
        model.load_edits(a.root/'journals'/(a.size+'.npz'),journal)
        gen = 0
        for prefix in a.prefix:
            gen = model.select(prefix,gen)
            report = dict(size=a.size,generation=gen,prefix=prefix,
                          identity=sha256(model.current.tobytes()).hexdigest())
            if a.text:
                report.update(route(model,a.text))
            print(json.dumps(report),flush=True)
