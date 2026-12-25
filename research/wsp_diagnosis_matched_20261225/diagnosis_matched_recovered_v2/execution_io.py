from fractions import Fraction
import hashlib
import os
from pathlib import Path
from public_transport import atomic_json

def sha(b):return hashlib.sha256(b).hexdigest()
def portable(v):
    if isinstance(v,Fraction):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
    if isinstance(v,dict):return {k:portable(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [portable(x) for x in v]
    return v
def dump(path,v):atomic_json(path,portable(v))
def save_array(path,**arrays):
    import numpy as np
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.partial')
    with tmp.open('xb') as f:np.savez(f,**arrays);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path);return sha(path.read_bytes())
