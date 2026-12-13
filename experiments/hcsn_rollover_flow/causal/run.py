"""Byte prediction with calibration, selection and test crates kept separate."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
import argparse
import csv
import ctypes as ct
import hashlib
from pathlib import Path
import subprocess
import tempfile
import time
import tomllib
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from flow.kernel import LOOK, SCALE, R, RX, CENTER, flow

HOME=Path(__file__).resolve().parent
CLOCK=time.perf_counter
sha=lambda b:hashlib.sha256(b).hexdigest()
GROUPS=('counts','calibration','validation','test')
GRID={'age':(.0,.55,.8,.95),'hx':(.03,.10,.30,.60),'poly':(.03,.10,.30,.60)}
MID=8*SCALE+round(CENTER*SCALE)


def corpus(root):
    crates=[]
    for d in (root/'codex-rs/third_party').iterdir():
        if (not d.is_dir() or not (d/'Cargo.toml').is_file() or
            not list(d.glob('LICENSE*'))):
            continue
        pkg=tomllib.loads((d/'Cargo.toml').read_text())['package']
        if pkg.get('license') not in ('MIT OR Apache-2.0','Apache-2.0','BSD-3-Clause','MIT','Apache-2.0 OR MIT'):
            continue
        name=pkg['name']
        files=[f for f in (d/'src').rglob('*.rs') if f.is_file() and not f.is_symlink() and f.stat().st_size>=2048]
        if not files:
            continue
        tag=sha(('hcsn-byte-v1-'+name).encode())
        files.sort(key=lambda f:(-f.stat().st_size,sha(f.relative_to(d).as_posix().encode())))
        crates.append((tag,files))
    assert len(crates)==len(set(k for k,f in crates))==17
    seen=set();buf=[];roles=[];ids=[];summary=[]
    for j,(tag,files) in enumerate(sorted(crates)):
        group=0 if j<6 else 1 if j<9 else 2 if j<12 else 3
        budget=(160000,72000,72000,180000)[group]
        digest=hashlib.sha256()
        start=len(buf)
        for f in files:
            if budget<2048:
                break
            block=f.read_bytes()[:min(budget,32768)]
            key=sha(b' '.join(block.split()))
            if key in seen:
                continue
            seen.add(key)
            digest.update(len(block).to_bytes(4,'little'))
            digest.update(block)
            buf.append(block)
            budget-=len(block)
            roles.append(group);ids.append(j)
        summary.append(dict(crate=j,group=GROUPS[group],files=len(buf)-start,
                            bytes=sum(map(len,buf[start:])),sha256=digest.hexdigest()))
    lens=np.array(list(map(len,buf)),dtype='i4')
    return (np.frombuffer(b''.join(buf),dtype='u1'),lens,np.array(roles,'i4'),
            np.repeat(ids,lens),summary)


def compile_lib(td):
    dst=Path(td)/'predict.so'
    subprocess.run(['g++','-O3','-ffp-contract=off','-std=c++17','-fPIC','-shared',
                    str(HOME/'counts.cpp'),'-o',str(dst)],check=True)
    lib=ct.CDLL(str(dst))
    p,i,d=ct.c_void_p,ct.c_int,ct.c_double
    lib.counts.argtypes=[p,p,p,i,i,p]
    lib.counts.restype=None
    lib.states.argtypes=[p,i,p,i,d,d,d,p]
    lib.states.restype=i
    return lib


def features(lib,raw,length,role,period):
    out=np.zeros((len(raw),10))
    lib.counts(raw.ctypes.data,length.ctypes.data,role.ctypes.data,len(length),period,out.ctypes.data)
    return out


def dynamic(lib,data,key,param):
    assert data.flags['C_CONTIGUOUS'] and LOOK.flags['C_CONTIGUOUS']
    out=np.empty((len(data),2))
    error=lib.states(data.ctypes.data,len(data),LOOK.ctypes.data,
                     ['age','hx','poly'].index(key),param,R[MID],RX[MID],out.ctypes.data)
    assert error==0
    return out


def verify(lib):
    rng=np.random.default_rng(476)
    x=np.zeros((3*1024,10))
    x[:,1]=np.arange(len(x))%1024
    x[:,9]=rng.uniform(-1,1,len(x))
    for key in ('hx','poly'):
        u=x[:,9].reshape(3,-1,1)*.3
        ref=flow(u,key,1.5)[0]
        got=dynamic(lib,x,key,.3).reshape(3,-1,2)
        np.testing.assert_allclose(got[:,1:,0],ref[:,:-1,0],atol=2e-12)
    raw=rng.integers(0,6,3600,dtype='u1')
    lens=np.array([1800,1800],dtype='i4')
    roles=np.array([0,3],dtype='i4')
    alt=raw.copy()
    alt[2560:]=(alt[2560:]+1)%6
    a=features(lib,raw,lens,roles,32768)[1800:]
    b=features(lib,alt,lens,roles,32768)[1800:]
    # Features through the first changed byte must depend only on the prefix.
    np.testing.assert_array_equal(a[:761,4:8],b[:761,4:8])
    np.testing.assert_array_equal(dynamic(lib,a,'hx',.3)[:761],dynamic(lib,b,'hx',.3)[:761])


class Task:
    def __init__(self,rows):
        self.rows=rows
        self.score=(rows[:,0]>0)&(rows[:,1]%1024>=63)
        self.can=self.score&(rows[:,5]>0)
        a=rows[self.can]
        self.z=np.c_[np.log2(a[:,5]/3),np.log2(a[:,6]),-np.log2(a[:,7]),np.log1p(a[:,4])]
        self.bpb=-np.log2(rows[:,3])
        self.gain=np.log(.06+.94*a[:,8]/a[:,3])

    def design(self,lib,key,param,stats=None):
        z=self.z
        if key in GRID:
            z=np.c_[z,dynamic(lib,self.rows,key,param)[self.can]]
        if stats is None:
            stats=(z.mean(0),np.maximum(z.std(0),1e-8))
        return np.c_[np.ones(len(z)),(z-stats[0])/stats[1]],stats

    def fit(self,lib,key,param):
        if key=='constant':
            # Every match shares the same trust probability.
            X,stats=np.ones((len(self.z),1)),None
        else:
            X,stats=self.design(lib,key,param)
        def obj(w):
            s=X@w
            d=s+self.gain
            reg=w.copy();reg[0]=0.
            cost=np.mean(np.logaddexp(0,s)-np.logaddexp(0,d))+.5e-4*(reg@reg)
            grad=X.T@(expit(s)-expit(d))/len(s)+1e-4*reg
            return cost,grad
        opt=minimize(obj,np.zeros(X.shape[1]),method='L-BFGS-B',jac=True,
                     options=dict(maxiter=64,gtol=1e-8))
        assert opt.success
        return opt.x,stats

    def test(self,lib,key,param,fit):
        if key=='count1':
            return -np.log2(self.rows[:,2])
        loss=self.bpb.copy()
        if key!='count6':
            w,stats=fit
            if key=='constant':
                s=w[0]
            else:
                s=self.design(lib,key,param,stats)[0]@w
            loss[self.can]-=(np.logaddexp(0,s+self.gain)-np.logaddexp(0,s))/np.log(2.)
        return loss


def save(out,name,rows):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)


def run(root,out,lib):
    verify(lib)
    raw,lens,roles,ids,meta=corpus(root)
    cut=np.r_[0,np.cumsum([lens[roles==i].sum() for i in range(4)])]
    calls=CLOCK()
    a=features(lib,raw,lens,roles,32768)
    counts_s=CLOCK()-calls
    for item in meta:
        sel=ids==item['crate']
        item['scored_bytes']=int(np.sum(sel&(a[:,0]>0)&(a[:,1]%1024>=63)))
    save(out,'partitions',meta)
    train=Task(a[cut[1]:cut[2]])
    val=Task(a[cut[2]:cut[3]])
    selected={}
    records=[]
    for key in ('count1','count6','constant','static','age','hx','poly'):
        options=[]
        for param in GRID.get(key,[0.]):
            begin=CLOCK()
            fit=train.fit(lib,key,param) if key not in ('count1','count6') else None
            score=val.test(lib,key,param,fit)[val.score].mean()
            dt=CLOCK()-begin
            records.append(dict(gate=key,param=param,val_bpb=score,fit_and_val_s=dt,
                                fitted_coefficients=len(fit[0]) if fit else 0))
            options.append((score,param,fit))
        score,param,fit=min(options,key=lambda item:item[0])
        selected[key]=(param,fit)
        print(key,score,param,flush=True)
    save(out,'validation',records)
    res=[];cases=[];diagnostics=[];full={}
    ix=ids[cut[3]:]
    first=a[cut[3]:,1]<1024
    for period,gate_reset in ((32768,32768),(32768,1024),(1024,1024)):
        tt=a[cut[3]:]
        if period==1024:
            tt=features(lib,raw,lens,roles,period)[cut[3]:]
            np.testing.assert_equal(tt[same,2:4],a[cut[3]:,2:4][same])
        elif gate_reset==1024:
            tt=tt.copy()
            tt[:,1]%=1024
        test=Task(tt)
        if gate_reset==32768:
            same=test.score
        else:
            np.testing.assert_equal(test.score,same)
        for key,(p,fit) in selected.items():
            t0=CLOCK()
            loss=test.test(lib,key,p,fit)
            elapsed=CLOCK()-t0
            if gate_reset==32768:
                full[key]=loss
            else:
                np.testing.assert_allclose(loss[first],full[key][first],atol=1e-12)
            for label,sub in [('no_match',a[cut[3]:,6]==0),('near',(a[cut[3]:,6]>0)&(a[cut[3]:,6]<1024)),('distant',a[cut[3]:,6]>=1024)]:
                valid=sub&test.score
                diagnostics.append(dict(reset=period,gate_reset=gate_reset,group=label,gate=key,
                                        n=valid.sum(),bpb=loss[valid].mean()))
            for lo,hi in [(0,32768),(0,1024),(1024,8192),(8192,32768)]:
                offset=a[cut[3]:,1]
                mask=(offset>=lo)&(offset<hi)&test.score
                res.append(dict(reset=period,gate_reset=gate_reset,gate=key,start=lo,end=hi,n=mask.sum(),
                                bpb=loss[mask].mean(),coverage=test.can[mask].mean(),
                                evaluation_s=elapsed,shared_feature_pass_s=counts_s))
            for crate in np.unique(ix):
                mask=test.score&(ix==crate)
                cases.append(dict(reset=period,gate_reset=gate_reset,gate=key,crate=crate,n=mask.sum(),
                                  bpb=loss[mask].mean(),coverage=test.can[mask].mean()))
        print('tested',period,flush=True)
    save(out,'results',res)
    save(out,'crates',cases)
    save(out,'distance',diagnostics)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--output',type=Path,default=HOME)
    args=ap.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as d:
        run(args.root,args.output,compile_lib(d))
