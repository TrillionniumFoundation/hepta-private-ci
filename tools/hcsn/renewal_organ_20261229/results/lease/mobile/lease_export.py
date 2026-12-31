"""Lossless, input-free conversion of the two-layer original + two readout edits."""
import io,sys,struct,hashlib,json
from pathlib import Path
def sha(x):return hashlib.sha256(x).hexdigest()
def export(original,lease):
    sys.path.insert(0,str(Path(lease).resolve()))
    from memory_field import parent,child,np
    base=parent(original)
    raw=(Path(lease)/'memory_weights.json').read_bytes()
    assert sha(raw)=='5f504ae5722da0e0a7660b191e0fb3298941ccb357ac2879dd09f67424296a72'
    m=json.loads(raw); c=base.config
    assert base.identity==m['parent'] and base.core_id==m['core']
    assert (c.width,c.layers,c.input_dim,c.initial_boundary,c.initial_ready,c.dt_min,c.dt_max,c.rms_eps)==(64,2,32,.5,.5,.05,1.,1e-6)
    assert len(base.rates)==15
    b=io.BytesIO(); b.write(b'L29J1')
    b.write(struct.pack('>d',c.effective_residual_scale))
    put=lambda a:b.write(np.asarray(a,dtype='>f4').tobytes())
    for prefix in ['input_projection']+['blocks.%d.%s'%(i,k)for i in range(2)for k in ['drive','time','gate','out']]:
        for part in ['weight','bias']:put(base.core[prefix+'.'+part])
    for vec in [base.rates,base.memory_weights]:b.write(vec.astype('>f8').tobytes())
    put(base.readout)
    ids={}
    for k in ['joint','hidden']:
        edit=child(base,m['projections'][k]); ids[k]=edit.identity;put(edit.readout[4:6])
    assert ids['joint']==m['versions']['row']
    return base,m,b.getvalue(),ids
if __name__=='__main__':
    base,m,data,ids=export(*sys.argv[1:3])
    with Path(sys.argv[3]).open('xb')as f:f.write(data)
    print(json.dumps(dict(parent=base.identity,core=base.core_id,versions=ids,bytes=len(data),sha256=sha(data)),sort_keys=True))
