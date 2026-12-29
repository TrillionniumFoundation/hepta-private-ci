"""One event per coefficient in a bounded, directly assigned 2-state HCSN bank."""
from pathlib import Path
import wave,hashlib,json,tempfile,argparse,sys
import numpy as np
from scipy.fft import dct,idct
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_stem_20261229'))
from stem import Q,law,word,step,check
from native import Native

N=4096
SCALE=.125
# Parameters of the physical drive and clock. No data-dependent fit.
CENTER=.8
SPAN=.16
T0=.35
DT=.6/(N-1)


def data(folder,speaker):
    roster=json.loads((HERE/'roster.json').read_bytes())[speaker]
    check(len(roster)==len({r[0] for r in roster})==64,'roster')
    X=np.zeros((64,N),dtype='d')
    length=[]
    for j,(name,size,obj) in enumerate(roster):
        p=folder/name
        b=p.read_bytes()
        check(len(b)==size and hashlib.sha1(b'blob '+str(size).encode()+bytes(1)+b).hexdigest()==obj,'recording')
        import io
        with wave.open(io.BytesIO(b),'rb') as reader:
            check(reader.getnchannels()==1 and reader.getframerate()==8000 and reader.getsampwidth()==2,'PCM')
            v=np.frombuffer(reader.readframes(N),'<i2').astype('d')/32768
        check(len(v)>0,'empty')
        X[j,:len(v)]=v
        length.append(len(v))
    return X,np.array(length)


def compress(X,L):
    check(X.ndim==2 and X.shape[1]==N and np.isfinite(X).all() and abs(X).max()<=1 and L in (32,64),'PCM')
    z=dct(X,type=2,norm='ortho',axis=1)
    idx=np.argsort(-abs(z),axis=1,kind='stable')[:,:L]
    return idx,np.take_along_axis(z,idx,axis=1)


def expand(idx,v):
    z=np.zeros((len(v),N),'d')
    np.put_along_axis(z,idx,v,axis=1)
    return idct(z,type=2,norm='ortho',axis=1)


def write(idx,v,op):
    h=CENTER+SPAN*v/(SCALE+abs(v))
    dt=T0+idx*DT
    drive=.825-.5*np.log((1-h)/.375)
    clock=np.log((dt-.05)/(1-dt))
    q=tuple(word(z) for z in law(drive,clock))
    b=np.zeros_like(idx,dtype=np.int64)
    a=np.full_like(b,Q//2)
    output=step(q,b,a) if op is None else op(q,b,a,0,0)
    return np.stack(output,-1)


def encode(X,L,op=None):
    return write(*compress(X,L),op)


def forward(h,t):
    # On this inverse branch call=0 and put=1. Initial boundary=0 and ready=1/2.
    r=.5+h
    eq=.5/r
    ea=np.exp(-r*t)
    eb=np.exp(-.75*t)
    a=eq+(.5-eq)*ea
    g=.1875*h*(eb-ea)/(r-.75)
    b=(1-eb)*(9+4*eq*h)/16+g*(.5-eq)
    return b,a


def invert(state):
    check(isinstance(state,np.ndarray) and state.ndim==3 and state.shape[2]==2 and
          state.dtype==np.dtype(np.int64) and state.min()>=0 and state.max()<=Q,'state')
    b=state[...,0]/Q
    a=state[...,1]/Q
    t=np.full_like(a,.65)
    h=np.full_like(a,.8)
    eps=1e-6
    for j in range(8):
        fb,fa=forward(h,t)
        db,da=fb-b,fa-a
        b1,a1=forward(h+eps,t)
        bh,ah=(b1-fb)/eps,(a1-fa)/eps
        bt=.421875+.1875*h*fa-.75*fb
        at=.5-(.5+h)*fa
        det=bt*ah-at*bh
        check(np.min(abs(det))>.01,'degenerate Jacobian')
        t=np.clip(t-(db*ah-da*bh)/det,.34,.96)
        h=np.clip(h-(da*bt-db*at)/det,.63,.97)
    v=(h-CENTER)/SPAN
    raw=(t-T0)/DT
    idx=np.rint(raw).astype(np.int64)
    check(abs(v).max()<1 and idx.min()>=0 and idx.max()<N and np.max(abs(idx-raw))<.02,'outside domain')
    fb,fa=forward(h,t)
    check(np.max(abs(fb-b))<1e-11 and np.max(abs(fa-a))<1e-11,'inverse')
    return idx,SCALE*v/(1-abs(v)),float(abs(idx-raw).max())


def decode(state):
    idx,v,_=invert(state)
    check(np.all(np.diff(np.sort(idx,axis=1),axis=1)>0),'duplicate address')
    return expand(idx,v)


def metrics(X,R,n):
    mask=np.arange(N)<n[:,None]
    err=(X-R)[mask]
    sig=X[mask]
    power=float(np.mean(sig**2))
    mse=float(np.mean(err**2))
    trial=np.sum((X-R)**2*mask,axis=1)/n
    base=np.sum(X**2,axis=1)/n
    return dict(mse=mse,mae=float(abs(err).mean()),snr=float(10*np.log10(power/mse)),
                wins_vs_silence=int((trial<base).sum()),p90=float(np.quantile(trial,.9)))


def replay(X,n,L,op):
    idx,v=compress(X,L)
    state=encode(X,L,op)
    pos,val,peak=invert(state)
    check(np.array_equal(pos,idx),'index transfer')
    normal=decode(state)
    exact=expand(idx,v)
    swap=decode(np.roll(state,-1,axis=0))
    check(np.array_equal(np.roll(normal,-1,axis=0),swap),'input bypass')
    check(np.array_equal(state,encode(X,L,None)),'HIA')
    return dict(channels=L,words_per_input=L*2,significant_bits_per_input=48*L,
        maximum_index_fraction=peak,maximum_coefficient_error=float(abs(val-v).max()),
        maximum_pcm_deviation=float(abs(exact-normal).max()),
        addresses_verified=int(pos.size),normal=metrics(X,normal,n),cyclic=metrics(X,swap,n),
        direct=metrics(X,exact,n),silence=metrics(X,np.zeros_like(X),n))


def measure(folder,speaker):
    X,n=data(folder,speaker)
    check(int(n.sum())==dict(theo=190330,yweweler=180493)[speaker],'sample count')
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp)
        results=[replay(X,n,L,op) for L in (32,64)]
    return dict(speaker=speaker,utterances=len(n),targets=int(n.sum()),results=results,native=op.report,actions=0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('audio',type=Path)
    p.add_argument('speaker',choices=['theo','yweweler'])
    a=p.parse_args()
    print(json.dumps(measure(a.audio,a.speaker),indent=2,allow_nan=False))
