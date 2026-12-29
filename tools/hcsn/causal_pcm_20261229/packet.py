"""Seventeen-bit input words carried inside a single bounded HCSN event."""
from pcm import *
import math

ALPHABET=1<<17
BANDS=4
WIDTH=N//BANDS


def compress_packet(X,m,bits=17):
    check(X.ndim==2 and X.shape[1]==N and np.isfinite(X).all() and abs(X).max()<=1 and
          m in (64,128) and bits in (17,24),'input')
    z=dct(X.reshape(len(X),BANDS,WIDTH),axis=-1,norm='ortho').reshape(X.shape)
    ids=np.argsort(-abs(z),axis=1,kind='stable')[:,:m-1]
    y=np.take_along_axis(z,ids,axis=1)
    gain=abs(y[:,:1])
    high=(1<<bits)-1
    # A per-utterance square-root companded gain. Maximum block coefficient is 32.
    scale=np.rint(np.sqrt(gain/32.)*high).astype('i8')
    gain_q=32*(scale/high)**2
    rel=np.clip(y/np.where(gain_q>0,gain_q,1.),-1,1)
    hi=(1<<(bits-13))-1
    amp=np.rint(np.sign(rel)*np.sqrt(abs(rel))*hi).astype('i8')+hi
    words=np.concatenate((scale,(amp<<12)|ids),axis=1)
    check(0<=words.min()<=words.max()<=high,'word')
    return words


def decompress_packet(words,bits=17):
    check(type(words)==np.ndarray and words.dtype==np.dtype('i8') and words.ndim==2 and
          words.shape[1] in (64,128) and bits in (17,24) and words.min()>=0 and
          words.max()<(1<<bits),'packet')
    gain=32*(words[:,:1]/((1<<bits)-1))**2
    hi=(1<<(bits-13))-1
    amp=((words[:,1:]>>12)-hi)/hi
    ids=words[:,1:]&4095
    check(abs(amp).max()<=1 and np.all(np.diff(np.sort(ids,axis=1),axis=1)>0),'payload')
    y=gain*amp*abs(amp)
    coef=np.zeros((len(words),N),'d')
    np.put_along_axis(coef,ids,y,axis=1)
    return idct(coef.reshape(len(words),BANDS,WIDTH),norm='ortho',axis=-1).reshape(coef.shape)


def event(words,op=None):
    check(words.ndim==2 and words.dtype==np.dtype('i8') and words.shape[1]%2==0
          and words.min()>=0 and words.max()<ALPHABET,'encoding')
    h=.64+.32*(words[:,::2]+.5)/ALPHABET
    t=.35+.60*(words[:,1::2]+.5)/ALPHABET
    q=tuple(word(x) for x in law(.825-.5*np.log((1-h)/.375),np.log((t-.05)/(1-t))))
    b=np.zeros(h.shape,dtype='i8')
    a=np.full_like(b,Q//2)
    out=step(q,b,a) if op is None else op(q,b,a,0,0)
    state=np.stack(out,axis=2)
    check(state.min()>=0 and state.max()<Q,'24-bit')
    return state


def read_event(state):
    check(type(state)==np.ndarray and state.dtype==np.dtype('i8') and state.ndim==3
          and state.shape[2]==2 and state.min()>=0 and state.max()<Q,'shape')
    b=state[:,:,0]/Q
    a=state[:,:,1]/Q
    t=np.full_like(a,.65)
    h=np.full_like(a,.8)
    for _ in range(8):
        fb,fa=forward(h,t)
        db,da=fb-b,fa-a
        b1,a1=forward(h+1e-6,t)
        bh,ah=(b1-fb)*1e6,(a1-fa)*1e6
        bt=.421875+.1875*h*fa-.75*fb
        at=.5-(.5+h)*fa
        det=bt*ah-at*bh
        check(abs(det).min()>.01,'Jacobian')
        t=np.clip(t-(db*ah-da*bh)/det,.34,.96)
        h=np.clip(h-(da*bt-db*at)/det,.63,.97)
    raw=ALPHABET*np.stack(((h-.64)/.32,(t-.35)/.60),axis=2)-.5
    ints=np.rint(raw).astype('i8')
    values=ints.reshape(len(state),-1)
    check(np.array_equal(event(values),state),'not a codeword')
    return values,float(abs(raw-ints).max())


def to_wire(state):
    check(state.ndim==3 and state.shape[1] in (32,64) and state.shape[2]==2 and
          state.dtype==np.dtype('i8') and state.min()>=0 and state.max()<Q,'wire')
    return state.astype('<u4').view('u1').reshape(-1,4)[:,:3].copy().tobytes()


def from_wire(blob,L):
    check(type(blob)==bytes and L in (32,64) and len(blob)>0 and not len(blob)%(6*L),'stream')
    raw=np.frombuffer(blob,'u1').reshape(-1,L,2,3).astype('i8')
    return raw[...,0]+(raw[...,1]<<8)+(raw[...,2]<<16)


def compare(X,n,L,op):
    m=L*2
    words=compress_packet(X,m)
    direct=decompress_packet(words)
    higher=decompress_packet(compress_packet(X,m,24),24)
    state=event(words,op)
    wire=to_wire(state)
    restored=from_wire(wire,L)
    check(np.array_equal(restored,state),'wire')
    recovered,err=read_event(restored)
    check(np.array_equal(words,recovered),'round trip')
    out=decompress_packet(recovered)
    check(np.array_equal(direct,out),'identity')
    rolls=decompress_packet(read_event(np.roll(restored,-1,axis=0))[0])
    check(np.array_equal(rolls,np.roll(out,-1,axis=0)),'state only')
    return dict(L=L,wire_bytes_per_utterance=len(wire)//len(X),direct_bits=17*m,
                peak_word_error=err,words=int(words.size),
                normal=metrics(X,out,n),matched_17=metrics(X,direct,n),
                direct_24=metrics(X,higher,n),swapped=metrics(X,rolls,n),
                silence=metrics(X,np.zeros_like(X),n))


def evaluate(folder,speaker):
    X,n=data(folder,speaker)
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        results=[compare(X,n,L,op) for L in (32,64)]
    return dict(speaker=speaker,utterances=len(X),targets=int(n.sum()),results=results,native=op.report,
                uses_state_only=True,trained=False,external_actions=0)


if __name__=='__main__':
    print(json.dumps(evaluate(Path(sys.argv[1]),sys.argv[2]),indent=2,allow_nan=False))
