"""Fixed positive causal memory. HIA on signed Q20 features with Q38 taps."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import base64,ctypes as ct,json,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from theta20_build import ELF
from film_theta import load,quantize,filter_int,check,np,A,S,sha,ROOT
from film_seek import prepare
from film_ear import audio

class Native:
    def __init__(self,path):
        binary=path.read_bytes()
        if path.suffix=='.b64':binary=base64.b64decode(binary,validate=True)
        check(sha(binary)==ELF,'elf')
        with TemporaryDirectory()as temp:
            p=Path(temp)/'theta20.so'
            p.write_bytes(binary)
            self.lib=ct.CDLL(str(p))
        self.fn=self.lib.theta20
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.w=load()
        self.invocations=0
    def run(self,values):
        q=np.ascontiguousarray(values)
        check(q.dtype=='<i8' and q.ndim==2 and q.shape[1]==20 and
              0<len(q)<=4096 and q.max()<=3*A and q.min()>=-3*A,'extent')
        out=np.empty_like(q)
        check(self.fn(q.ctypes.data,q.nbytes,self.w.ctypes.data,self.w.nbytes,
                      out.ctypes.data,out.nbytes)==0,'filter')
        self.invocations+=1
        return out
    def encode(self,rows):
        return [self.run(quantize(x)).astype('<f4')/np.float32(A) for x in rows]

def verify(elf,folder=None):
    op=Native(elf)
    h=sha256()
    k=0
    secs=0.
    def test(sequence):
        nonlocal k,secs
        for v in sequence:
            tic=time.monotonic()
            y=op.run(v)
            secs+=time.monotonic()-tic
            q=filter_int(v,op.w)
            check(np.array_equal(y,q),'integer disagreement')
            h.update(y.tobytes())
            k+=y.size
    g=np.random.default_rng(3498)
    tests=[np.full((n,20),x,dtype='<i8') for n in (1,2,31,132)
            for x in (0,1,-1,-3*A,3*A)]
    tests+=[g.integers(-3*A,3*A+1,(n,20),dtype='<i8')for n in (3,8,57,127,383)]
    test(tests)
    report=dict(controls=h.hexdigest(),synthetic_scalars=k,elf=ELF,taps=sha(op.w.tobytes()),
                assembly=sha((ROOT/'theta20.hepta').read_bytes()),source=sha(Path(__file__).read_bytes()))
    if folder:
        h=sha256()
        k=0
        test(quantize(prepare(r)) for r in audio(folder,'train.npz'))
        report.update(training=h.hexdigest(),training_scalars=k)
    return dict(report,seconds=secs,invocations=op.invocations)
if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
