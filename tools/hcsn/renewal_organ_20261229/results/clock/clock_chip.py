"""Consistent observer ports for ACT edits. Hidden process and input strings do not reach the fit features."""
import numpy as np
from clock_fast import vectors,table
LAGS=(1,2,4,8,16,24)
def port(x):
    n,t=x.shape
    v=vectors(x,history=True)
    trace=v.pop('trace')
    for lag in LAGS:v['old'+str(lag)]=trace[:,t-lag]
    v['length']=np.full(n,t,'i4')
    alpha=table()[1,:,0,0]
    e=np.zeros((n,2));mem=e.copy()
    f,g=np.exp(-1.),-np.expm1(-1.)
    for j in range(t+1):
        e=alpha*e+(1-alpha)*(x[:,j,None]if j<t else 0.)
        mem=f*mem+g*e
        if t-j in LAGS:v['tap'+str(t-j)]=e.copy()
    if not np.array_equal(v['ewma'],e):raise ValueError('EWMA replay')
    v['et']=mem
    return v
def prepare(v,arm):
    if arm=='H':
        m=v['margins'];T=2*(v['memory'][:,:,0]-v['memory'][:,:,1])
        weights=v['wh'];L=v['hl']
        taps=[v['old'+str(lag)]for lag in LAGS]
    elif arm=='E':
        m=v['ewma'];T=v['et'];weights=v['we'];L=v['el']
        taps=[v['tap'+str(lag)]for lag in LAGS]
    else:raise ValueError('arm')
    avg=(weights[:,:2]*m).sum(1)
    return dict(m=m,T=T,taps=taps,w=weights,L=L,n=v['length'],old=avg)
def design(p,mode):
    """First 4 coordinates are from two symmetric ACT rows of each child."""
    m=p['m'];t=p['T'];w=p['w'];ll=p['L'];n=p['n']
    base=np.hstack([m,t])
    if mode=='four':return base
    if mode=='gate':return np.hstack([base,base*w[:,[0,1,0,1]]])
    if mode not in ('field','trace','wide'):raise ValueError('mode')
    buf=[base]
    if mode in ('trace','wide'):buf.extend(p['taps'])
    signals=np.hstack(buf)
    dis=np.sign(m[:,0]*m[:,1])
    c=np.column_stack([np.ones(len(m)),w[:,:2],np.tanh((ll[:,:2]-ll[:,2:])/np.sqrt(n[:,None])),
           np.abs(m),dis,1/np.sqrt(n)])
    if mode=='wide':
        c=np.column_stack([c,np.abs(signals),np.sign(m[:,0,None]*signals),m[:,0,None]*signals])
    return (c[:,:,None]*signals[:,None,:]).reshape(len(m),-1)
