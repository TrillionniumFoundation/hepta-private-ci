"""A fast-pair discrepancy modulates the cost of overriding a prior sign."""
import numpy as np
import json
from r2_assign import open_fields,m,need,sha,save,BIND
def matrix(c):
    v=np.zeros(24)
    v[:4]=[1.,0.,-5/16,-3/4]
    for triple,x in [((0,0,0),c),((0,0,1),2*c),((0,1,1),c)]:
        v[4+m.TRIPLES.index(triple)]=x
    return m.frozen_field(np.array([-v/2,v/2]))
BINDING={**BIND,'version':2,'parent_field':'2da7da0ee94f60cbd554615597b5038acb6d4c97fe503e12a49be7ce9a4de7e3'}
def write(d,src):
    parent=open_fields(src)
    need(m.field_hash(parent['coupled'])==BINDING['parent_field'],'parent')
    fields={k:matrix(c)for k,c in [('shape',8192),('flat',0),('scaled',512)]}
    blob=m.dumps_fields(fields,BINDING)
    with (d/'cubic.npz').open('xb')as f:f.write(blob)
    save(d,'cubic.json',dict(schema=BINDING,sha256=sha(blob),nbytes=len(blob),hashes={k:m.field_hash(a)for k,a in fields.items()},
        changed_entries=int(np.sum(fields['shape']!=parent['coupled'])),nonzero=int(np.sum(fields['shape']!=0)),
        margin=(fields['shape'][1]-fields['shape'][0]).tolist(),names=list(m.FEATURE_NAMES)))
def load(d):
    pin=json.loads((d/'cubic.json').read_bytes())
    b=(d/'cubic.npz').read_bytes()
    need(sha(b)==pin['sha256'],'archive')
    fields=m.loads_fields(b,BINDING)
    need({k:m.field_hash(a)for k,a in fields.items()}==pin['hashes'],'field')
    for k,w in [('shape',8192),('flat',0),('scaled',512)]:need(np.array_equal(fields[k],matrix(w)),k)
    return fields
