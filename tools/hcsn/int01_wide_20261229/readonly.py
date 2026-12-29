"""An exact read-only alternative for the fixed s=3 PRED row. No model write."""
import math
import argparse
import json
import struct
from long_local import Q,local,need,canonical,sha
from attribution import OUT
from live_job import OUT as LIVE


def trunc(n,d):
    return (1 if n>=0 else -1)*(abs(n)//d)


def coefficients(parent):
    # Construct only a correction from the immutable parent F32 coefficients.
    import numpy as np
    w=parent.physical['heads.PRED.weight'][0]
    b=parent.physical['heads.PRED.bias'][0]
    need(w.dtype.str=='<f4' and b==.5,'parent contract')
    a=[round(float(z)*Q) for z in w]
    residual=[2*round(float(z)*Q/2)-v for z,v in zip(w,a)]
    need(all(x in (-1,0,1) for x in residual),'ternary adjustment')
    c=round(float(np.float32(7/12))*Q)
    plus=[i for i,x in enumerate(residual) if x==1]
    minus=[i for i,x in enumerate(residual) if x==-1]
    return a,residual,plus,minus,c


def read_only(state,h):
    a,_,plus,minus,c=state
    # Emulate access to the parent's dot product before division by Q.
    # Arbitrary precision integers also make the independent check overflow-free.
    u=sum(v*int(t) for v,t in zip(a,h))+Q*Q//2
    correction=sum(int(h[i]) for i in plus)-sum(int(h[i]) for i in minus)
    twice=u+correction+(2*c-Q//2)*Q
    need(twice%2==0,'exact integer correction')
    return [u,correction,twice//2]


def parent_values(n):
    """Independently reconstruct the analytic parent and HIA-selected F32 row."""
    def mode(i,k):
        if ((2*i+1)*k)%(2*n)==n:
            return 0.
        return math.cos((math.pi/n)*(i+.5)*k)*math.sqrt(2./n)/(math.sqrt(n)/8)
    def f32(u):
        return struct.unpack('<f',struct.pack('<f',u))[0]
    return [f32(.5*(.5*mode(i,32)+.5*mode(i,36))) for i in range(n)]


def derive_coefficients(size,n):
    original=parent_values(n)
    payload=b''.join(struct.pack('<f',w/2) for w in original)+struct.pack('<f',7/12)
    label={'0.1B':'SMALL','0.5B':'HALF','1B':'ONE'}[size]
    need(sha(payload)==json.loads((LIVE/f'{label}_INPUT.json').read_bytes())['patch'],'physical HIA row')
    return [2*round(w*Q/2)-round(w*Q) for w in original],round(struct.unpack('<f',payload[-4:])[0]*Q)


def arithmetic(data,ref,attr):
    need(data['size']==ref['size']==attr['size'] and data['owner'] is False,'scope')
    need(data['records_sha256']==attr['records_sha256']==sha(canonical(ref['records'])),'hidden chain')
    n=data['width']
    need(n=={'0.1B':1024,'0.5B':2048,'1B':2560}[data['size']],'width')
    d=data['ternary']
    need(len(d)==n and all(type(x)==int and abs(x)<=1 for x in d),'delta format')
    need((d,data['bias'])==derive_coefficients(data['size'],n),'independent row and bias')
    need(data['extra_synthetic_checks']==14,'endpoint tests')
    nnz=sum(x!=0 for x in d)
    need(len(data['numerators'])==len(attr['pred_first_q24'])==32,'events')
    no_remainder=[]
    for (u,w,v),(old,new) in zip(data['numerators'],attr['pred_first_q24']):
        need(all(type(x)==int for x in (u,w,v)) and abs(w)<=8*Q*nnz,'integer domain')
        need(trunc(u,Q)==old and trunc(v,Q)==new,'direct scores')
        need(2*v==u+w+(2*data['bias']-Q//2)*Q,'exact correction')
        no_remainder.append(trunc(old*Q+w+(2*data['bias']-Q//2)*Q,2*Q))
    return dict(width=n,nonzero_terms=nnz,exact_from_accumulator=32,
                lost_remainder_mismatches=sum(a!=b[1] for a,b in zip(no_remainder,attr['pred_first_q24'])),
                checked_coefficients=n+1,extra_synthetic_checks=data['extra_synthetic_checks'])


def run(repo,assets,label):
    ref=json.loads((OUT/f'SWEEP_{label}.json').read_bytes())
    attr=json.loads((OUT/f'ATTR_{label}.json').read_bytes())
    state=None
    data={'size':ref['size'],'owner':False,'numerators':[]}
    def observe(i,parent,child,h,selected,readouts):
        nonlocal state
        if state is None:
            state=coefficients(parent)
            a,d,plus,minus,c=state
            data.update(width=len(a),bias=c,ternary=d)
            target=child.physical['heads.PRED.weight'][0]
            need(all(2*round(float(t)*Q)==v+z for t,v,z in zip(target,a,d)),'all row coefficients')
            need(round(float(child.physical['heads.PRED.bias'][0])*Q)==c,'HIA intercept')
            checks=0
            for amp in [-8*Q,-Q,-1,0,1,Q,8*Q]:
                for signs in [False,True]:
                    v=[amp*(-1 if signs and i%2 else 1) for i in range(len(a))]
                    direct=sum(round(float(t)*Q)*k for t,k in zip(target,v))+c*Q
                    need(read_only(state,v)[-1]==direct,'signed synthetic case')
                    checks+=1
            data['extra_synthetic_checks']=checks
        data['numerators'].append(read_only(state,h))
    check=local(repo,assets,ref['size'],tile=32,observer=observe)
    need(check['records']==ref['records'],'same hidden trajectory')
    data['records_sha256']=sha(canonical(check['records']))
    arithmetic(data,ref,attr)
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('label',choices=['SMALL','HALF','ONE'])
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.assets,a.label),separators=(',',':')))
