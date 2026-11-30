"""Reproduce multilevel Blue Brain Challenge B voltage diagnostic."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np
from scipy.special import log_ndtr, ndtr

ARCHIVE = "5620feec68952003e8e9ea7358241f8f865ddad9627ce896fe954f9fcd6b8946"
PROTOCOL = "ab7b1bd1f3c836e5da0f8e994fd76359e1691e739f4ad06f4a1078853d3a0298"

def digest(a):
    return hashlib.sha256(a).hexdigest()

def contiguous(mask):
    edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    runs=edges.reshape(-1,2)
    return max(runs,key=lambda r:r[1]-r[0])

def inputs(t,current):
    dt=np.median(np.diff(t))
    if not np.allclose(np.diff(t),dt,rtol=2e-5,atol=2e-8):
        raise ValueError("irregular acquisition time")
    base=np.median(current[t<t[0]+.1])
    middle=np.median(current[(t>t[-1]*.45)&(t<t[-1]*.55)])
    if middle<=base:
        raise ValueError("non-depolarizing sweep")
    n=max(1,round(.010/dt))
    smooth=np.convolve(current,np.ones(n)/n,mode="same")
    a,b=contiguous(smooth>(base+middle)/2)
    if (b-a)*dt<.5:raise ValueError("brief plateau")
    n0=a+round(.01/dt)
    n1=b-round(.01/dt)
    amp=float(np.median(current[n0:n1])-base)
    return n0,n1,amp,dt

def spike_inventory(t,v,begin,end,dt,cut):
    derivative=np.gradient(v,t*1000.)
    ids=np.flatnonzero((v[:-1]<=0)&(v[1:]>0))+1
    ids=ids[(ids>=begin)&(ids<end)]
    episodes=[]
    for idx in ids:
        if episodes and t[idx]-episodes[-1][0]<.002-1e-10:continue
        left=max(0,idx-int(np.floor(.003/dt+1e-6)))
        rise=[i for i in range(left+1,idx+1) if derivative[i-1]<cut<=derivative[i]]
        if rise:
            j=rise[0]
            tau=t[j-1]+(cut-derivative[j-1])*(t[j]-t[j-1])/(derivative[j]-derivative[j-1])
            theta=float(np.interp(tau,t,v))
        else:tau,theta=None,None
        right=min(len(v),idx+1+int(np.floor(.001/dt+1e-6)))
        peak_time=t[idx+np.argmax(v[idx:right])]
        episodes.append((t[idx],peak_time,tau,theta))
    return episodes

def read_archive(path,cut,anchor):
    result=[];counts=[]
    with zipfile.ZipFile(path) as z:
        for key in sorted(k for k in z.namelist() if '/train/train3/' in k and k.endswith('.asc')):
            rows=np.loadtxt(io.BytesIO(z.read(key)),skiprows=3)
            if rows.shape[1]!=3: raise ValueError("labelled three-column trace required")
            t,current,v=rows.T
            a,b,amp,dt=inputs(t,current)
            spikes=spike_inventory(t,v,a,b,dt,cut)
            id_=Path(key).stem
            cell=key.split('/')[1]
            nrow,nth,changes=0,0,[]
            for j,(_,peak,_,_) in enumerate(spikes):
                start=peak+anchor/1000.;stop=start+.002
                if stop>=t[b-1]:continue
                following=spikes[j+1] if j+1<len(spikes) else None
                if following is not None and (following[2] is None or following[2]<=stop):continue
                v0=float(np.interp(start,t,v));v1=float(np.interp(stop,t,v))
                inside=v[(t>=start)&(t<=stop)]
                if max(v0,v1,inside.max(initial=-np.inf))>=-20.:continue
                previous=30. if j==0 else min(500.,(peak-spikes[j-1][1])*1000.)
                x=[v0,np.log1p((start-t[a])*1000),np.log1p(previous),float(j==0),amp]
                yi=(v1-v0)/2.
                th=following[3] if following is not None else None
                result.append(dict(cell=cell,trace=id_,x=x,slope=yi,threshold=th))
                nrow+=1;nth+=th is not None
                if th is not None:changes.append(th-v0)
            counts.append(dict(cell=cell,trace=id_,amp=amp,n_spikes=len(spikes),
                missing_onsets=sum(s[2] is None for s in spikes),plateau_s=float(t[b-1]-t[a]),
                n_slope=nrow,n_threshold=nth,
                mean_observed_gap_mV=float(np.mean(changes)) if changes else None))
    return result,counts

def linear_fit(x,y,weights,target):
    # Feature standardization, intercept and ridge all use training levels only.
    mu=np.average(x,axis=0,weights=weights)
    sd=np.sqrt(np.average((x-mu)**2,axis=0,weights=weights))
    sd=np.where(sd<1e-9,1.,sd)
    Z=(x-mu)/sd
    center=np.average(y,weights=weights)
    gram=Z.T@(weights[:,None]*Z)
    gram.flat[::len(gram)+1]+=.01
    coeff=np.linalg.solve(gram,Z.T@(weights*(y-center)))
    return (target-mu)/sd@coeff+center,coeff/sd

def pooled(records,counts,target):
    result=[]
    for cell in sorted({r['cell'] for r in counts}):
        sample=[r for r in records if r['cell']==cell and r[target] is not None]
        registered=sorted([r for r in counts if r['cell']==cell],key=lambda r:r['amp'])
        ids=np.array([r['trace'] for r in sample]);X=np.array([r['x'] for r in sample]);Y=np.array([r[target] for r in sample])
        for j,group in enumerate(registered):
            g=group['trace'];test=ids==g;train=~test
            use,nn=np.unique(ids[train],return_counts=True)
            status=["interior","endpoint"][int(j==0 or j==len(registered)-1)]
            row=dict(cell=cell,trace=g,amp=group['amp'],position=status,n_train_levels=len(use),n_test=int(sum(test)))
            if not test.any() or len(use)<3:
                row['status']='insufficient';result.append(row);continue
            by=dict(zip(use,nn));w=np.array([1/(len(use)*by[n]) for n in ids[train]])
            baseline=np.average(Y[train],weights=w)
            variants={'constant':np.full(sum(test),baseline)}
            for name,d in [('history',4),('history_and_current',5)]:
                pred,coef=linear_fit(X[train,:d],Y[train],w,X[test,:d])
                variants[name]=pred
                if d==5:row['current_coefficient_per_100pA']=float(100*coef[-1])
            row['status']='scored'
            row['observed_mean']=float(Y[test].mean())
            row['mse']={k:float(np.mean((v-Y[test])**2)) for k,v in variants.items()}
            result.append(row)
    summary={}
    for cell in sorted({r['cell'] for r in result}):
        sub=[r for r in result if r['cell']==cell and r['status']=='scored']
        groups={}
        for selection in ('all','interior','endpoint'):
            chosen=[r for r in sub if selection=='all' or r['position']==selection]
            if chosen:
                rms={k:float(np.sqrt(np.mean([r['mse'][k] for r in chosen]))) for k in chosen[0]['mse']}
                groups[selection]=dict(levels=len(chosen),rows=sum(r['n_test'] for r in chosen),rmse=rms,
                    improved_levels=sum(r['mse']['history_and_current']<r['mse']['history'] for r in chosen))
        summary[cell]=groups
    return dict(summary=summary,held_levels=result)

def fixtures():
    g=np.random.default_rng(71361);x=g.normal(size=(50,5));y=.4*x[:,0]+g.normal(size=50)
    w=np.ones(50)/50;held=g.normal(size=(11,5))
    p,_=linear_fit(x,y,w,held);xx=x.copy();xx[:,0]/=1000.;hh=held.copy();hh[:,0]/=1000.
    q,_=linear_fit(xx,y/1000.,w,hh)
    unit_err=float(max(abs(p-q*1000.)))
    def first(d,t,v,s):
        return ndtr((v*t-d)/(s*np.sqrt(t)))+np.exp(2*v*d/s**2+log_ndtr(-(v*t+d)/(s*np.sqrt(t))))
    errors=[]
    for v in [.2,.7,1.3]:
        c=.5/v
        for n in range(1,7):
            for t in [.01,.3,1.,4.]:
                errors.append(abs(first(n*.16,t,v,.28)-first(n*.16*c,t,v*c,.28*c)))
    assert unit_err<1e-11 and max(errors)<1e-11
    return dict(voltage_unit_error=unit_err,first_passage_gauge_error=float(max(errors)))

def main(archive,out):
    assert digest(archive.read_bytes())==ARCHIVE
    protocol=Path(__file__).with_name("PROTOCOL.md")
    assert digest(protocol.read_bytes())==PROTOCOL
    report={'archive_sha256':ARCHIVE,'protocol_sha256':PROTOCOL,'fixtures':fixtures(),'conditions':{}}
    for anchor in (5,8,12):
        for cut in (10,20,40):
            rows,counts=read_archive(archive,cut,anchor)
            report['conditions'][f"anchor={anchor},cut={cut}"]={
                'traces':counts,'slope':pooled(rows,counts,'slope'),'threshold':pooled(rows,counts,'threshold')}
    out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v['summary'] for k,v in report['conditions']['anchor=8,cut=20'].items() if k!='traces'},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();main(a.archive,a.out)
