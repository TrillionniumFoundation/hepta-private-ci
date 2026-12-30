"""Write the consensus transition weights, run the HIA engine and check its finite domain."""
from pathlib import Path
from hashlib import sha256
from struct import pack,iter_unpack
from tempfile import TemporaryDirectory
from collections import Counter
import ctypes as ct
import base64,sys,zlib,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_edit_build import ELF,ROOT
TABLE=ROOT/'weights'/'film_edit.json'
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(b):return sha256(b).hexdigest()
def emit(s):return (s-49)<<14 if 50<=s<=98 else 0
def row(s):return pack('<QQ',s,emit(s))
def target(s,a):
    if not s:return a
    if s==a or s==49+a:return 49+a
    return 99
def matrix():
    return b''.join(row(target(s,a)) for s in range(100) for a in range(1,50))
def encode():
    table=matrix()
    return dict(layout='100 x 49 x (state:u64le, lo_q38:u64le)',sha256=digest(table),
                data=base64.b64encode(zlib.compress(table,9)).decode())
def load():
    q=json.loads(TABLE.read_bytes())
    table=zlib.decompress(base64.b64decode(q['data'],validate=True))
    check(table==matrix() and digest(table)==q['sha256'],'table weights')
    return table

class Kernel:
    def __init__(self,elf):
        data=elf.read_bytes()
        if elf.suffix=='.b64':data=base64.b64decode(data,validate=True)
        check(digest(data)==ELF,'build identity')
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/'edit49.so'
            dest.write_bytes(data)
            self.lib=ct.CDLL(str(dest))
        self.fn=self.lib.edit49
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.weight=bytearray(load())
        self.calls=0
    def _invoke(self,events,state,weights):
        args=[]
        keep=[]
        for v in (events,weights,state):
            check(isinstance(v,bytearray) and 0<len(v)<=1<<20,'buffer')
            buf=(ct.c_ubyte*len(v)).from_buffer(v)
            keep.append(buf)
            args.extend((ct.addressof(buf),len(v)))
        self.calls+=1
        return self.fn(*args)
    def apply(self,events,state):
        # Only return a changed image after every native batch has succeeded.
        check(len(state)%16==0 and len(events)%16==0,'row extent')
        work=bytearray(state)
        for i in range(0,len(events),1<<20):
            e=bytearray(events[i:i+(1<<20)])
            check(self._invoke(e,work,self.weight)==0,'bad native stream')
        return bytes(work)

def proof(kernel):
    # Independent reference from at most two concrete observations per state.
    histories=[()]+[(i,) for i in range(1,50)]+[(i,i) for i in range(1,50)]+[(1,2)]
    def ref(h):
        freq=Counter(h)
        if len(freq)>1:return 99
        if not h:return 0
        return h[0]+(49 if len(h)>1 else 0)
    check([ref(h) for h in histories]==list(range(100)),'reach')
    src=b''.join(row(s)*49 for s in range(100))
    events=b''.join(pack('<QQ',i,i%49) for i in range(4900))
    y=kernel.apply(events,src)
    T=list(iter_unpack('<QQ',y))
    for i,(s,w) in enumerate(T):
        check(s==ref(histories[i//49]+(1+i%49,)) and w==emit(s),'transition')
    def go(s,a):return T[49*s+a][0]
    sep=Counter()
    for r in range(100):
        for s in range(r):
            for d in range(3):
                if any(emit(x)!=emit(y) for x,y in (
                (r,s) if d==0 else (go(r,a),go(s,a)) if d==1 else
                  (go(go(r,a),a),go(go(s,a),a)) for a in range(49))):
                    sep[d]+=1
                    break
            else:raise ValueError('indistinguishable')
    widths=[max(Counter(go(s,a) for s in range(100)).values()) for a in range(49)]
    check(set(widths)=={97},'multiplicity')
    # Every ordering of two events gives the same state, for all initial states.
    swaps=sum(go(go(s,a),b)==go(go(s,b),a) for s in range(100)
              for a in range(49) for b in range(49))
    check(swaps==240100,'commutation')
    ok=pack('<QQ',0,5)
    bad=pack('<QQ',0,49)
    zero=row(0)
    for e,v,w in [(ok+bad,zero,kernel.weight),(pack('<QQ',1,0),zero,kernel.weight),
              (ok[:-1],zero,kernel.weight),(ok,row(100),kernel.weight),(ok,zero,kernel.weight[:-1])]:
        check(kernel._invoke(bytearray(e),bytearray(v),w)!=0,'kernel rejection')
    for e in (ok+bad,ok*65536+bad):
        original=bytearray(zero)
        try:kernel.apply(e,original)
        except ValueError:pass
        else:raise ValueError('unexpected commit')
        check(bytes(original)==zero,'partial commit')
    check(bytes(kernel.weight)==matrix(),'weights changed')
    return dict(states=100,transitions=len(T),separated=dict(sep),commutations=swaps,
                worst_antecedents=widths[0],native_rejections=5,atomic_rejections=2,
                elf=ELF,table=digest(kernel.weight),source=digest(Path(__file__).read_bytes()))
if __name__=='__main__':
    if sys.argv[1]=='write':
        with TABLE.open('x') as f:f.write(json.dumps(encode(),sort_keys=True,indent=1)+'\n')
    else:print(json.dumps(proof(Kernel(Path(sys.argv[1]))),sort_keys=True,indent=1))
