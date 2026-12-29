"""Secondary deterministic reduction and a priori error bounds for fixed projections."""
from residual import (HERE,CAP,check,sha,frozen,SIZES,verified_model,make,challenges,initial_decoder,
                      TOL,digest,fp_trials,linear)
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import numpy as np
import ctypes as ct
from tempfile import TemporaryDirectory
import subprocess
from time import perf_counter
import resource

UNIT=F(1,1<<24)


def gamma(n):
    return n*UNIT/(1-n*UNIT)


def exact_scaled(a):
    rows=a.ravel().tolist()
    denom=max(float(t).as_integer_ratio()[1] for t in rows)
    return np.asarray([int(float(t)*denom) for t in rows],object).reshape(a.shape),denom


def bound(u,b):
    # All matrix entries are the actual saved FP32 numbers, lifted exactly.
    n=u.shape[0]
    check(u.shape==(n,32) and b.shape==(n,8) and 0<n<=4096,'shape')
    a,da=exact_scaled(u)
    c,dc=exact_scaled(b)
    ids=[4,5,6,7,24,25,26,27]
    selector=np.eye(32,dtype=int)[ids].astype(object)
    defect=int(abs(c.T@a-selector*(da*dc)).sum(axis=1).max())
    envelope=int((abs(c.T)@abs(a)).sum(axis=1).max())
    denom=da*dc
    length=7+(n-1).bit_length()
    eta=(defect+gamma(length)*envelope)/denom
    # With the deployed domain, |c-.5|<=.5 and |n|<=1.
    tolerance=F(1,50000)
    factor=F(3,32)+F(3,16)*eta
    distortion=F(3,32)*eta+F(3,16)*eta*(1+eta)
    # Five rounds cover subtract, power-of-two scaling, add, product and
    # one guard operation. No changed rounding mode, overflow or underflow.
    prod=distortion+gamma(5)*factor*(1+eta)
    read=prod+UNIT*(8+F(3,32)+prod)
    observed=read+UNIT*(F(3,32)+read)
    return dict(defect_num=str(defect),envelope_num=str(envelope),denominator=str(denom),
        product_path=length,defect=float(F(defect,denom)),envelope=float(F(envelope,denom)),
        coordinate_error=float(eta),gain_error=float(prod),observed_error=float(observed),
        below_gate=observed<tolerance)


class Tree:
    def __init__(self,path):
        flags=['-O3','-fPIC','-shared','-std=c11','-fno-fast-math',
               '-ffp-contract=off','-fexcess-precision=standard']
        out=Path(path)/'tree.so'
        src=HERE/'tree.c'
        subprocess.run(['cc',*flags,str(src),'-o',str(out)],check=True)
        self.info=dict(artifact=sha(out),source=sha(src),flags=flags)
        self.lib=ct.CDLL(str(out.resolve()))
        self.fn=self.lib.project
        self.fn.argtypes=(ct.c_size_t,ct.c_size_t)+(ct.c_void_p,)*5+(ct.c_int,)
        self.fn.restype=ct.c_int

    def project(self,x,u,b,parent,single,on):
        n,d=len(x),len(u)
        check(x.shape==(n,3,32) and u.shape==(d,32) and b.shape==(d,8)
              and parent.shape==(n,4) and type(on) is bool,'frame')
        x,u,bt,p=[np.ascontiguousarray(v,np.float32) for v in (x,u,b.T,parent)]
        check(np.max(abs(x))<=1 and np.max(abs(p))<=8,'domain')
        y=np.empty_like(p)
        xp,up,bp,pp,yp=(v.ctypes.data for v in (x,u,bt,p,y))
        if single:
            for i in range(n):
                check(self.fn(1,d,xp+384*i,up,bp,pp+16*i,yp+16*i,int(on))==0,'tree')
        else:
            check(self.fn(n,d,xp,up,bp,pp,yp,int(on))==0,'tree')
        return y


def run(old,new,folder):
    frozen()
    a,y0,_=make()
    b,y1,spans=challenges()
    x,y=np.concatenate((a,b)),np.concatenate((y0,y1))
    rec=json.loads((folder/'challenge.json').read_bytes())
    with TemporaryDirectory() as tmp:
        tree=Tree(tmp)
        info=dict(source=sha(__file__),build=tree.info,models=[])
        for size,metadata in zip(SIZES,rec['models'],strict=True):
            m=verified_model(size)
            u=m.input
            w=m.head[24:28]
            decoder=initial_decoder(m)
            full=bound(u,decoder)
            check(full['below_gate'],'error bound')
            with np.load(old/(size+'.npz'),allow_pickle=False) as f:
                h0=f['h']
            h1=np.load(new/(size+'.npy'),allow_pickle=False)
            original=json.loads((CAP/'results'/(size+'-forward.json')).read_bytes())
            check(digest(h0)==original['keys'] and digest(h1)==metadata['keys'],'keys')
            h=np.concatenate((h0,h1))
            parent={v:linear(h,w.T,v) for v in (False,True)}
            def branch(prior,vector,on):
                return tree.project(x,u,decoder,prior,vector,on)
            scores=fp_trials(x,h,y,spans,parent,branch)
            observed=max(scores[v][field] for v in ('batch','single')
                         for field in ('old_all','old_holdout','fresh_peak'))
            check(observed<=full['observed_error'],'violated')
            info['models'].append(dict(size=size,cert=full,scores=scores,observed=observed))
            print(size,observed,full['observed_error'],flush=True)
            del m,h,h0,h1
    info['peak_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with (folder/'tree.json').open('x') as f:
        json.dump(info,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('oldkeys',type=Path)
    p.add_argument('newkeys',type=Path)
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    run(args.oldkeys,args.newkeys,args.folder)
