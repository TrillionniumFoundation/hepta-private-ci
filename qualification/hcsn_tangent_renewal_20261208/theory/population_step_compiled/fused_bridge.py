"""POSIX full-step bridge; private modules and unchanged public cache fields."""
import ctypes
import hashlib
import importlib.util
import json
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
AUDIO=QUALIFICATION/'audio_population'
CACHE_FIELDS=(
    'boundary_old','boundary_new','mobility_old','mobility_new','flux_old','exit_old','drive',
    'boundary_mid','boundary_velocity','gap_mid','diffusivity','velocity_faces','peclet',
    'bp','bm','dbp','dbm','rate_right','rate_left','exit_rate','source',
    'source_boundary_derivative','lower','diagonal','upper','emitted')
FACE_FIELDS={'velocity_faces','peclet','bp','bm','dbp','dbm','rate_right','rate_left','lower','upper'}
CELL_FIELDS={'source','source_boundary_derivative','diagonal'}
PARAM_FIELDS=('diffusion','controller_time','baseline','weights','boundary_weights')
STATE_FIELDS=('active','refractory','coordinate')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_frozen_sources():
    protocol=json.loads((HERE/'PROTOCOL.json').read_text())
    for relative,key in (('audio_population/SOURCE_MANIFEST.json','stage_one_source_manifest'),
                         ('audio_population/stage2_compiled/SOURCE_MANIFEST.json','stage_two_source_manifest')):
        if sha(QUALIFICATION/relative)!=protocol['reference'][key]:raise ValueError('Frozen manifest changed: '+relative)
    first=json.loads((AUDIO/'SOURCE_MANIFEST.json').read_text())
    second=json.loads((AUDIO/'stage2_compiled/SOURCE_MANIFEST.json').read_text())
    for roles in (first['source_sha256'],second['legacy_source_sha256'],second['extra_source_sha256']):
        for name,expected in roles.items():
            if sha(QUALIFICATION/name)!=expected:raise ValueError('Frozen scientific role changed: '+name)


def compile_library(output):
    output=Path(output)
    if output.exists():raise FileExistsError('Fresh native build destination required.')
    if output.resolve().is_relative_to(QUALIFICATION.resolve()):raise ValueError('Native binary must be outside the source tree.')
    compiler=shutil.which('cc')
    if compiler is None:raise RuntimeError('An existing cc is required; no installation.')
    output.parent.mkdir(parents=True,exist_ok=True)
    flags=['-O3','-std=c11','-fPIC','-shared','-fno-fast-math','-ffp-contract=off']
    command=[compiler,*flags,str(HERE/'step_kernels.c'),'-lm','-o',str(output)]
    completed=None;version=None;failure=None;phase='compile'
    compile_stdout='';compile_stderr='';version_stdout='';version_stderr=''
    version_cpu=0.0;version_wall=0.0;version_child_cpu=0.0
    before=resource.getrusage(resource.RUSAGE_CHILDREN);cpu=time.process_time();wall=time.perf_counter()
    try:
        try:
            completed=subprocess.run(command,capture_output=True,text=True,check=False,timeout=60)
            compile_stdout=completed.stdout;compile_stderr=completed.stderr
        finally:
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            compile_wall=time.perf_counter()-wall;compile_cpu=time.process_time()-cpu
        phase='compiler_version';version_cpu_start=time.process_time();version_wall_start=time.perf_counter()
        try:
            version=subprocess.run([compiler,'--version'],capture_output=True,text=True,check=True,timeout=15)
            version_stdout=version.stdout;version_stderr=version.stderr
            compiler_version=version.stdout.splitlines()[0]
        finally:
            final=resource.getrusage(resource.RUSAGE_CHILDREN)
            version_cpu=time.process_time()-version_cpu_start;version_wall=time.perf_counter()-version_wall_start
            version_child_cpu=final.ru_utime+final.ru_stime-after.ru_utime-after.ru_stime
        phase='compile_exit'
        if completed.returncode:raise RuntimeError('Full-step C compilation failed; build receipt retained.')
        phase='native_output'
        library_sha256=sha(output);library_bytes=output.stat().st_size
        phase='complete'
    except BaseException as exc:
        failure=exc
        if phase=='compile':
            compile_stdout=getattr(exc,'stdout',None) or compile_stdout
            compile_stderr=getattr(exc,'stderr',None) or compile_stderr
        elif phase=='compiler_version':
            version_stdout=getattr(exc,'stdout',None) or version_stdout
            version_stderr=getattr(exc,'stderr',None) or version_stderr
        raise
    finally:
        try:
            record={'compiler':Path(compiler).name,
                'compiler_version':version.stdout.splitlines()[0] if version is not None and version.stdout else None,
                'flags':flags,'link_libraries':['m'],
                'returncode':completed.returncode if completed is not None else None,
                'compiler_version_returncode':version.returncode if version is not None else
                    getattr(failure,'returncode',None) if phase=='compiler_version' else None,
                'success':failure is None,'failure_phase':phase if failure is not None else None,
                'exception_type':type(failure).__name__ if failure is not None else None,
                'timeout_seconds':getattr(failure,'timeout',None),
                'parent_compile_cpu':compile_cpu,'compile_wall':compile_wall,
                'compiler_child_cpu':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                'parent_compiler_version_cpu':version_cpu,'compiler_version_wall':version_wall,
                'compiler_version_child_cpu':version_child_cpu,
                'source_sha256':{'step_kernels.c':sha(HERE/'step_kernels.c'),
                    '../population_acceleration/kernels.c':sha(HERE.parent/'population_acceleration/kernels.c')},
                'native_output_present':output.is_file(),'stream_sha256':{}}
            for name,value in (('compiler_stdout.txt',compile_stdout),('compiler_stderr.txt',compile_stderr),
                               ('compiler_version_stdout.txt',version_stdout),('compiler_version_stderr.txt',version_stderr)):
                captured=value if isinstance(value,bytes) else (value or '').encode('utf-8')
                (output.parent/name).write_bytes(captured)
                record['stream_sha256'][name]=hashlib.sha256(captured).hexdigest()
            if output.is_file():
                record['native_output_sha256']=sha(output);record['native_output_bytes']=output.stat().st_size
            if failure is None:record.update(library_sha256=library_sha256,library_bytes=library_bytes)
            (output.parent/'COMPILATION.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
        except BaseException as receipt_error:
            if failure is None:raise
            failure.add_note('Compiler evidence write also failed: '+type(receipt_error).__name__)
    return record


def isolated_module(name,path):
    if name in sys.modules:raise ValueError('Private native experiment namespace is already in use.')
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module)
    return module


class FusedKernels:
    def __init__(self,path,batch_module):
        self.batch=batch_module;self.library=ctypes.CDLL(str(Path(path).resolve()))
        self.pointer=ctypes.POINTER(ctypes.c_double);table=ctypes.POINTER(self.pointer)
        self.library.hcsn_step_cache_count.restype=ctypes.c_size_t
        if self.library.hcsn_step_cache_count()!=len(CACHE_FIELDS):raise RuntimeError('Native cache ABI length differs.')
        self.library.hcsn_population_step.argtypes=([ctypes.c_size_t]*4+[ctypes.c_double]*6+
            [table,table,self.pointer,table,table])
        self.library.hcsn_population_step.restype=ctypes.c_int
        self.library.hcsn_population_vjp.argtypes=([ctypes.c_size_t]*4+[ctypes.c_double]*2+
            [table]*5+[self.pointer]+[table]*2+[self.pointer])
        self.library.hcsn_population_vjp.restype=ctypes.c_int

    def pointer_to(self,array):return array.ctypes.data_as(self.pointer)

    def table(self,arrays):return (self.pointer*len(arrays))(*(self.pointer_to(a) for a in arrays))

    def array(self,value,shape):
        array=np.asarray(value)
        if array.dtype!=np.float64 or array.shape!=shape:
            raise ValueError('Native interface requires float64 and exact admitted shapes.')
        return np.require(array,requirements=['C','A'])

    def state_arrays(self,state,batch,units,cells,ages):
        shapes=((batch,units,cells),(batch,units,ages),(batch,units))
        return [self.array(getattr(state,key),shape) for key,shape in zip(STATE_FIELDS,shapes)]

    def parameter_arrays(self,p):
        shapes=((p.units,),)*3+((p.units,p.units),)*2
        return [self.array(getattr(p,key),shape) for key,shape in zip(PARAM_FIELDS,shapes)]

    def cache_shapes(self,batch,units,cells):
        return [(batch,units,cells-1) if name in FACE_FIELDS else
                (batch,units,cells) if name in CELL_FIELDS else (batch,units)
                for name in CACHE_FIELDS]

    def step(self,state,p,grid,forcing):
        grid.validate();p.validate();forcing=np.asarray(forcing,dtype=float)
        batch=self.batch._check(state,p,grid,forcing);units=p.units;cells=grid.cells;ages=grid.delay_steps
        old=self.state_arrays(state,batch,units,cells,ages);parameters=self.parameter_arrays(p)
        forcing=self.array(forcing,(batch,units))
        new=[np.empty(a.shape,dtype=float) for a in old]
        shapes=self.cache_shapes(batch,units,cells)
        storage=np.empty(sum(int(np.prod(shape)) for shape in shapes),dtype=float)
        values=[];offset=0
        for shape in shapes:
            count=int(np.prod(shape));values.append(storage[offset:offset+count].reshape(shape));offset+=count
        code=self.library.hcsn_population_step(batch,units,cells,ages,
            grid.dt,grid.upper,grid.reset,grid.lower_guard,grid.upper_guard,grid.source_width_cells,
            self.table(parameters),self.table(old),self.pointer_to(forcing),self.table(new),self.table(values))
        if code:raise ArithmeticError('Native full step rejected guard/rates/pivot/positive arithmetic, code '+str(code))
        next_state=self.batch.BatchState(*new)
        cache=self.batch.StepCache(state,next_state,forcing,*values)
        return next_state,values[-1],cache

    def step_vjp(self,cache,p,grid,state_cotangent,emitted_cotangent=None):
        grid.validate();p.validate()
        batch,units=cache.old.coordinate.shape;cells=grid.cells;ages=grid.delay_steps
        if p.units!=units:raise ValueError('Reverse parameter units must match the retained cache.')
        old=self.state_arrays(cache.old,batch,units,cells,ages)
        new=self.state_arrays(cache.new,batch,units,cells,ages)
        bars=self.state_arrays(state_cotangent,batch,units,cells,ages)
        parameters=self.parameter_arrays(p)
        values=[self.array(getattr(cache,name),shape) for name,shape in
                zip(CACHE_FIELDS,self.cache_shapes(batch,units,cells))]
        emitted=(np.zeros((batch,units)) if emitted_cotangent is None
                 else self.array(emitted_cotangent,(batch,units)))
        if not all(np.isfinite(a).all() for a in [*bars,emitted]):raise ValueError('Finite cotangents are required.')
        old_bar=[np.empty(a.shape,dtype=float) for a in old]
        parameter_bar=[np.empty(a.shape,dtype=float) for a in parameters]
        forcing_bar=np.empty((batch,units))
        code=self.library.hcsn_population_vjp(batch,units,cells,ages,grid.dt,grid.upper,
            self.table(parameters),self.table(old),self.table(new),self.table(values),self.table(bars),
            self.pointer_to(emitted),self.table(old_bar),self.table(parameter_bar),self.pointer_to(forcing_bar))
        if code:raise ArithmeticError('Native full reverse rejected positive-pivot arithmetic, code '+str(code))
        return self.batch.BatchState(*old_bar),self.batch.ParameterTangent(*parameter_bar),forcing_bar


def candidate_modules(path):
    verify_frozen_sources()
    sys.path.insert(0,str(REFERENCE));sys.path.insert(0,str(AUDIO))
    batch=isolated_module('hcsn_full_step_candidate_batch',REFERENCE/'batched_finite_volume.py')
    kernels=FusedKernels(path,batch);batch.step=kernels.step;batch.step_vjp=kernels.step_vjp
    audio=isolated_module('hcsn_full_step_candidate_audio',AUDIO/'population_audio.py');audio.batch_fv=batch
    return kernels,batch,audio
