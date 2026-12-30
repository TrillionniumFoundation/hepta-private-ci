"""Direct HIA production of the 3 by 5 bit program. No movie query or graph opened."""
from pathlib import Path
import sys,json,base64,zlib,tempfile
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'policy_head_v9'))
from runtime import Native,Store,WORDS16
from proof import reference,physical,physical_score,factors,events,request
from hashlib import sha256
def h(b):return sha256(b).hexdigest()
def code(i,j):
    # i: relation most closely tied to the named entity. j: goal cue, subject type, shared-work marker.
    other=j&15
    person=j&16
    bridge=j&32
    if j&64 or not 1<=i<=9 or other>9 or other==i:return ()
    if person:
        if i==7 and not other and not bridge:return (17,)
        if i>3 or (bridge and other):return ()
        return (10+i,i) if bridge else (10+i,other) if other else (10+i,)
    if bridge or other:
        if i>3:return ()
        return (i,10+i,other) if other else (i,10+i)
    return (i,)
def target(i,j):return sum(x<<(5*slot) for slot,x in enumerate(code(i,j)))
def compile_model(deps):
    start=reference(WORDS16)
    physicals=[]; edits=[]; meta={}
    bitplanes=np.array([[target(i,j) for j in range(128)] for i in range(16)],dtype='i8')
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(deps.resolve(),Path(tmp))
        s=Store(op,start,start)
        for bit in range(15):
            before=s.snapshot(0)
            assert before.raw==start
            desired=tuple(sum(int(v)<<i for i,v in enumerate(col)) for col in ((bitplanes>>bit)&1).T)
            delta=tuple(65535^v for v in desired)
            n=sum(v.bit_count() for v in delta)
            tx=s.edit(0,before,delta,n)
            after=s.snapshot(0)
            assert after.raw==reference(desired) and op.read(after)==desired
            assert physical(after,desired,True)>.94
            physicals.append(after.raw)
            edits.append([n,h(after.raw)])
            assert s.undo(0,after,tx).current.raw==start and s.snapshot(1).raw==start
        meta.update(checked=2048*len(edits),planes=edits,undone=h(start),nonempty=int((bitplanes!=0).sum()))
    buf=b''.join(physicals)
    meta.update(size=len(buf),sha256=h(buf),data=base64.b64encode(zlib.compress(buf,9)).decode())
    return meta
class Head:
    def __init__(self):
        meta=json.loads((D/'PLANES.json').read_bytes())
        raw=zlib.decompress(base64.b64decode(meta['data'],validate=True))
        assert h(raw)==meta['sha256'] and len(raw)==15*8192
        self.w=np.frombuffer(raw,'<f4').reshape(15,16,128)
        self.x,self.y=events(16)
        self.cache={}
        def all_plans(reset):
            axes=factors(2048,30,16,reset=reset)
            return np.stack([physical_score(axes,w) for w in self.w])
        self.scores=all_plans(False)
        self.erased=all_plans(True)
        assert np.min(abs(self.scores))>.94
        assert np.isfinite(self.erased).all()
        assert all(self.decode(self.scores[:,i,j])==code(i,j) for i in range(16) for j in range(128))
    @staticmethod
    def decode(v):
        # Decode a prefix of 5-bit relation identifiers with no interior zero or out-of-bank code.
        n=sum(int(x>0)<<k for k,x in enumerate(v))
        seq=[n>>(i*5)&31 for i in range(3)]
        while seq and not seq[-1]:seq.pop()
        return tuple(seq) if all(x in (1,2,3,4,5,6,7,8,9,11,12,13,17) for x in seq) else ()
    def predict(self,event):
        if event is None:return (),()
        i,j=event
        if event not in self.cache:
            v=[request(2048,30,16,w,self.x[i],self.y[j]) for w in self.w]
            p=self.decode(v)
            assert p==code(i,j) and np.array_equal(np.array(v)>0,self.scores[:,i,j]>0)
            self.cache[event]=(p,self.decode(self.erased[:,i,j]))
        return self.cache[event]
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    x=compile_model(Path(sys.argv[1]))
    b=(json.dumps(x,sort_keys=True,indent=1)+'\n').encode()
    p=Path(sys.argv[2]) if len(sys.argv)>2 else D/'PLANES.json'
    if p.exists():assert p.read_bytes()==b
    else:
        with p.open('xb') as f:f.write(b)
    print(x['sha256'],x['size'],x['checked'],x['nonempty'])
