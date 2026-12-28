"""Causal feedback for absolute (not innovation) boundary alphabets."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.study import reports,summarize,save
from joint.inference import comparisons
from .compare import HERE,readout
from .codec import (RATES,SCALES,GAIN,DT,EPS,terms,quantize,restore,pack,unpack,
                    open_loop,recover,roundtrip)

MODES=('hx','poly','leak','no_call','no_risk')
PAIRS=tuple((f'fb_hx{b}',f'{m}{b}')for b in RATES for m in
            ('hx','innovation','fb_leak','fb_poly','fb_no_call','fb_no_risk'))


def encode(x,mode,k,span,bits,verify=False):
    current=x[:,0].copy()
    s=np.zeros_like(current)
    h=terms(s,mode,GAIN)[1]
    err=0.
    overload=0
    codes=[]; frames=[]
    for t in range(1,12):
        K,r,*_=terms(s,mode,GAIN)
        p=s+DT*(-K*s-r+h)
        z=p+DT*k*(x[:,t]-current)
        q=quantize(z,span,bits)
        s=restore(q,span,bits)
        h=h+DT*EPS*(r-h)
        current=current+(s-p)/(DT*k)
        if verify:
            res=current-x[:,t]
            over=np.maximum(0.,np.abs(z)-span)
            overload+=np.count_nonzero(over)
            err=max(err,float(np.max(abs(res-(s-z)/(DT*k)))))
            assert np.max(abs(res)-(over+span/2**bits)/(DT*k))<1e-10
        codes.append(q)
        frames.append(current)
    return (np.stack(codes,axis=1),np.stack(frames,axis=1).clip(0.,255.),
            err,overload/(len(x)*220))


def feedback(x,mode,bits,n):
    tr=x[:n]
    k=.16/np.maximum(np.diff(tr,axis=1).std((0,1)),1.)
    z=open_loop(tr,mode,k,None)
    base=np.maximum(z.std((0,1)),1e-7)
    # The alphabet is calibrated under the same causal feedback as at test.
    spans=[];cost=[]
    for scale in SCALES:
        span=np.minimum(base*scale,4.)
        decoded=encode(tr,mode,k,span,bits)[1]
        spans.append(span)
        cost.append(((decoded-tr[:,1:])**2).mean((0,1)))
    span=np.stack(spans)[np.argmin(cost,axis=0),np.arange(20)]
    code,expected,err,_=encode(x,mode,k,span,bits,True)
    overload=encode(x[n:],mode,k,span,bits,True)[-1] if n<len(x) else np.nan
    buf=pack(x[:,0],code,bits)
    start,rx=unpack(buf,bits)
    assert np.array_equal(start,x[:,0]) and np.array_equal(rx,code)
    recon=recover(start,restore(rx,span,bits),mode,k,None)
    err=max(err,float(np.max(abs(recon[:,1:]-expected))))
    assert err<1e-10
    return recon,dict(bits=bits,mode='fb_'+mode,bytes=buf.shape[1],check=err,
                      overload=overload),span


def run(root,out):
    x,y,who=data(root)
    n=PREFIX
    yy=y[n:]
    scale=np.maximum(np.std(x[:n],axis=(0,1)),1.)
    pred={}
    details=[];scales=[]
    for b in RATES:
        for m in ('hx','innovation'):
            z=roundtrip(x,m,b,n)[0]
            pred[m+str(b)]=readout(z,y[:n])
        for m in MODES:
            z,meta,span=feedback(x,m,b,n)
            key='fb_'+m+str(b)
            pred[key]=readout(z,y[:n])
            mse=(((z[n:,1:]-x[n:,1:])/scale)**2).mean((0,1))
            details.append(dict(**meta,audio_mse=mse[:10].mean(),video_mse=mse[10:].mean(),
                                correct=np.sum(np.argmax(pred[key],1)==np.argmax(yy,1))))
            scales.append(dict(mode='fb_'+m,bits=b,**{f'span{j:02}':v for j,v in enumerate(span)}))
            print(key,details[-1]['correct'],meta['check'],flush=True)
    save(out/'feedback.csv',details)
    save(out/'feedback_widths.csv',scales)
    results,actors=reports('all',pred,yy,who[n:])
    save(out/'feedback_actors.csv',actors)
    save(out/'feedback_summary.csv',results)
    save(out/'feedback_paired.csv',comparisons('all',summarize(pred,yy,who[n:]),PAIRS))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
