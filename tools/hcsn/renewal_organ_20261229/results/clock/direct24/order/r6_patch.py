"""None of these functions overwrites state or parameters of the parent."""
from pathlib import Path
import hashlib,json,sys,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_model as m
def profile(cell):
    return dict(identity=cell.identity,core_id=cell.core_id,parent=cell.parent,
                serialized_sha256=hashlib.sha256(cell.dumps()).hexdigest(),
                prefix_hex=cell.core[m.KEY][:2].tobytes().hex())
def write():
    source=m.o.load_cells()['fast']
    dst=m.child(1/32)
    assert source.identity==m.PIN and source.core_id!=dst.core_id
    assert dst.parent==source.identity
    changes={}
    for k,w in source.core.items():
        if dst.core[k].tobytes()!=w.tobytes():
            changes[k]=np.flatnonzero(w.ravel()!=dst.core[k].ravel()).tolist()
    assert changes=={m.KEY:[0,1]}
    for x in ('readout','rates','memory_weights'):
        assert getattr(source,x).tobytes()==getattr(dst,x).tobytes()
    assert m.table(dst)==next(v['coeff']for v in json.loads((HERE/'r6_grid.json').read_bytes())['rows']if v['bias']==1/32)
    patch={'offsets':changes,'old':profile(source),'new':profile(dst),'dtype':'little-endian F32'}
    return patch
def apply(cell,patch,undo=False):
    side,other=('new','old') if undo else ('old','new')
    if profile(cell)!=patch[side] or patch['offsets']!={m.KEY:[0,1]}:raise ValueError('inapplicable identity')
    core=dict(cell.core)
    w=core[m.KEY].copy()
    raw=bytes.fromhex(patch[other]['prefix_hex'])
    if len(raw)!=8:raise ValueError('length')
    w[:2]=np.frombuffer(raw,dtype='<f4')
    core[m.KEY]=w
    rebuilt=m.Stem(cell.config,core,cell.readout,cell.rates,cell.memory_weights,encoder=cell.encoder,
               backend=cell.backend,parent=patch[other]['parent'],contract=cell.contract,exact_receipt=cell.exact_receipt)
    check=m.Stem.loads(rebuilt.dumps())
    if profile(check)!=patch[other]:raise ValueError('post-write identity')
    return check
def test():
    if not __debug__:raise RuntimeError('assertions required')
    record=write()
    original=m.o.load_cells()['fast']
    b=apply(original,record)
    c=apply(b,record,True)
    assert c.dumps()==original.dumps()
    for f,args in [(apply,(b,record)),(apply,(original,record,True)),
           (b.validate_state,(original.initial(),)),(original.validate_state,(b.initial(),))]:
        try:f(*args)
        except ValueError:pass
        else:raise AssertionError('wrong source or stale state')
    return record
if __name__=='__main__':print(json.dumps(test(),indent=1,sort_keys=True))
