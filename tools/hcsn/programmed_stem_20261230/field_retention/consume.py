"""Offline local consumer of the sealed, sparse field. Snapshot identity and LIFO rollback in one process."""
from projection import *
from dataclasses import dataclass
from threading import RLock
import struct
FORMAT=struct.Struct('<H76i')
def encode(rows):
    blob=b''.join(FORMAT.pack(a,*v) for a,v in sorted(rows.items()))
    if decode(blob)!=rows:raise ValueError('serialization')
    return blob
def decode(payload):
    if type(payload)!=bytes or len(payload)%FORMAT.size:raise ValueError('extent')
    out={}
    previous=-1
    for a,*w in FORMAT.iter_unpack(payload):
        if a not in S.INDEX or a<=previous or not any(w) or sum(abs(v) for v in w)>SCALE*CAP:raise ValueError('row')
        out[a]=w
        previous=a
    return out
def models():
    def load(name,expected):
        data=js(D/name)
        b=zlib.decompress(base64.b64decode(data['zlib'],validate=True))
        if sha(b)!=data['sha256'] or expected!=data['sha256']:raise ValueError('inventory')
        return json.loads(b)['field']
    scope=js(D/'DEV.json')
    m=load('FIELD.json',scope['weights'])
    log=load('RECEIPTS.json',scope['transactions'])
    assert m['cols']==76
    return encode({int(a):v for a,v in m['rows'].items()}),[(int(a),step['delta']) for a in sorted(log,key=int) for step in log[a]]
@dataclass(frozen=True)
class Snapshot:
    edition:int
    payload:bytes
class Local:
    """A one-stream test object. Every appended delta is an already released row from dev."""
    def __init__(self):
        self._lock=RLock()
        self.goal,self._log=models()
        self._stack=[]
        self._now=Snapshot(0,b'')
    def snapshot(self):
        with self._lock:return self._now
    def change(self,expected,undo=False):
        with self._lock:
            if expected!=self._now:raise ValueError('stale')
            i=len(self._stack)
            if undo:
                if not i:raise ValueError('no prior')
                blob=self._stack.pop()
            else:
                if i>=len(self._log):raise ValueError('no next')
                a,delta=self._log[i]
                rows=decode(expected.payload)
                rows[a]=[x+y for x,y in zip(rows.get(a,[0]*76),delta,strict=True)]
                blob=encode(rows)
                if i+1==len(self._log) and blob!=self.goal:raise ValueError('terminal mismatch')
                self._stack.append(expected.payload)
            self._now=Snapshot(expected.edition+1,blob)
            return self._now
    def release(self,expected):
        with self._lock:
            if self._now!=expected or self._stack:raise ValueError('requires initial snapshot')
            while len(self._stack)<len(self._log):self.change(self._now)
            return self._now
def forward(root,snap,observations):
    """One fresh probe or an entire batch. Each item is (old address, 15 flags, 2–4 event bit masks)."""
    if not observations:raise ValueError('empty')
    for a,w,h in observations:
        if not (type(a)==type(w)==int and a in S.INDEX and 0<=w<32768 and len(h) in (2,3,4)
                and all(type(v)==int and 0<=v<1<<C for v in h)):raise ValueError('invalid event')
    os.environ['HEPTA_REPO_ROOT']=str(root)
    tempfile.tempdir=str(D)
    rows=decode(snap.payload)
    parent=baseline(root)
    live,_,order,stats=physical(observations)
    x=inputs(observations,live,order)['field']
    out=apply(observations,parent,{'field':x},{'field':dict(cols=76,rows={str(a):v for a,v in rows.items()})})['field']
    return out,stats
