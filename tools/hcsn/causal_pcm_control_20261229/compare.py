"""Run standalone matched-rate baselines. Optionally connect the separate pcm module."""
import argparse
import sys
from pathlib import Path
from importlib.util import spec_from_file_location,module_from_spec
from tempfile import TemporaryDirectory
import json
import hashlib
import math
import numpy as np
from inputs import load,require,WIDTH,ROWS,PIN
from spectra import (best,rebuild,bypass,q24,unq24,encode,decode,packed,unpack,
                     pack24,decode24,MAX24)


def metrics(x,r,n):
    require(r.shape==x.shape and np.isfinite(r).all(),'decoded signal')
    mask=np.arange(WIDTH)<n[:,None]
    err=(x-r)*mask
    energy=np.sum(x*x*mask,axis=1)
    sse=(err*err).sum(axis=1)
    denom=np.sqrt(energy*np.sum(r*r*mask,axis=1))
    cosine=(r*x*mask).sum(1)/np.where(denom>0,denom,1.)
    original=abs(np.fft.fft(mask*x,norm='ortho'))
    estimated=abs(np.fft.fft(mask*r,norm='ortho'))
    discrepancy=np.sqrt(np.sum((original-estimated)**2,axis=1)/energy)
    return dict(mse=float(sse.sum()/n.sum()),mae=float(abs(err).sum()/n.sum()),
                snr=float(10*np.log10(energy.sum()/sse.sum())),
                wins_vs_silence=int((sse<energy).sum()),p90=float(np.quantile(sse/n,.9)),
                normalized_mse=float(np.mean(sse/energy)),cosine=float(np.mean(cosine)),
                spectral_error=float(np.mean(discrepancy)))


def compare(x,n,main,other):
    mask=np.arange(WIDTH)<n[:,None]
    a=(((main-x)**2)*mask).sum(1)
    b=(((other-x)**2)*mask).sum(1)
    delta=10*np.log10(b/a)
    w,l=int((delta>1e-10).sum()),int((delta< -1e-10).sum())
    p=min(1.,2.*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
    return dict(snr_gain=float(10*np.log10(b.sum()/a.sum())),mean_gain=float(delta.mean()),
                wins=w,losses=l,p=p,peak=float(abs(main-other)[mask].max()),
                ratio=float(a.sum()/b.sum()))


def controls(x,L):
    m=2*L
    loc,val=best(x,L)
    yield 'same64',128*L,rebuild(loc,val)
    yield 'same32',64*L,rebuild(loc,val.astype('<f4').astype(float))
    yield 'same24',24*m,rebuild(loc,unq24(q24(val)))
    yield 'bypass24',24*m,rebuild(*bypass(loc,val))
    yield 'double_coordinates',128*m,rebuild(*best(x,m))
    # One oracle is optimal only for full, unmasked orthonormal DCT energy.
    for sections in (1,4,8,16):
        for kind in ('dct','fourier'):
            idx,values=best(x,L,sections,kind)
            yield f'{kind}_pairs_{sections}',24*m,rebuild(idx,unq24(q24(values)),kind)
        for family in ('dct_low','dct_125','fft_low','fft_125'):
            state=encode(x,m,family,sections)
            yield f'{family}_s{sections}',24*m,decode(unq24(q24(state)).astype('<f4'),family,sections)
        yield f'packed24_s{sections}',24*m,decode24(transport(pack24(x,m,sections)),sections)
        yield f'packed32_s{sections}',32*m,unpack(packed(x,m,sections),sections)
    for family in ('means','linear'):
        state=encode(x,m,family)
        yield family,24*m,decode(unq24(q24(state)).astype('<f4'),family)


def same_output(a,b):
    return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()


def transport(a):
    # Little endian three-byte payload, no waveform or per-sample state output.
    require(a.dtype.kind in 'iu' and a.min()>=0 and int(a.max())<=MAX24,'state width')
    x=a.astype('<u4').reshape(-1)
    packed=x.view('u1').reshape(-1,4)[:,:3].copy().tobytes()
    unpacked=np.zeros((len(x),4),dtype=np.uint8)
    unpacked[:,:3]=np.frombuffer(packed,dtype=np.uint8).reshape(-1,3)
    b=unpacked.view('<u4').reshape(a.shape).astype(a.dtype)
    require(np.array_equal(a,b) and len(packed)==3*a.size,'wire')
    return b


def swaps(pcm,x,n,state,normal,loc,v):
    # Check every output coordinate for equality; score only valid samples.
    shifted=np.roll(state,-1,axis=0)
    full=pcm.decode(shifted)
    require(same_output(full,np.roll(normal,-1,axis=0)),'cyclic identity')
    flipped=pcm.decode(state[:,::-1,:].copy())
    require(same_output(flipped,normal),'permutation identity')
    result=dict(cyclic_exact=True,permutation_exact=True,cyclic=metrics(x,full,n))
    # Swap the highest-energy two-word channel. One-word interventions generally
    # leave the valid two-dimensional image of the physical map.
    for name,part in (('pair',slice(None)),('first',0),('second',1)):
        accepted=[]
        rows=[]
        rejected=0
        for i in range(len(state)):
            j=(i+1)%len(state)
            row=state[i:i+1].copy()
            row[0,0,part]=state[j,0,part]
            duplicate=bool(loc[j,0] in loc[i,1:])
            try:
                estimate=pcm.decode(row)
            except ValueError:
                if name=='pair':
                    require(duplicate,'unexpected pair rejection')
                rejected+=1
                continue
            if name=='pair':
                require(not duplicate,'duplicate accepted')
                idx=loc[i:i+1].copy()
                values=v[i:i+1].copy()
                idx[0,0],values[0,0]=loc[j,0],v[j,0]
                expected=rebuild(idx[:,None],values[:,None])
                require(same_output(estimate,expected),'pair output')
            accepted.append(i)
            rows.append(estimate[0])
        rec=dict(accepted=len(accepted),rejected=rejected)
        if accepted:
            rec['metrics']=metrics(x[accepted],np.stack(rows),n[accepted])
        result[name]=rec
    return result


def trial(x,n,L,pcm=None,op=None):
    require(x.dtype==np.float64 and x.shape==(ROWS,WIDTH) and np.isfinite(x).all() and
            abs(x).max()<=1 and L in (32,64) and n.shape==(ROWS,) and np.all((n>0)&(n<=WIDTH)),
            'task')
    require(not x[np.arange(WIDTH)>=n[:,None]].any(),'padding')
    loc,val=best(x,L)
    expected=rebuild(loc,val)
    report=dict(channels=L,words=2*L,nominal_bits=48*L,controls={})
    if pcm is not None:
        state=pcm.encode(x,L,op)
        require(state.dtype==np.int64 and state.shape==(len(x),L,2) and state.min()>=0 and
                int(state.max())<=MAX24,'state')
        if op is not None:
            require(np.array_equal(state,pcm.encode(x,L,None)),'native state')
        state=transport(state)
        mapped,values,offset=pcm.invert(state)
        require(np.array_equal(mapped,loc[:,0,:]),'exact addresses')
        normal=pcm.decode(state)
        require(normal.dtype==np.float64 and same_output(normal,rebuild(mapped[:,None],values[:,None])),
                'decoded equality')
        compare_direct=compare(x,n,normal,expected)
        report.update(physical=metrics(x,normal,n),addresses=int(mapped.size),
                      max_coefficient_gap=float(abs(values-val[:,0,:]).max()),max_offset=offset,
                      swaps=swaps(pcm,x,n,state,normal,mapped,values),
                      observed_bytes=int(state.nbytes//len(x)),
                      parity=bool(abs(compare_direct['snr_gain'])<.001))
    else:
        normal=expected
    report['silence']=metrics(x,np.zeros_like(x),n)
    for name,bits,r in controls(x,L):
        report['controls'][name]=dict(bits=bits,quality=metrics(x,r,n),paired=compare(x,n,normal,r))
    if pcm is not None:
        names=('same24','bypass24','packed24_s1','packed24_s4')
        beats={}
        for name in names:
            result=report['controls'][name]['paired']
            beats[name]=bool(result['snr_gain']>.1 and result['wins']>=48 and result['p']<.05)
        report.update(wire_bytes=6*L,beats=beats,advantage=all(beats.values()))
    return report


def module(path):
    p=Path(path).resolve()
    spec=spec_from_file_location('pcm_adapter',p)
    pcm=module_from_spec(spec)
    spec.loader.exec_module(pcm)
    return pcm


def evaluate_arrays(x,n,pcm=None,op=None):
    """The independent collectors below load the registered development set only."""
    result=dict(files=len(x),valid=int(n.sum()),comparison='physical' if pcm else 'same64',
                results=[trial(x,n,L,pcm,op) for L in (32,64)])
    if op is not None:
        result['native']=op.report
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('folder',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--pcm',type=Path)
    p.add_argument('--native',action='store_true')
    a=p.parse_args()
    require(not a.native or a.pcm is not None,'native adapter')
    x,n=load(a.source,a.folder)
    pcm=module(a.pcm) if a.pcm is not None else None
    with TemporaryDirectory() as tmp:
        op=pcm.Native(tmp) if a.native else None
        result=evaluate_arrays(x,n,pcm,op)
    result['development_inventory']=PIN
    if pcm:
        result['adapter']=hashlib.sha256(a.pcm.read_bytes()).hexdigest()
    with a.out.open('x') as f:
        json.dump(result,f,separators=(',',':'),allow_nan=False)


if __name__=='__main__':
    main()
