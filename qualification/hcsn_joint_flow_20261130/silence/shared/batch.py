"""Shared-parameter reverse pass, using all real streams from the parent study."""
import ctypes as ct
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from model import DEFAULT,INT,Runner,Observer,initial,kernels
from study import bar,stream
REAL=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')


class Shared:
    def __init__(self,path):
        self.lib=ct.CDLL(str(path))
        self.lib.pack_batch.argtypes=[INT,INT,ct.c_int,INT,INT,INT]
        end=[ct.c_int,ct.c_int,REAL,REAL,REAL,REAL,REAL,REAL]
        self.lib.dense_batch.argtypes=[INT,INT]+end
        self.lib.shared_batch.argtypes=[INT,INT,INT]+end+[INT]

    def pack(self,seq,ends):
        keys=np.empty_like(seq);lengths=np.empty_like(seq);runends=np.empty_like(ends)
        k=self.lib.pack_batch(seq,ends,len(ends),keys,lengths,runends)
        if k<0:raise ValueError("Bad stream boundaries")
        return keys[:k],lengths[:k],runends

    def apply(self,seq,ends,mats,dm,init,bars,mode,known):
        groups=len(ends)
        out=np.empty((groups,16));gx=np.empty_like(out);gm=np.empty_like(mats)
        levels=np.zeros(3,dtype=np.int32)
        common=(groups,16,mats,init,bars,out,gx,gm)
        if mode=='dense':
            status=self.lib.dense_batch(seq,ends,*common)
        else:
            packed=known if mode=='prepacked' else self.pack(seq,ends)
            status=self.lib.shared_batch(*packed,*common,levels)
        if status:raise ValueError("Invalid native stream or workspace allocation failure")
        return out,gx,np.einsum('sab,spab->p',gm,dm),levels


def study(runner,name,seqs,geom):
    seq=np.concatenate(seqs)
    ends=np.cumsum([len(s) for s in seqs],dtype=np.int32)
    init=initial(geom)
    bars=np.ascontiguousarray([bar(len(s)) for s in seqs])
    m,dm=kernels(geom,DEFAULT)
    fixed=runner.pack(seq,ends)
    dense=runner.apply(seq,ends,m,dm,init,bars,'dense',fixed)
    jump=runner.apply(seq,ends,m,dm,init,bars,'jump',fixed)
    err=dict(state=float(abs(jump[0][:,:13]-dense[0][:,:13]).max()),
             cumulative_reward=float(abs(jump[0][:,13:]-dense[0][:,13:]).max()),
             initial_vjp=float(abs(jump[1]-dense[1]).max()),
             total_parameter_vjp=float(abs(jump[2]-dense[2]).max()))
    arms=[('dense',False),('jump',False),('prepacked',False),('dense',True),('jump',True)]
    timing={mode+('_rebuild' if build else ''):[] for mode,build in arms}
    for i in range(10):
        for mode,build in (arms if i%2==0 else reversed(arms)):
            t=time.perf_counter_ns()
            vals=kernels(geom,DEFAULT) if build else (m,dm)
            runner.apply(seq,ends,*vals,init,bars,mode,fixed)
            ms=(time.perf_counter_ns()-t)*1e-6
            if i: timing[mode+('_rebuild' if build else '')].append(ms)
    med={k:float(np.median(v)) for k,v in timing.items()}
    required_per_group=np.zeros(3,dtype=int)
    start=0
    for end in fixed[2]:
        for s in range(3):
            n=fixed[1][start:end][fixed[0][start:end]==s]
            if len(n): required_per_group[s]+=int(max(n)).bit_length()-1
        start=end
    return dict(name=name,streams=len(ends),ticks=len(seq),runs=len(fixed[0]),
                errors=err,qualified=bool(err['cumulative_reward']<1e-6
                    and max(err[k] for k in ('state','initial_vjp','total_parameter_vjp'))<1e-7),
                shared_squares=(jump[-1]-1).tolist(),separate_squares=required_per_group.tolist(),
                medians_ms=med,raw_ms=timing,ratio=med['dense']/med['jump'],
                rebuild_ratio=med['dense_rebuild']/med['jump_rebuild'])


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp,threadpool_limits(limits=1):
        lib=Path(temp)/'batch.so'
        subprocess.run(['cc','-O3','-std=c11','-fPIC','-shared',str(HERE/'batch.c'),'-o',str(lib)],check=True)
        runner=Shared(lib);geom=Observer()
        with np.load(HERE.parent/'inputs.npz') as inp:
            groups={p:[np.repeat(*inp[k]).astype(np.int32) for k in inp.files if k.startswith(p)]
                    for p in ['uea','allen']}
        groups['short_alternating']=[stream(99,1) for _ in range(40)]
        groups['short_dwell_16']=[stream(99,16) for _ in range(40)]
        out=[study(runner,key,seqs,geom) for key,seqs in groups.items()]
        assert all(r['qualified'] for r in out)
        print(json.dumps(out,indent=2))
