"""Native write of entity-by-column minimum biases on a private staging buffer.
No outcome labels, guesses or external policy calls in the native step.
"""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import sys,base64,ctypes as ct,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tile78_build import ELF
WIDTH=78
ROWS=1024
HIGH=1<<58
LIMIT=1<<49
U='<u8'
def sha(b):return sha256(b).hexdigest()
def ok(c):
    if not c:raise ValueError('tile contract')
class Editor:
    def __init__(self,elf):
        binary=elf.read_bytes()
        if elf.suffix=='.b64':binary=base64.b64decode(binary,validate=True)
        ok(sha(binary)==ELF)
        with TemporaryDirectory()as t:
            p=Path(t)/'tile78.so'
            p.write_bytes(binary)
            self.lib=ct.CDLL(str(p))
        self.fn=self.lib.tile78
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.calls=self.rows=0
    def raw(self,x,w,y):
        ok(all(a.dtype==U and a.flags.c_contiguous for a in (x,w,y)) and y.flags.writeable)
        ok(not np.shares_memory(x,y)and not np.shares_memory(w,y))
        self.calls+=1
        return self.fn(x.ctypes.data,x.nbytes,w.ctypes.data,w.nbytes,y.ctypes.data,y.nbytes)
    def stage(self,x,w,chunk=512,twice=False):
        ok(0<chunk<=512 and len(x)>0)
        tile=np.zeros((ROWS,WIDTH),dtype=U)
        for i in range(0,len(x),chunk):
            b=np.ascontiguousarray(x[i:i+chunk])
            if self.raw(b,w,tile)!=0:raise ValueError('discard uncommitted tile')
            self.rows+=len(b)
        if twice:
            previous=tile.copy()
            for i in range(0,len(x),chunk):
                b=np.ascontiguousarray(x[i:i+chunk])
                ok(self.raw(b,w,tile)==0)
                self.rows+=len(b)
            ok(np.array_equal(previous,tile))
        return tile
    def edit(self,E,D,ids,live,bits,a,b,prev,seen):
        n=b-a
        ok(0<n<=WIDTH and len(seen)==a and ids.shape[1]==16)
        weights=np.zeros(WIDTH,dtype=U)
        weights[:n]=bits[a:b]
        x=np.zeros((a,16,WIDTH+6),dtype=U)
        x[:,:,0]=ids[seen]%ROWS
        x[:,:,1]=prev['cost'][seen,None]
        x[:,:,2]=prev['who'][seen,None]
        x[:,:,3]=np.arange(16)
        x[:,:,4]=E[seen]
        x[:,:,5]=live[seen]
        x[:,:,6:6+n]=D[seen,:,a:b]
        groups=ids[seen]//ROWS
        ok(ids.min()>=0 and ids.max()<43234)
        packed=[]
        for h in np.unique(groups):
            packet=x[groups==h]
            tile=self.stage(packet,weights,512,True)
            other=self.stage(packet[::-1],weights,37)
            ok(np.array_equal(tile,other))
            i,j=np.nonzero(tile)
            ok((j<n).all())
            packed.extend([int(h*ROWS+u),int(a+v),int(tile[u,v])]for u,v in zip(i,j))
        return packed
def test(op):
    rng=np.random.default_rng(78598)
    off=0
    code=sha256()
    for n in (1,2,37,511,512,513,1024):
        data=rng.integers(0,100,(n,84),dtype=U)
        data[:,0]%=20
        data[:,2:4]%=16
        w=rng.integers(0,LIMIT,78,dtype=U)
        w[2]=0
        w[-1]=LIMIT-1
        data[0,0]=1023
        data[0,1]=HIGH-1
        data[0,2:6]=[15,0,0,LIMIT-1]
        data[0,6:]=0
        if n>1:data[1,-1]=HIGH
        t=op.stage(data,w,512,True)
        y=np.zeros_like(t)
        for z in data.tolist():
            i,c,j,k,e,m,*d=z
            for col,tag in enumerate(w.tolist()):
                if tag&m:
                    y[i,col]=max(int(y[i,col]),c+(k<j)-e-d[col])
        ok(np.array_equal(t,y)and t[1023,-1]==HIGH)
        off+=n*78
        code.update(t.tobytes())
    data=np.zeros((2,84),dtype=U)
    data[:,1]=42
    data[:,5]=1
    w=np.ones(78,dtype=U)
    errors=0
    for a,b in ((data[:0],w),(data.reshape(-1)[:-1],w),(data,w[:-1]),(np.zeros((513,84),dtype=U),w)):
        ok(op.raw(a,b,np.zeros_like(t))==1)
        errors+=1
    ok(op.raw(data,w,np.zeros_like(t)[:-1])==1)
    errors+=1
    fence=[ROWS,HIGH,16,16,HIGH,LIMIT]+[HIGH+1]*78+[LIMIT]*78
    for i,bad in enumerate(fence):
        x=data.copy()
        tags=w.copy()
        if i<84:x[1,i]=bad
        else:tags[i-84]=bad
        try:op.stage(x,tags,1)
        except ValueError as ex:ok(str(ex)=='discard uncommitted tile')
        else:raise ValueError('bad input')
        errors+=1
    before=np.zeros_like(t)
    before[0,-1]=HIGH+1
    ok(op.raw(data,w,before)==1)
    errors+=1
    return dict(elf=ELF,source=sha(Path(__file__).read_bytes()),cells=off,bad=errors,
                digest=code.hexdigest(),calls=op.calls)
if __name__=='__main__':print(json.dumps(test(Editor(Path(sys.argv[1]))),indent=1,sort_keys=True))
