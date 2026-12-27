"""Immutable inputs and create-only outputs for the two frozen stages."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,io,json,math,os

LEDGER=[]
OUTPUTS={}
def need(ok,text):
    if not ok:raise ValueError(text)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):
    if isinstance(x,F):
        try:approx=float(x)
        except OverflowError:approx=None
        if approx is not None and not math.isfinite(approx):approx=None
        return {'exact':[hex(x.numerator),hex(x.denominator)],'value':approx}
    if hasattr(x,'ndim') and x.ndim>0 and hasattr(x,'tolist'):return x.tolist()
    if hasattr(x,'item'):return x.item()
    if hasattr(x,'tolist'):return x.tolist()
    raise TypeError(type(x).__name__)
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,default=enc).encode()
def stable_read(path,pin,role):
    p=Path(path);need(p.is_absolute() and p.is_file() and not p.is_symlink(),'regular absolute '+role)
    a=p.stat();raw=p.read_bytes();b=p.stat();stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and (len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'immutable bytes '+role)
    LEDGER.append({'path':str(p),'bytes':len(raw),'sha256':sha(raw),'role':role,'version':list(stamp(b))})
    return raw
def decl(p,payload,role):
    pin=p['declarations'][role]
    return stable_read(payload/pin['path'],pin,'declaration '+role)
def external(p,role):
    pin=p['external_inputs'][role]
    return stable_read(pin['path'],pin,'external '+role)
def parse(raw,name=''):
    return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)
def arrays(raw):
    import numpy as np
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def eq(a,b):
    import numpy as np
    a=np.asarray(a);b=np.asarray(b)
    return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
def write(root,name,raw):
    rel=Path(name);need(not rel.is_absolute() and '..' not in rel.parts,'contained output')
    need(len(raw)<=16<<20 and sum(x['bytes'] for x in OUTPUTS.values())+len(raw)<=64<<20,'bounded output')
    path=root/rel;path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.partial')
    with tmp.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    os.link(tmp,path);tmp.unlink();fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    pin={'path':name,'bytes':len(raw),'sha256':sha(raw)};OUTPUTS[name]=pin;return pin
def save(root,name,obj):
    raw=canonical(obj)+b'\n'
    return write(root,name,gzip.compress(raw,mtime=0) if name.endswith('.gz') else raw)
def save_arrays(root,name,**data):
    import numpy as np
    b=io.BytesIO();np.savez_compressed(b,**data);return write(root,name,b.getvalue())
def finish_manifest(root):
    rows=[]
    for path in sorted(root.rglob('*')):
        if path.is_file():
            need(not path.is_symlink(),'regular output evidence')
            raw=path.read_bytes()
            rows.append({'path':str(path.relative_to(root)),'bytes':len(raw),'sha256':sha(raw)})
    need(sum(r['bytes'] for r in rows)<=64<<20,'bounded output including trace')
    return save(root,'OUTPUT_MANIFEST.json',{'files':rows})
def recheck_inputs():
    unique={r['path']:r for r in LEDGER}
    for path,pin in unique.items():stable_read(path,pin,'final recheck')
    return len(unique)
class Reader:
    def __init__(self,root,pins):self.root=Path(root);self.pins=pins
    def raw(self,rel):
        need(rel in self.pins and not Path(rel).is_absolute() and '..' not in Path(rel).parts,'declared source role')
        return stable_read(self.root/rel,self.pins[rel],rel)
    def obj(self,rel):return parse(self.raw(rel),rel)
    def arrays(self,rel):return arrays(self.raw(rel))
