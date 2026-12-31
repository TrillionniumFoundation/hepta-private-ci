"""Cold 0.1B knowledge child. Weight writes and readout never take evaluation data."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from tools.hcsn.grounded_stem_20261230 import hia_child as h
from late_optic import bits

def hash_array(a):
    return sha256(a.astype(np.int8).tobytes()).hexdigest()

def unpack(row):
    h.need(row.shape==(11,),'length')
    if not np.any(row):
        return 0
    h.need(np.all(np.abs(row)==1),'invalid sign')
    v=sum((1<<k) for k,b in enumerate(row) if b>0)
    u=v&1023
    h.need(v.bit_count()%2==0 and (0<u<=1017 or u==1023),'invalid word')
    return u

def run(root,field,dest):
    a=np.fromfile(field,dtype=np.int8).reshape(1017,77).astype(np.int64)
    h.need(np.max(abs(a))==1 and np.count_nonzero(a)==1182*11,'field')
    ref=h.assemble(root)
    old,_,encoded=h.read(ref)
    acts=ref.actions()
    res=dict(reference=ref.digest(),act=acts,shape=list(a.shape),writes=int(np.count_nonzero(a)),
             source=hash_array(a),layers=ref.cfg.layers,numpy=np.__version__)
    del ref
    bank=h.m.Bank(root,h.SCALE,np.column_stack((np.zeros_like(a),old)))
    res['blank']=bank.digest()
    blank,e0,y0=h.read(bank)
    h.need(not blank[:,:77].any() and np.array_equal(blank[:,77:],old) and bank.actions()==acts,'blank')
    child=h.fork(bank)
    child.writable[:,:77]=a
    res['edited']=child.digest()
    observed,e1,y=h.read(child)
    h.need(np.array_equal(observed[:,77:],old) and child.actions()==acts,'protected')
    new=observed[:,:77]
    h.need(np.array_equal(new,a),'readout')
    res.update(blank_error=e0,max_error=e1,read=hash_array(new),old_values=int(old.size),
               old_drift=bits(encoded[:,77:],y[:,77:]),layout_drift=bits(encoded[:,77:],y0[:,77:]),
               edit_drift=bits(y0[:,77:],y[:,77:]))
    # First pass obtains all country identifiers from the inverse-capital relation.
    # Rebuild events from those identifiers alone. No lexical key supplied to pass two.
    first,ea=child.decode(np.arange(1017))
    ids=[unpack(r[11:22]) for r in first]
    ids=[i for i in ids if 1<=i<=1017]
    h.need(len(ids)>0,'no second-hop events')
    second,eb=child.decode(np.array(ids)-1)
    hops=[[unpack(row[11*k:11*(k+1)]) for k in (2,3,4)] for row in second]
    h.need(all(0<v<=1017 for row in hops for v in row),'second hop')
    res['two_hops']=dict(first=1017,second=len(ids),edges=3*len(ids),error=[ea,eb],
        digest=sha256(json.dumps([ids,hops],separators=(',',':')).encode()).hexdigest())
    child.writable[:,:77]=0
    h.need(child.digest()==res['blank'] and bank.digest()==res['blank'],'undo')
    child.writable[:,:77]=a
    h.need(child.digest()==res['edited'] and bank.digest()==res['blank'],'replay')
    with dest.open('xb') as f:
        f.write(new.astype(np.int8).tobytes())
    return res

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
