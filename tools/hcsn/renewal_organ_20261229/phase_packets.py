"""All transmitted bitstreams are exactly 64 little-endian 24-bit words per image."""
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import phase_core as p
from hia_q38 import Q,CarryAssembly,S

D,O,G=p.D,p.O,p.G
A,T=p.design('image')
W,SCALE=p.weights(A,T)
PLAIN,_=p.weights(A,T,1.)
FULL=np.kron(p.dct(28,range(28)),p.dct(28,range(28)))
FW,FR=p.weights(FULL,T)
ZIG=sorted(range(784),key=lambda i:(i//28+i%28,(i//28 if (i//28+i%28)%2 else i%28)))
INDEX=np.arange(784).reshape(28,28)[:8,:8].ravel()
p.check(np.array_equal(A,FULL[INDEX]),'ordering')


def grid(n):
    """Expansion T, averaging H, projector P=T@H. Coordinates are row images."""
    T=np.kron(np.eye(n)[np.arange(28)*n//28],np.eye(n)[np.arange(28)*n//28])
    H=T.T/T.sum(0)[:,None]
    return T,H,T@H


T8,H8,P8=grid(8)
T16,H16,P16=grid(16)


def readout(P):
    return np.linalg.solve(A@P@A.T,A@P)


LIFT=readout(P16)
INVERSE=readout(P8)


def words(v):
    v=np.asarray(v)
    p.check(v.ndim==2 and v.shape[1]==64 and v.dtype.kind in 'iu'
            and np.min(v)>=0 and np.max(v)<Q,'packet values')
    return np.stack((v&255,(v>>8)&255,(v>>16)&255),axis=-1).astype(np.uint8).tobytes()


def restore(packet):
    p.check(type(packet)==bytes and len(packet)>0 and len(packet)%192==0,'packet framing')
    a=np.frombuffer(packet,dtype=np.uint8).reshape(-1,64,3).astype(np.int64)
    return a[:,:,0]+256*a[:,:,1]+65536*a[:,:,2]


def pack_k(a,bits):
    n=24//bits
    p.check(a.ndim==2 and a.shape[1]==64*n and 0<=a.min() and a.max()<1<<bits,'width')
    return words(np.sum(a.reshape(-1,64,n).astype(np.int64)<<(bits*np.arange(n)),axis=2))


def unpack_k(data,bits):
    return ((restore(data)[:,:,None]>>(bits*np.arange(24//bits)))&((1<<bits)-1)).reshape(-1,1536//bits)


def signed(q,bits):
    return ((q+(1<<(bits-1)))%(1<<bits))-(1<<(bits-1))


class Integer:
    """Same input projection, ties-to-even drive, and fresh zero carry every step."""
    def __init__(self):self.calls=0
    def advance(self,state,drive):
        self.calls+=state.size//16
        return (63*state+drive)//64
    encode=p.Fixed.encode


class Assembly(Integer):
    def __init__(self):
        super().__init__()
        self.engine=CarryAssembly()
        self.c=[(i,i+16,S*63//64,S//64,0) for i in range(16)]+[(0,0,0,0,0)]*4
    def advance(self,state,drive):
        y=super().advance(state,drive)
        for a,b,v in zip(state.reshape(-1,16),drive.reshape(-1,16),y.reshape(-1,16)):
            z,r=self.engine.step(tuple(a)+tuple(b),self.c,[0]*20)
            p.check(np.array_equal(z[:16],v) and not any(z[16:]) and
                    np.array_equal(r[:16],((63*a+b)%64)*(S//64)) and not any(r[16:]),'source HIA')
        return y


def coeff(packet):
    return (restore(packet)/Q-O)*SCALE


def clip(x):return np.clip(x,0.,1.)


def legacy(packet):
    return p.decode(restore(packet),A*SCALE,'image')


def outputs(packet):
    x=legacy(packet)
    c=coeff(packet)
    return [x,x@P16,clip(c@LIFT),np.rint(clip(c@INVERSE)*16)/16]


def routed(packet,x):
    # Only the encoder sees the source. Rebase each of the first two raw words by 2**22.
    states=restore(packet)
    p.check(np.all((states>=Q//4)&(states<3*Q//4)),'route capacity')
    code=np.argmin(np.stack([np.mean((x-y)**2,axis=1) for y in outputs(packet)],axis=1),axis=1)
    states[:,:2]=states[:,:2]-Q//4+((code[:,None]>>np.arange(2))&1)*(Q//2)
    return words(states)


def split_route(data):
    states=restore(data)
    code=(states[:,0]>>23)+2*(states[:,1]>>23)
    states[:,:2]=(states[:,:2]%(Q//2))+Q//4
    return words(states),code


def decode_route(data):
    packet,code=split_route(data)
    out=np.stack(outputs(packet),axis=1)
    return out[np.arange(len(code)),code]


def top64(state):
    # All 784 transient words are charged as encoder workspace, not as the final state.
    c=(state/Q-O)*FR
    idx=np.argsort(-np.abs(c),axis=1,kind='stable')[:,:64]
    k=np.take_along_axis(c,idx,axis=1)
    q=np.rint(k*256).astype(np.int64)
    p.check(np.all(signed(q,14)==q),'top64 range')
    return words((idx<<14)+(q&16383))


def decode_top(data):
    w=restore(data)
    idx=w>>14
    p.check(np.all(idx<784) and np.all(np.diff(np.sort(idx,axis=1))!=0),'support')
    c=np.zeros((len(w),784))
    np.put_along_axis(c,idx,signed(w&16383,14)/256,axis=1)
    return clip(c@FULL)


def zig(x,count):
    bits=1536//count
    c=x@FULL[ZIG[:count]].T
    scale=1<<(bits-6)
    q=np.rint(c*scale).astype(np.int64)
    p.check(np.all(q==signed(q,bits)),'zig range')
    return pack_k(q&((1<<bits)-1),bits)


def decode_zig(data,count):
    bits=1536//count
    q=signed(unpack_k(data,bits),bits)
    return clip((q/(1<<(bits-6)))@FULL[ZIG[:count]])


def pixels(x,alphabet):
    if alphabet=='grid8':return words(np.rint((x@H8.T)*(1<<23)).astype(np.int64))
    y=x@H16.T
    if alphabet=='uniform':q=np.rint(y*63)
    elif alphabet=='dyadic':
        q=np.rint(y*64)
        q=np.where(y>=63/64,63,np.minimum(q,62))
    else:raise ValueError('palette')
    return pack_k(q.astype(np.int64),6)


def decode_pixels(data,alphabet):
    if alphabet=='grid8':return (restore(data)/(1<<23))@T8.T
    q=unpack_k(data,6)
    if alphabet=='uniform':y=q/63
    elif alphabet=='dyadic':y=np.where(q==63,1.,q/64)
    else:raise ValueError('palette')
    return y@T16.T
