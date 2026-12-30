"""Bounded HIA Q38 event cell for short sequences of isolated synthetic pitches.
No recording, device interfaces, pretrained model, gradients, or service calls.
"""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
import wave

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
os.environ['CUDA_VISIBLE_DEVICES']=''
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if sha256((ROOT/'hia_q38.py').read_bytes()).hexdigest()!='98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268':
    raise ValueError('HIA interpreter pin')
import hia_q38 as h

Q,S=h.Q,h.S
FS,N=16000,512
MAX_FRAMES=4096
BINS=np.arange(7,22,2,dtype='<i8')
ZERO=(0,)*20
LABELS=('down','same','up')


def need(ok,why):
    if not ok:
        raise ValueError(why)


class Reject(ValueError):
    """Signal outside the event protocol."""


def declared_weights():
    phase=(2*np.pi/N)*BINS[:,None]*np.arange(N)
    # Fixed Fourier projection, no fitting. Rows 0..7 and 8..15 form pairs.
    basis=(2./N)*np.vstack((np.cos(phase),np.sin(phase)))
    c=S//Q
    votes=[(j,8+j,S-c,c,0) for j in range(8)]
    votes.extend([(16,16,S,0,0),(16,17,S//2,S//2,0)])
    pack=[(0,1,S//256,S-S//256,0)]
    compare=[(0,1,S//2,S//2,0),(2,3,S//2,S//2,0)]
    def rows(a):
        return np.array(a+[(0,)*5]*(20-len(a)),dtype='<i8')
    return dict(basis=basis.astype('<f8'),bins=BINS,thresholds=np.array([.12,.55,.04],dtype='<f8'),
        votes=rows(votes),packet=rows(pack),compare=rows(compare),
        vote_initial=np.array((S//2,)*8+(0,)*12,dtype='<i8'))


def emit(path):
    with Path(path).open('xb') as f:
        np.savez_compressed(f,**declared_weights())


class Weights:
    def __init__(self,path=ROOT/'tone_weights.npz'):
        target=declared_weights()
        with np.load(path,allow_pickle=False) as z:
            need(set(z.files)==set(target),'weights inventory')
            for k,v in target.items():
                a=z[k]
                need(a.shape==v.shape and a.dtype==v.dtype,'weights type')
                if k=='basis':
                    need(np.max(np.abs(a-v))<1e-14,'Fourier coefficients')
                else:
                    need(np.array_equal(a,v),'direct coefficients')
                if k in ('votes','packet','compare'):
                    a=tuple(tuple(map(int,row)) for row in a)
                if k=='vote_initial':
                    a=tuple(map(int,a))
                setattr(self,k,a)
        self.sha256=sha256(Path(path).read_bytes()).hexdigest()


def read_wave(raw):
    with wave.open(io.BytesIO(raw),'rb') as f:
        need(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==FS
             and f.getcomptype()=='NONE','mono signed PCM16 at 16000 Hz required')
        n=f.getnframes()
        need(0<n<=MAX_FRAMES*N and n%N==0,'need 1..4096 complete windows of 512 samples')
        pcm=f.readframes(n)
        need(len(pcm)==2*n,'truncated PCM')
    return np.frombuffer(pcm,dtype='<i2').astype(float).reshape(-1,N)/32768


def detect(samples,weights):
    need(samples.ndim==2 and samples.shape[1]==N and len(samples)<=MAX_FRAMES,'sample shape')
    v=samples@weights.basis.T
    amplitudes=np.hypot(v[:,:8],v[:,8:])
    p=amplitudes.argmax(axis=1)
    top=np.take_along_axis(amplitudes,p[:,None],axis=1)[:,0]
    second=np.partition(amplitudes,-2,axis=1)[:,-2]
    min_amp,ratio,margin=weights.thresholds
    ok=(top>=min_amp)&(top**2>=ratio*2*np.mean(samples**2,axis=1))&(top-second>=margin)
    return np.where(ok,p,-1).tolist()


def checked(engine,inputs,rows,carry):
    x=tuple(map(int,inputs))+(0,)*(32-len(inputs))
    y,r=engine.step(x,rows,carry)
    if not all(y[n]*S+r[n]==a*x[i]+b*x[j]+d*Q+carry[n]
               for n,(i,j,a,b,d) in enumerate(rows)):
        raise ArithmeticError('HIA recurrence')
    return y,r


def token(pitch,duration):
    need(type(pitch) is int and type(duration) is int and 0<=pitch<8 and 1<=duration<=31,'token')
    return 2+pitch+8*(duration-1)


def untoken(u):
    need(2<=u<=249,'event outside alphabet')
    return ((u-2)%8,1+(u-2)//8)


def unpack(x):
    need(type(x) is int and 0<=x<=Q,'packet')
    if x==0:
        return []
    high,low=divmod(x,255)
    last,middle=divmod(high,256)
    codes=[low+1,middle,last] if low else [middle,last] if middle else [last]
    return [untoken(i) for i in codes]


def put(engine,weights,packet,u):
    if len(unpack(packet))>=3:
        raise Reject('more_than_three_events')
    need(2<=u<=249,'symbol')
    # Carry is zero on entry to each allowed update. No fourth update exists.
    y,r=checked(engine,(packet,u<<16),weights.packet,ZERO)
    need(unpack(y[0])==unpack(packet)+[untoken(u)],'non-reversible packet')
    return y[0]


def relations(engine,weights,packet):
    events=unpack(packet)
    if len(events)<2:
        return []
    values=[]
    for before,after in zip(events,events[1:]):
        values.extend((after[0]*(Q//8),(7-before[0])*(Q//8)))
    y,r=checked(engine,values,weights.compare,ZERO)
    need(not any(r),'comparison roundoff')
    cut=7*(Q//16)
    return [LABELS[1+(v>cut)-(v<cut)] for v in y[:len(events)-1]]


def winner(counts):
    n=sum(counts)
    if n>31:
        raise Reject('more_than_31_detected_frames')
    best=max(counts)
    if n==0 or best*3<2*n:
        raise Reject('ambiguous_event')
    return counts.index(best),n


class EventCell:
    """A frame vote bank, two-frame silence gate, and one terminal packet value."""
    def __init__(self,engine,weights):
        self.engine=engine
        self.w=weights
        self.packet=0
        self.frames=0
        self.reset_bank()

    def reset_bank(self):
        self.y=ZERO
        self.r=self.w.vote_initial

    def close_group(self):
        counts=self.y[:8]
        if sum(counts):
            p,d=winner(counts)
            self.packet=put(self.engine,self.w,self.packet,token(p,d))
        self.reset_bank()

    def feed(self,p):
        need(type(p) is int and -1<=p<8,'frame alphabet')
        if self.frames>=MAX_FRAMES:
            raise Reject('stream_too_long')
        self.frames+=1
        x=self.y[:8]+tuple(Q*int(j==p) for j in range(8))+(Q*int(p==-1),self.y[8])
        self.y,self.r=checked(self.engine,x,self.w.votes,self.r)
        if self.y[9]==Q:
            self.close_group()

    def finish(self):
        self.close_group()
        if not self.packet:
            raise Reject('no_event')
        return self.packet


def analyze(raw,weights,engine):
    before=engine.calls
    codes=detect(read_wave(raw),weights)
    stream=EventCell(engine,weights)
    common=dict(frames=len(codes),weights_sha256=weights.sha256,backend=engine.backend,
        detected=sum(k>=0 for k in codes),service_actions=0)
    try:
        for k in codes:
            stream.feed(k)
        packet=stream.finish()
        # No audio or chronological list enters the readout.
        relation=relations(engine,weights,packet)
    except Reject as err:
        return dict(common,accepted=False,reason=str(err),hia_calls=engine.calls-before)
    return dict(common,accepted=True,packet_q24=packet,events=unpack(packet),
                relations=relation,hia_calls=engine.calls-before)


def render(packet):
    """Create a canonical symbolic reconstruction. Original waveform is not retained."""
    events=unpack(packet)
    need(bool(events),'empty packet')
    out=io.BytesIO()
    with wave.open(out,'wb') as f:
        f.setparams((1,2,FS,0,'NONE','not compressed'))
        for i,(p,d) in enumerate(events):
            if i:
                f.writeframesraw(bytes(4*N))
            t=np.arange(N*d)
            x=.38*np.sin((2*np.pi*int(BINS[p])/N)*t)
            f.writeframesraw(np.rint(32768*x).astype('<i2').tobytes())
    return out.getvalue()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--input',type=Path)
    group.add_argument('--packet',type=int)
    group.add_argument('--emit',type=Path)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    if args.emit is not None:
        need(args.output is None,'one output')
        emit(args.emit)
        print(json.dumps({'sha256':Weights(args.emit).sha256}))
        return
    w=Weights()
    engine=h.CarryAssembly()
    if args.input is not None:
        need(args.input.stat().st_size<=2*N*MAX_FRAMES+65536,'WAV too large')
        result=analyze(args.input.read_bytes(),w,engine)
    else:
        result=analyze(render(args.packet),w,engine)
        need(result['accepted'] and result['packet_q24']==args.packet,'packet roundtrip')
    if args.output is not None and result['accepted']:
        blob=render(result['packet_q24'])
        replay=analyze(blob,w,engine)
        need(replay['accepted'] and replay['packet_q24']==result['packet_q24'],'WAV roundtrip')
        with args.output.open('xb') as f:
            f.write(blob)
        result.update(rendered_sha256=sha256(blob).hexdigest(),render_check_calls=replay['hia_calls'])
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=='__main__':
    main()
