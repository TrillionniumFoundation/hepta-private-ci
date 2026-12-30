"""One event, one signed mode. Assignment uses no samples, gradient or parameter search."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase_core import check,CarryNative,dct,save_load,digest,Q,S

BASE=Q*7//16
CENTER=1<<21
LEVEL=32767
STEP=8./LEVEL
QUIET=BASE-CENTER+(1<<15)

def frame_words(amp,index):
    check(np.all(np.isfinite(amp)) and np.max(np.abs(amp))<=8+1e-12,'amplitude')
    check(index.dtype.kind in 'iu' and index.min()>=0 and index.max()<64,'index')
    q=np.rint(amp/STEP).astype('<i8')
    check(np.max(np.abs(q))<=LEVEL,'quantization')
    address=np.where(q==0,0,index)
    return BASE-CENTER+(address<<16)+q+(1<<15)

def unpack(words):
    check(words.dtype==np.dtype('<i8') and words.ndim==2 and words.shape[1]==64,'packet layout')
    check(words.min()>=BASE-CENTER and words.max()<BASE+CENTER,'packet range')
    z=words-BASE+CENTER
    freq=z>>16
    amp=(z&65535)-(1<<15)
    check(np.all(np.abs(amp)<=LEVEL) and np.all((amp!=0)|(freq==0)),'word')
    return freq,amp*STEP

def synth(freq,amp,basis):
    return np.clip((basis[freq]*amp[:,:,None]).reshape(-1,4096),-1.,1.)

def decode(words,basis):
    return synth(*unpack(words),basis)

def choose(chunk,basis):
    proj=chunk@basis.T
    k=np.argmax(np.abs(proj),axis=-1)
    a=np.take_along_axis(proj,k[...,None],axis=-1)[...,0]
    return k,a

class Slots:
    """Time stops outside the addressed slot, so three untouched tiles need no HIA call."""
    def __init__(self):
        self.h=CarryNative()
        self.calls=0
        self.zero=bytes(160)
        self.tiles=[]
        for active in range(16):
            c=np.zeros((20,5),dtype='<i8')
            c[:16]=[(j,16+j,S,0,0) if j!=active else (j,16+j,S//2,S//2,0)
                        for j in range(16)]
            self.tiles.append(c.tobytes())
    def encode(self,x,basis):
        check(x.dtype==np.float64 and x.ndim==2 and x.shape[1]==4096 and
              np.isfinite(x).all() and np.max(abs(x))<=1,'input')
        state=np.full((len(x),64),BASE,dtype='<i8')
        for j in range(64):
            start=j//16*16
            loc=j%16
            part=state[:,start:start+16]
            check(np.all(part[:,loc]==BASE),'write once')
            k,a=choose(x[:,64*j:64*j+64],basis)
            words=frame_words(a,k)
            drive=2*words-BASE
            check(drive.min()>=BASE-3*Q//8 and drive.max()<=BASE+3*Q//8,'achievable equilibrium')
            inputs=np.zeros((len(x),32),dtype='<i8')
            inputs[:,:16]=part
            inputs[:,16+loc]=drive
            expected=part.copy()
            expected[:,loc]=words
            for i,v in enumerate(inputs):
                b,r=self.h._execute(self.tiles[loc],v.tobytes(),self.zero)
                self.calls+=1
                check(r==self.zero and b[128:]==bytes(32),'remainder or padding')
                part[i]=np.frombuffer(b,dtype='<i8',count=16)
            check(np.array_equal(part,expected),'integer mismatch')
        return state

def synthetic():
    # Interleaved exact basis directions and unseen frequencies. No audio files are emitted.
    basis=dct(64,range(64))
    w=Slots()
    a=(np.arange(64)+1)/64
    rows=[]
    for p in range(64):
        f=(np.arange(64)+p)%64
        rows.append((basis[f]*a[:,None]*np.where(f%2==0,1.,-1.)[:,None]).reshape(4096))
    x=np.stack(rows)
    packet=w.encode(x,basis)
    y=decode(packet,basis)
    check(np.max(np.abs(y-x))<.00003,'exact modes')
    k,b=unpack(packet)
    check(np.array_equal(k,(np.arange(64)[None,:]+np.arange(64)[:,None])%64),'indices')
    q=np.zeros_like(x)
    empty=w.encode(q,basis)
    check(np.all(empty==QUIET) and not decode(empty,basis).any(),'quiet')
    malformed=0
    for fake in (BASE,-1,BASE-CENTER-1,BASE+CENTER,(QUIET+(1<<16))):
        p=packet.copy()
        p[0,0]=fake
        try:decode(p,basis)
        except ValueError:malformed+=1
        else:raise ValueError('accepted bad word')
    s=np.arange(4096,dtype=np.float64)
    z=np.stack([.125*np.cos(2*np.pi*m*s/64) for m in (2,3,7,12,21,30)])
    outz=decode(w.encode(z,basis),basis)
    gains=1-((outz-z)**2).sum(1)/(z**2).sum(1)
    return dict(basis_frames=int(x.size//64),basis_abs_error=float(np.max(np.abs(y-x))),
        zero_frames=int(q.size//64),malformed_rejections=malformed,hia_calls=w.calls,
        off_grid_cosine_cycles=[2,3,7,12,21,30],relative_gain=gains.tolist())

if __name__=='__main__':
    import json
    print(json.dumps(synthetic(),sort_keys=True,indent=2,allow_nan=False))
