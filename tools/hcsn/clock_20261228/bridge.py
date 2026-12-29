"""Checked single-threaded CPU bridge for the two clock experiments, no remote access."""
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

import numpy as np

Q = 1 << 29
CAP = 1 << 20
MAX_STEPS = CAP//(16*8)
LO = np.array([-4.,-24.,-2.,-.125,-.125,-.125])


def check(value, label):
    if not value:
        raise ValueError(label)


def build(directory, name, other_frontend):
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    check(name in ('q29_jet','q29_stream','q27_tangent'), 'kernel')
    src = Path(__file__).resolve().with_name(name+'.hepta')
    payload = src.read_bytes()
    path = (Path(directory)/(name+'.so')).resolve()
    check(not path.exists(), 'build path already used')
    t = perf_counter_ns()
    core = assemble_program(payload)
    result = build_core(core, path, backend='native', kind='shared',
                        foreign_buffer_exports=((name,CAP),))
    elapsed = perf_counter_ns()-t
    check(result['ok'] and sha256(path.read_bytes()).hexdigest() == result['artifact_sha256']
          and result['core_sha256'] == core.sha256, 'native identity')
    second = subprocess.check_output([sys.executable,'-B','-I','-c',
        'import sys,pathlib;sys.path.insert(0,sys.argv[1]);'
        'from hepta.hia_agent_assembly import assemble_program;'
        'print(assemble_program(pathlib.Path(sys.argv[2]).read_bytes()).sha256)',
        str(Path(other_frontend).resolve()),str(src)],text=True, timeout=90).strip()
    check(second == core.sha256,'frontends disagree')
    saved = {k:result[k] for k in ('profile','target','core_sha256','object_sha256','artifact_sha256',
                    'implementation_sha256','artifact_bytes','machine_text_bytes','exports')}
    return path, dict(saved, second_core=second, source_sha256=sha256(payload).hexdigest(),
                      compile_ns=elapsed)


def pack(x, state, tangent):
    fields, words = (6,4) if tangent else (3,2)
    check(isinstance(x,np.ndarray) and x.ndim == 3 and x.shape[2] == fields
          and x.dtype in (np.float32,np.float64) and min(x.shape)>0, 'input')
    n, d = x.shape[:2]
    check(n*d <= MAX_STEPS, 'window bound')
    check(isinstance(state,np.ndarray) and state.shape==(d,words) and
          state.dtype in (np.float32,np.float64), 'carry')
    check(np.all((x >= LO[:fields]) & (x <= -LO[:fields])),'preactivation or perturbation')
    check(((state[:,:2]>=0) & (state[:,:2]<=1)).all() and (abs(state[:,2:])<=8).all(), 'state range')
    def words29(data):
        return np.rint(data.astype(np.float64)*Q).astype('<i8',order='C')
    return words29(x), words29(state)


class Clock:
    """Call only via window(). Directional states refer to a real model."""
    def __init__(self, directory, frontend, tangent):
        self.tangent = tangent
        self.name = 'q29_jet' if tangent else 'q29_stream'
        p, self.build = build(directory,self.name,frontend)
        self.lib = ct.CDLL(str(p))
        self._fn = getattr(self.lib,self.name)
        self._fn.argtypes = (ct.c_void_p,ct.c_uint64)*3
        self._fn.restype = ct.c_uint64
        self.calls = self.native_ns = 0

    def _prepare(self,x,initial):
        data, state = pack(x,initial,self.tangent)
        out = np.empty((*data.shape[:2],16 if self.tangent else 3), dtype='<i8')
        check(all(0 < a.nbytes <= CAP and a.flags.c_contiguous for a in (data,state,out)),'extent')
        return data,state,out

    def _invoke(self, buffers):
        data, state, out = buffers
        args = data.ctypes.data,data.nbytes,state.ctypes.data,state.nbytes,out.ctypes.data,out.nbytes
        t = perf_counter_ns()
        status = self._fn(*args)
        ns = perf_counter_ns()-t
        self.native_ns += ns
        self.calls += 1
        check(status == 0,'HIA status')
        check(np.array_equal(state,out[-1,:,:state.shape[1]]) and
              (out[...,:2] >= 0).all() and (out[...,:2]<=Q).all(),'HIA carry')
        if self.tangent:
            check(((out[...,2:4]>=-8*Q) & (out[...,2:4]<=8*Q)).all(),'HIA tangent')
        return out,ns

    def window(self,x,initial):
        return self._invoke(self._prepare(x,initial))[0]
