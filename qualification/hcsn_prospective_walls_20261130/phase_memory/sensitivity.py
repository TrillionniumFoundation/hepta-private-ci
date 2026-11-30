"""Propagate scaled input tangents through the original 12-bin two-price cell."""
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import math
import os
import sys

import numpy as np
from scipy.linalg import expm, expm_frechet
from scipy.special import exprel

HERE=Path(__file__).resolve().parent
archive=Path(os.environ.get('HCSN_NATIVE_ARCHIVE',str(HERE.parents[1]/'hcsn_reachable_rate_20261130/native/native-direct-runner.zip')))
if hashlib.sha256(archive.read_bytes()).hexdigest()!='fa4dc01ed6adfd9946abba3eb2b989ae0ee46943c92f1584df605e66890c96f5':raise ValueError('native archive mismatch')
sys.path.insert(0,str(archive.resolve())+'/stage/hepta_spiking')
from pricing import Contract,Prices

LAW=Contract();BASE=Prices(LAW)
END=[Prices(replace(LAW,principal=z*LAW.principal)) for z in (.72,1.28)]
GAIN=(END[1].boundary-END[0].boundary)/(2*BASE.boundary);FORCE=np.logaddexp(0.,-1.5)
GRID=np.linspace(.015,1.30,12);DT=.25;D=LAW.sigma**2/2
QUOTES=np.array([[[p.equity(x),p.boundary/p.gamma*np.exp(-p.gamma*x)] for x in GRID] for p in END]);MID=QUOTES.mean(0);DELTA=(QUOTES[1]-QUOTES[0])/2
RESET=np.zeros(12);idx=np.searchsorted(GRID,.30);RESET[idx]=(.30-GRID[idx-1])/(GRID[idx]-GRID[idx-1]);RESET[idx-1]=1-RESET[idx]
RIGHT=np.diff(GRID);LEFT=np.diff(np.r_[0.,GRID]);VOL=np.diff(np.r_[0.,(GRID[:-1]+GRID[1:])/2,GRID[-1]+RIGHT[-1]/2])
LAGS=(1,4,16,64,256,1024)


def bernoulli_prime(x):
    out=np.empty_like(x);small=abs(x)<1e-3;s=x[small]
    out[small]=-.5+s/6-s**3/180+s**5/5040
    y=x[~small];a=np.expm1(y);out[~small]=(a-y*np.exp(y))/a**2
    return out


def generator(l,r):
    return np.diag(-np.r_[0.,l+np.r_[r,0.]])+np.diag(l,-1)+np.diag(np.r_[0.,r],1)


def step(state,raw,w,full,tangent=None,input_direction=None):
    p=state[:12];mark,e,put=state[12:];active=p.sum();fired=1-active;center=p@GRID/active
    signal=np.tanh(raw+w*mark+.25*fired);nmark=np.log1p(GAIN*signal)
    recovery=np.tanh(e/20);inward=np.tanh(put/20) if full else 0.
    drift=BASE.mu-.7*signal+FORCE*(recovery*(.30-center)-inward)+(mark-nmark)/DT
    xl=drift*LEFT/D;xr=-drift*RIGHT/D
    l=D/(VOL*LEFT)/exprel(xl);r=D/(VOL[:-1]*RIGHT)/exprel(xr);g=generator(l,r)*DT
    if tangent is None:
        transfer=expm(g)[1:,1:]
    else:
        grad=DT*generator(bernoulli_prime(xl)/VOL,-bernoulli_prime(xr)/VOL[:-1]);a,b=expm_frechet(g,grad)
        transfer=a[1:,1:];dtf=b[1:,1:]
    new=p@transfer+fired*RESET;table=MID+signal*DELTA
    out=np.r_[new,nmark,new@table]
    if not full:out[-1]=0.
    if tangent is None:return out
    dp=tangent[:,:12];dm,de,dput=tangent[:,12:].T;df=-dp.sum(1)
    dc=(dp@GRID+center*df)/active
    ds=(1-signal**2)*(input_direction+w*dm+.25*df);dn=GAIN*ds/(1+GAIN*signal)
    dphysical=(1-recovery**2)*de/20*(.30-center)-recovery*dc
    if full:dphysical-=(1-inward**2)*dput/20
    dmu=-.7*ds+FORCE*dphysical+(dm-dn)/DT
    dpnew=dp@transfer+(p@dtf)*dmu[:,None]+df[:,None]*RESET
    dvalues=dpnew@table+ds[:,None]*(new@DELTA)
    result=np.column_stack([dpnew,dn,dvalues]);
    if not full:result[:,-1]=0.
    return out,result


def initial(full):
    s=np.r_[RESET,0.,RESET@MID]
    if not full:s[-1]=0.
    return s


def zero_lags(amplitude,w,full):
    z=initial(full);hist={}
    for i in range(48+LAGS[-1]):
        z=step(z,amplitude if i<48 else 0.,w,full)
        lag=i-47
        if lag in LAGS:hist[lag]=np.array([z[12],1-z[:12].sum()])
    return hist


def logged(value,scale):
    if value==0.:return dict(sign=0,log10_abs=None)
    return dict(sign=int(np.sign(value)),log10_abs=float(math.log10(abs(value))+scale/math.log(10)))


def trial(amplitude,w,full):
    z=initial(full);tangent=np.zeros((2,15));scales=np.zeros(2);hist={};eps=1e-4
    hi=zero_lags(amplitude+eps,w,full);lo=zero_lags(amplitude-eps,w,full)
    errors=[]
    for i in range(48+LAGS[-1]):
        raw=amplitude if i<48 else 0.;old=z
        dx=np.array([i<48,i==0],dtype=float)*np.exp(-scales.clip(min=-600,max=600))
        z,dirs=step(z,raw,w,full,tangent,dx)
        sizes=np.max(np.abs(dirs),axis=1);tangent=dirs/sizes[:,None];scales+=np.log(sizes)
        lag=i-47
        if lag not in LAGS:continue
        _,now=step(old,raw,w,full,np.zeros((1,15)),np.ones(1))
        a=np.array([tangent[0,12],-tangent[0,:12].sum()]);first=np.array([tangent[1,12],-tangent[1,:12].sum()]);fd=(hi[lag]-lo[lag])/(2*eps)
        absolute=np.abs(a*np.exp(scales[0])-fd);errors.append(absolute.max())
        hist[lag]=dict(wall=z[12],fired=1-z[:12].sum(),entire_pulse=[logged(v,scales[0]) for v in a],first_tick=[logged(v,scales[1]) for v in first],
                       current_tick=[now[0,12],-now[0,:12].sum()],central_difference=fd.tolist(),absolute_error=absolute.tolist())
    return dict(self_weight=w,put=full,pulse=amplitude,max_fd_abs=max(errors),history=hist)


if __name__=='__main__':
    res=[trial(a,w,full) for w in (.1,6.) for full in (True,False) for a in (-1.,1.)]
    print(json.dumps(res,indent=2,allow_nan=False))
