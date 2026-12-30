"""Causal 10 ms packet concealment on a frozen public speech subset.
Inputs: a path containing recordings/ and a new output path. CPU NumPy only.
"""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import wave

os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import numpy as np

LOCK='9852481557faeab150a3e12024b8689f2ca7bbe71d3020c6915c2bf66b783d15'
SR=8000
N=80
LAGS=np.arange(20,134)
WIN=120
HOP=40
DT=HOP/N
K=.75
L=.5
A=3/16+9/16
B=.25
ARM='renewal'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def source_index():
    raw=Path(__file__).with_name('temporal_extra_index.json').read_bytes()
    assert sha(raw)==LOCK
    idx=json.loads(raw)
    assert len(idx['items'])==120 and len(set(x[1] for x in idx['items']))==120
    return idx

def read(path,oid):
    raw=path.read_bytes()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==oid
    with wave.open(io.BytesIO(raw),'rb') as f:
        assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(1,SR,2)
        x=f.readframes(f.getnframes())
    return np.frombuffer(x,dtype='<i2').astype(np.float64)/32768.

def observations(history):
    # Each score is a bounded match between two entirely past 15 ms segments.
    # The end times run from 35 to 70 ms, with a 5 ms hop.
    assert history.shape==(7*N,)
    end=np.arange(7*N-7*HOP,7*N+1,HOP)
    pos=end[:,None,None]-np.arange(WIN,0,-1)[None,None,:]
    assert pos.min()>=LAGS.max()
    x=history[pos]
    y=history[pos-LAGS[None,:,None]]
    cross=2*(x*y).sum(axis=2)
    norm=(x*x).sum(axis=2)+(y*y).sum(axis=2)
    return np.clip(cross/np.maximum(norm,1.e-20),0.,1.)

def carry(a,b,h,tau=DT,uncoupled=False):
    d=L+h
    astar=L/d
    bstar=A*h+B*h*astar
    if uncoupled:
        # Same equilibria and zero-input recovery exponents.
        return (astar+(a-astar)*math.exp(-L*tau),
                bstar+(b-bstar)*math.exp(-K*tau))
    gap=np.abs(d-K)
    u=tau*gap
    factor=np.divide(-np.expm1(-u),u,where=u!=0,out=np.ones_like(u))
    link=tau*np.exp(-np.minimum(d,K)*tau)*factor
    return (astar+(a-astar)*np.exp(-d*tau),
            bstar+(b-bstar)*math.exp(-K*tau)+K*B*h*(a-astar)*link)

def memory(rows,uncoupled=False):
    a=np.ones_like(rows[0])
    b=np.zeros_like(rows[0])
    for h in rows:
        a,b=carry(a,b,h,uncoupled=uncoupled)
    assert a.min()>=1/3-1.e-12 and a.max()<=1.+1.e-12
    assert b.min()>=-1.e-12 and b.max()<=1.+1.e-12
    return np.clip(1.5*(1.-a),0.,1.),np.clip(1.2*b,0.,1.)

def recover(history):
    rows=observations(history)
    h=rows[-1]
    r,b=memory(rows)
    support=.5*(r+b)
    # A candidate is the periodic continuation of the latest lag samples.
    j=np.arange(N)
    waves=history[(j[None,:] % LAGS[:,None])-LAGS[:,None]]
    t=(j+1)/N
    def readout(s,force_lag=None,force_gain=None):
        pos=np.argmax(h*(1.+s)) if force_lag is None else force_lag
        gain=h[pos]*(1.-t*(1.-s[pos])) if force_gain is None else force_gain
        return gain*waves[pos]
    recent=np.argmax(h)
    first=np.argmax(h>=.95*h[recent])
    chosen=np.argmax(h*(1.+support))
    result={
        ARM:readout(support),
        'silence':np.zeros(N),
        'last_sample':np.full(N,history[-1]),
        'last_packet':history[-N:].copy(),
        'pitch_copy':waves[recent],
        'pitch_ncc':h[recent]*waves[recent],
        'pitch_first95':h[first]*waves[first],
        'latest_only':readout(h),
        'temporal_mean':readout(rows.mean(axis=0)),
        'two_ema':readout(np.mean(memory(rows,True),axis=0)),
        'ready_only':readout(r),
        'boundary_only':readout(b),
        'clock_reset':readout(np.mean(memory(rows[-1:]),axis=0)),
        'gain_only':readout(support,force_lag=recent),
        'lag_only':readout(support,force_lag=chosen,force_gain=h[chosen]),
        'reverse_past':readout(np.mean(memory(np.r_[rows[-2::-1],rows[-1:]]),axis=0)),
        'shift_history':readout(np.mean(memory(np.r_[np.roll(rows[:-1],len(h)//2,axis=1),
                                                      rows[-1:]]),axis=0))
    }
    for half in (1,2,4,8):
        z=np.zeros_like(h)
        alpha=-math.expm1(-math.log(2.)/half)
        for v in rows:
            z += alpha*(v-z)
        result['ema_'+str(half)]=readout(z)
    return result,int(LAGS[recent]),int(LAGS[chosen])

def sanity():
    # Independent scalar constant-input reference with numerical integration.
    start=(.825,.164)
    peak=0.
    for h in (0.,.1,.25,.250000000001,.7,1.):
        ref=np.array(start)
        def field(v):
            a,b=v
            return np.array([L*(1.-a)-h*a, K*(A*h+B*h*a-b)])
        dt=DT/200
        for _ in range(200):
            u=field(ref)
            v=field(ref+.5*dt*u)
            w=field(ref+.5*dt*v)
            z=field(ref+dt*w)
            ref=ref+dt/6*(u+2*v+2*w+z)
        actual=np.array(carry(*start,np.array([h]))).ravel()
        peak=max(peak,float(np.abs(actual-ref).max()))
    assert peak<1.e-11
    a,l,r=recover(np.zeros(7*N))
    assert all(not np.any(x) for x in a.values())
    return peak

def run(root,out):
    idx=source_index()
    peak=sanity()
    sealed=[]
    dig=hashlib.sha256()
    for key,(rel,oid) in enumerate(idx['items']):
        x=read(Path(root)/rel,oid)
        for start in range(0,len(x)-8*N+1,8*N):
            history=x[start:start+7*N].copy()
            pred,lag0,lag1=recover(history)
            matrix=np.stack(list(pred.values()))
            assert np.isfinite(matrix).all()
            dig.update(np.asarray([key,start,lag0,lag1],dtype='<i8').tobytes())
            dig.update(matrix.astype('<f8').tobytes())
            sealed.append((key,start,matrix,lag0,lag1))
    forecast_digest=dig.hexdigest()
    names=list(pred)
    assert names[0]==ARM
    # Second pass: join the held-out packet only after predictions are sealed.
    energy=np.zeros(120)
    count=np.zeros(120,dtype=int)
    sq=np.zeros((120,len(names)))
    movement=np.zeros(len(names))
    changed=np.zeros(len(names),dtype=int)
    lag_change=0
    last=-1
    for key,start,matrix,lag0,lag1 in sealed:
        if key!=last:
            rel,oid=idx['items'][key]
            x=read(Path(root)/rel,oid)
            last=key
        y=x[start+7*N:start+8*N]
        energy[key]+=np.dot(y,y)
        sq[key]+=((matrix-y)**2).sum(axis=1)
        count[key]+=1
        movement+=((matrix-matrix[:1])**2).sum(axis=1)
        changed+=np.any(matrix!=matrix[:1],axis=1)
        lag_change+=int(lag0!=lag1)
    groups=sorted({p.split('_')[1] for p,_ in idx['items']})
    assert len(groups)==6
    per={}
    for g in groups:
        ids=[i for i,(p,_) in enumerate(idx['items']) if p.split('_')[1]==g]
        assert len(ids)==20 and energy[ids].sum()>0
        ratio=sq[ids].sum(axis=0)/energy[ids].sum()
        per[g]=dict(packets=int(count[ids].sum()),nmse=dict(zip(names,ratio.tolist())))
    stats={}
    for i,k in enumerate(names):
        ratio=np.array([per[g]['nmse'][k] for g in groups])
        stats[k]=dict(speaker_macro_nmse=float(ratio.mean()),
                      full_mse=float(sq[:,i].sum()/(N*len(sealed))),
                      global_snr_db=float(10*math.log10(energy.sum()/sq[:,i].sum())),
                      packets_different_from_main=int(changed[i]),
                      rms_from_main=float(math.sqrt(movement[i]/(N*len(sealed)))),
                      main_wins_clips=int(np.count_nonzero(sq[:,0]<sq[:,i])),
                      main_loses_clips=int(np.count_nonzero(sq[:,0]>sq[:,i])),
                      main_wins_speakers=sum(per[g]['nmse'][ARM]<per[g]['nmse'][k] for g in groups))
    output=dict(source_sha256=sha(Path(__file__).read_bytes()),index_sha256=LOCK,
                forecast_sha256=forecast_digest,numpy=np.__version__,
                files=120,files_scored=int((count>0).sum()),packets=len(sealed),
                packet_samples=N,rate=SR,lag_changes=lag_change,
                max_rk4_error=peak,primary=[ARM,'speaker_macro_nmse'],
                per_speaker=per,metrics=stats,per_clip_packet_counts=count.tolist())
    with Path(out).open('x') as f:
        json.dump(output,f,indent=2,allow_nan=False)
        f.write('\n')
    print(len(sealed),lag_change,peak)
    for k,r in stats.items():
        print(k,round(r['speaker_macro_nmse'],6),round(r['global_snr_db'],3),
              r['main_wins_clips'],r['main_wins_speakers'])

if __name__=='__main__':
    run(*sys.argv[1:])
