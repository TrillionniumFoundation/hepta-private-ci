"""At replay, preserve a previously bound entity and path. A fresh question has no binding."""
from pathlib import Path
from dataclasses import dataclass
import sys,json,tempfile,base64,zlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'cinema'))
from head import Native,Store,WORDS16,events,request,reference,physical,h
import numpy as np

@dataclass(frozen=True)
class Bound:
    vocab:str
    root:int
    program:tuple
    question:str

def legal(i,j):
    # i = source binding active, valid source root, nonempty path, corrupt
    # j = candidate root, candidate path, same root, same path, same query, same vocabulary, corrupt
    if i&8 or j&64:return False
    if i==0:return (j&3)==3
    return i==7 and j==63

def build(deps):
    with tempfile.TemporaryDirectory() as home:
        op=Native(deps.resolve(),Path(home))
        start=reference(WORDS16)
        st=Store(op,start,start)
        old=st.snapshot(0)
        yes=tuple(sum(1<<i for i in range(16) if legal(i,j)) for j in range(128))
        changes=tuple(k^65535 for k in yes)
        total=sum(k.bit_count() for k in changes)
        tx=st.edit(0,old,changes,total)
        active=st.snapshot(0)
        assert active.raw==reference(yes) and op.read(active)==yes and physical(active,yes,True)>.94
        assert st.undo(0,active,tx).current.raw==start and st.snapshot(1).raw==start
        return dict(head=h(active.raw),rolled=h(start),ones=2048-total,verified=2048,
                    weights=base64.b64encode(zlib.compress(active.raw,9)).decode())
class Latch:
    def __init__(self):
        data=json.loads((D/'WEIGHT.json').read_bytes())
        b=zlib.decompress(base64.b64decode(data['weights'],validate=True))
        assert h(b)==data['head'] and len(b)==8192
        self.w=np.frombuffer(b,'<f4').reshape(16,128)
        self.a,self.b=events(16)
        self.cache={}
    def permit(self,i,j):
        assert 0<=i<16 and 0<=j<128
        if (i,j) not in self.cache:
            m=request(2048,30,16,self.w,self.a[i],self.b[j])
            assert abs(m)>.94 and bool(m>0)==legal(i,j)
            self.cache[i,j]=bool(m>0)
        return self.cache[i,j]
    def confirm(self,source,vocab,q,root,plan):
        p=tuple(plan)
        i=0
        j=int(bool(root))+2*bool(p)
        if source is not None:
            i=1+2*bool(source.root)+4*bool(source.program)
            j+=4*(source.root==root)+8*(source.program==p)+16*(source.question==q)+32*(source.vocab==vocab)
        return self.permit(i,j)
    def read(self,g,m,q,source=None):
        root,event=g.observe(q,False)
        plan=m.predict(event)[0]
        ok=self.confirm(source,g.v.id,q,root,plan)
        if not ok:return None,()
        return Bound(g.v.id,root,plan,q),g.lookup(root,plan)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    raw=(json.dumps(build(Path(sys.argv[1])),sort_keys=True,indent=1)+'\n').encode()
    path=D/'WEIGHT.json'
    if path.exists():assert path.read_bytes()==raw
    else:
        with path.open('xb') as f:f.write(raw)
    print(h(raw))
