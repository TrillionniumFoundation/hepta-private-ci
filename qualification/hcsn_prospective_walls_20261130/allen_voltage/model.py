"""Human sweep input preparation, exact discrete adjoint wrapper, and fixed stimulus controls."""
import ctypes
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import lfilter

ROOT = Path(__file__).resolve().parent
ARMS = ('full', 'off_put', 'generic')
TAUS = np.array([5., 10., 20., 40., 80., 160., 320.])


def sha(p):
    with p.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').hexdigest()


@dataclass
class Dataset:
    edges: np.ndarray
    current: np.ndarray
    response: np.ndarray
    spikes: np.ndarray
    mask: np.ndarray
    weights: np.ndarray
    baseline: list
    sweeps: list


def read_data(which):
    role = 'external' if which == 'external' else 'development'
    catalog = json.loads((ROOT/f'{role}-sources.json').read_text())['records']
    current, response, spikes, mask, sweeps, baseline = [], [], [], [], [], []
    for row in catalog:
        if row['status'] != 'ok' or row['split'] != which:
            continue
        f=ROOT/'working'/role/f"{row['donor']}-{row['specimen']}.npz"
        if sha(f) != row['data_sha256']:
            raise ValueError('voltage source changed')
        with np.load(f, allow_pickle=False) as z:
            for i,s in enumerate(row['sweeps']):
                v=z[f'v{i}'].astype(float); waveform=z[f'i{i}'].astype(float)/100.
                n=z[f'n{i}'].astype(np.int32); rest=float(np.median(v[:10]))
                near=np.convolve(n>0,np.ones(5,dtype=int),mode='same')>0
                valid=~near; valid[:10]=False
                current.append(waveform); response.append(v-rest); spikes.append(n);mask.append(valid)
                sweeps.append((row['donor'],row['specimen'],s['sweep'],s['stimulus']));baseline.append(rest)
    gids=np.repeat([r[0] for r in sweeps],[len(v) for v in mask]);ids,inv=np.unique(gids,return_inverse=True)
    eligible=np.concatenate(mask)
    n_valid=np.bincount(inv,weights=eligible,minlength=len(ids))
    weights=eligible.astype(float)/n_valid[inv]/len(ids)
    return Dataset(np.asarray([0,*np.cumsum([len(x) for x in mask])],np.int32),np.concatenate(current),np.concatenate(response),np.concatenate(spikes),eligible,weights,baseline,sweeps)


def compile_native():
    build=ROOT/'working';build.mkdir(exist_ok=True)
    lib=build/'libvoltage.so'
    if not lib.exists() or lib.stat().st_mtime < (ROOT/'voltage.cpp').stat().st_mtime:
        subprocess.run(['c++','-O3','-std=c++17','-fPIC','-shared',str(ROOT/'voltage.cpp'),'-o',str(lib)],check=True)
    return lib


class Native:
    def __init__(self):
        function=ctypes.CDLL(str(compile_native())).run_voltage
        integer=ctypes.c_int; double=ctypes.c_double
        arr_int=np.ctypeslib.ndpointer(np.int32,ndim=1,flags='C_CONTIGUOUS')
        arr=np.ctypeslib.ndpointer(np.float64,ndim=1,flags='C_CONTIGUOUS')
        function.argtypes=[integer,integer,integer,arr_int,arr,arr,arr,integer,arr,arr,double,arr,integer,arr,arr,arr]
        function.restype=double
        self.fn=function
        manifest=json.loads((ROOT/'prices.json').read_text())
        if sha(ROOT/'prices.npz')!=manifest['table_sha256']:
            raise ValueError('pricing table changed')
        with np.load(ROOT/'prices.npz') as table:
            self.e=table['equity'];self.s=table['slope'];self.gamma=float(table['gamma'])

    def compute(self,d,arm,params,substeps=2,gradient=False):
        y=np.empty_like(d.response);u=np.empty_like(y);dp=np.zeros(7)
        value=self.fn(ARMS.index(arm),substeps,len(d.edges)-1,d.edges,d.current,d.response,d.weights,len(self.e),self.e,self.s,self.gamma,
                      np.ascontiguousarray(params,dtype=float),int(gradient),dp,y,u)
        if not np.isfinite(value) or not np.isfinite(dp).all():
            raise ArithmeticError('non-finite voltage forward or reverse')
        return value,dp,y,u


def filter_design(d,taus):
    out=np.empty((len(d.current),len(taus)))
    for col,tau in enumerate(taus):
        pole=np.exp(-5/tau)
        for a,b in zip(d.edges[:-1],d.edges[1:]):
            out[a:b,col]=lfilter([1-pole],[1,-pole],d.current[a:b])
    return out
