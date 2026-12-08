"""Explicit compiler bridge and isolated imports of the frozen reference.

Only an independently loaded module instance is substituted. No reference
source file or already imported reference module is mutated.
"""
import ctypes
import hashlib
import importlib.util
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

import numpy as np


HERE=Path(__file__).resolve().parent
QUALIFICATION=HERE.parents[1]
REFERENCE=HERE.parent/'population_operator'
SOURCE_IDENTITIES={
    'theory/population_operator/finite_volume.py':'d65f515fa9f2f994d2c2305212ffbe8d6b4df367afa23e0b766bcbee78846fb1',
    'theory/population_operator/batched_finite_volume.py':'b80acedd1d649a44ba74dce08a966e3c91826a3119fb8764d19a26933e32cb9a',
    'audio_population/population_audio.py':'c7a3e00f76df22bba800853a2be94a7740520a2c172dadf2ae2a125fceac2834',
    'theory/dual_channel_closed_form/analytic_channels.py':'bffb49cad6329eb55350460af80d66f85b8f7e8bc8875b033312e96315960f2d'}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_reference():
    for name,expected in SOURCE_IDENTITIES.items():
        if sha(QUALIFICATION/name)!=expected:raise ValueError('Frozen reference content changed: '+name)


def compile_library(output):
    output=Path(output)
    if output.exists():raise FileExistsError('Use a fresh build destination to retain compilation cost.')
    if output.resolve().is_relative_to(QUALIFICATION.resolve()):raise ValueError('Build native binaries outside the Git-backed source tree.')
    compiler=shutil.which('cc')
    if compiler is None:raise RuntimeError('An existing C compiler is required; no compiler installation is attempted.')
    output.parent.mkdir(parents=True,exist_ok=True)
    command=[compiler,'-O3','-std=c11','-fPIC','-shared','-fno-fast-math','-ffp-contract=off',
             str(HERE/'kernels.c'),'-lm','-o',str(output)]
    before=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=time.process_time();wall=time.perf_counter()
    completed=subprocess.run(command,capture_output=True,text=True,check=False)
    elapsed_wall=time.perf_counter()-wall;elapsed_cpu=time.process_time()-cpu
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={'compiler':Path(compiler).name,'flags':command[1:7],
        'compiler_child_cpu':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        'parent_cpu':elapsed_cpu,'wall':elapsed_wall,'returncode':completed.returncode,
        'source_sha256':sha(HERE/'kernels.c')}
    if completed.returncode:raise RuntimeError('C compilation failed with exit '+str(completed.returncode))
    receipt['library_sha256']=sha(output);receipt['library_bytes']=output.stat().st_size
    return receipt


class Kernels:
    def __init__(self,path):
        self.library=ctypes.CDLL(str(Path(path).resolve()));pointer=ctypes.POINTER(ctypes.c_double)
        self.pointer=pointer
        self.library.hcsn_bernoulli.argtypes=[ctypes.c_size_t,pointer,pointer,pointer]
        self.library.hcsn_bernoulli.restype=ctypes.c_int
        self.library.hcsn_reset.argtypes=[ctypes.c_size_t,ctypes.c_size_t,ctypes.c_double,ctypes.c_double,
                                         ctypes.c_double,pointer,pointer,pointer]
        self.library.hcsn_reset.restype=ctypes.c_int
        self.library.hcsn_thomas.argtypes=[ctypes.c_size_t,ctypes.c_size_t,ctypes.c_int,
                                          pointer,pointer,pointer,pointer,pointer]
        self.library.hcsn_thomas.restype=ctypes.c_int

    def ptr(self,array):return array.ctypes.data_as(self.pointer)

    def bernoulli(self,z):
        original=np.asarray(z,dtype=np.float64);z=np.ascontiguousarray(original)
        value=np.empty_like(z);derivative=np.empty_like(z)
        code=self.library.hcsn_bernoulli(z.size,self.ptr(z),self.ptr(value),self.ptr(derivative))
        if code:raise ArithmeticError('Bernoulli rates left the finite nonnegative arithmetic domain, code '+str(code))
        return value.reshape(original.shape),derivative.reshape(original.shape)

    def reset(self,boundary,grid):
        boundary=np.ascontiguousarray(boundary,dtype=np.float64)
        if boundary.ndim!=1:raise ValueError('The frozen reset helper accepts a flat population axis.')
        source=np.empty((len(boundary),grid.cells));source_b=np.empty_like(source)
        self.library.hcsn_reset(len(boundary),grid.cells,grid.upper,grid.reset,
                               grid.source_width_cells,self.ptr(boundary),self.ptr(source),self.ptr(source_b))
        return source,source_b

    def solve(self,lower,diagonal,upper,rhs,transpose=False):
        lower,diagonal,upper,rhs=[np.ascontiguousarray(x,dtype=np.float64) for x in (lower,diagonal,upper,rhs)]
        cells=diagonal.shape[-1]
        if cells<2 or rhs.shape!=diagonal.shape or lower.shape!=(*diagonal.shape[:-1],cells-1) or upper.shape!=lower.shape:
            raise ValueError('Tridiagonal shapes are inconsistent with the frozen grid contract.')
        result=np.empty_like(rhs);rows=diagonal.size//cells
        code=self.library.hcsn_thomas(rows,cells,int(transpose),self.ptr(lower),self.ptr(diagonal),
                                      self.ptr(upper),self.ptr(rhs),self.ptr(result))
        if code:raise ArithmeticError('Tridiagonal solve left the positive-pivot arithmetic domain, code '+str(code))
        return result


def isolated_module(name,path):
    if name in sys.modules:raise ValueError('Candidate import namespace is already occupied.')
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def candidate_modules(kernels):
    verify_reference()
    sys.path.insert(0,str(REFERENCE));sys.path.insert(0,str(QUALIFICATION/'audio_population'))
    batch=isolated_module('hcsn_compiled_candidate_batch',REFERENCE/'batched_finite_volume.py')
    batch.bernoulli_with_derivative=kernels.bernoulli
    batch.reset_source=kernels.reset
    batch.tridiagonal_solve=kernels.solve
    audio=isolated_module('hcsn_compiled_candidate_audio',QUALIFICATION/'audio_population/population_audio.py')
    audio.batch_fv=batch
    return batch,audio
