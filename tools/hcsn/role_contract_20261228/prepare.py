"""Freeze the offline per-role input and independently verify the digest chain."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import zlib

import numpy as np
from ..device_readout_20261228.device import panel_input
from ..device_readout_20261228.guard import NativeGuard,UNIT,EPS
from ..device_readout_20261228.emit import dig


def digest(x):
    return sha256(x).digest()


def decoded(logits,prior):
    size=logits['size']
    x=np.frombuffer(zlib.decompress(base64.b64decode(logits['raw'],validate=True)),dtype='<i8').reshape(16,28)
    if (prior['size']!=size or not prior['passed'] or prior['inputs']!=logits['inputs'] or
        prior['weight_sha256']!=logits['weight'] or prior['output']!=logits['output'] or
        dig(x)!=logits['logit_sha256'] or not ((x>=-8*UNIT)&(x<=8*UNIT)).all()):
        raise ValueError('not bound to forward run')
    return x


def capture(root,record,prior,guard):
    x=decoded(record,prior)
    data=json.loads((root/'hcsn_brier_guard_20261228/reserve/panel.json').read_bytes())
    features,permit=panel_input([r['y'][:16] for r in data[:8]])
    q=np.rint(features[:1].astype(float)*UNIT).astype('<i8')
    if dig(q)!=record['inputs']:
        raise ValueError('input stream')
    action=x[:,20:24]
    verify=x[:,16:20]
    legal=permit[0]
    choice=guard(action/UNIT,verify/UNIT,legal)
    if not np.array_equal(choice,prior['decisions']):
        raise ValueError('guard changed decisions on the declared regular panel')
    rows=np.column_stack([x,q[0,:,8:12],legal,choice]).astype('<i8')
    source=digest(b''.join(bytes.fromhex(guard.info[k]) for k in ['source_sha256','core_sha256'])
                  +digest(Path(__file__).with_name('role.rs').read_bytes()))
    blob=b''.join(bytes.fromhex(record[k]) for k in ['weight','output','inputs'])+source+rows.tobytes()
    return dict(size=record['size'],sha256=sha256(blob).hexdigest(),guard=guard.info['core_sha256'],
                payload=base64.b64encode(zlib.compress(blob,9)).decode())


def recheck(row,lines):
    raw=zlib.decompress(base64.b64decode(row['payload'],validate=True))
    if sha256(raw).hexdigest()!=row['sha256'] or len(raw)!=4864:
        raise ValueError('sealed records')
    defs=[bytes.fromhex(s.split()[1]) for s in lines if s.startswith('definition ')]
    if len(set(defs))!=11 or len(defs)!=11 or any(len(x)!=32 for x in defs):
        raise ValueError('invalid role definitions')
    trace=digest(raw[:128])
    decisions=[]
    for k,x in enumerate(np.frombuffer(raw[128:],'<i8').reshape(16,37)):
        scores=x[:28].reshape(7,4)
        cost=x[28:32]
        routes=((x[32:36]==1)&(scores[4]+EPS>0)).astype('<i8')
        budget=scores[3]-np.minimum(cost,UNIT-cost)
        select=np.array([x[36],0,0,0],'<i8')
        decisions.append(int(x[36]))
        fields=[*scores[:4],select,scores[4],budget,routes,scores[5],scores[6]]
        trace=digest(trace+k.to_bytes(8,'little')+x.tobytes())
        for d,y in zip(defs,fields,strict=False):
            trace=digest(trace+d+y.tobytes())
        trace=digest(defs[-1]+trace)
    expected=f'events 16 outputs 176 rejected 77 wire 1 link {trace.hex()} choices {decisions}'
    if lines[-1]!=expected:
        raise ValueError('link mismatch')
    return dict(size=row['size'],choices=decisions,link=trace.hex(),definitions=[d.hex() for d in defs],
                sealed=row['sha256'],denied_mutations=77,invalid_wire_rejected=1)


def records(root):
    def read(path):
        values=list(map(json.loads,path.read_text().splitlines()))
        if len({v['size'] for v in values})!=len(values):
            raise ValueError('duplicate scope')
        return {r['size']:r for r in values}
    base=read(root/'hcsn_rust_consume_20261228/forward.jsonl')
    loaded=read(root/'hcsn_role_contract_20261228/logits.jsonl')
    with tempfile.TemporaryDirectory() as tmp:
        guard=NativeGuard(tmp)
        return [capture(root,l,base[k],guard) for k,l in loaded.items()]


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('research',type=Path)
    a=p.parse_args()
    for row in records(a.research):
        print(json.dumps(row,sort_keys=True))
