"""One C entry per batch or segment, still one checked HIA call per scalar."""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import ctypes as ct
import json
import os
import subprocess
import tempfile
from threading import Lock
import numpy as np

HERE = Path(__file__).resolve().parent
DRIVER = 'dfe45b30132f02e03eb5e77405b742fe581e1666169423af76f5ebbf838a8b02'
PRIOR = '03db097ed9461b307201661468c1cc4f834a5b0d9d6e18fed1dc56979e023fc8'
LIMIT = 1024
MAX_HITS = LIMIT*(LIMIT+1)
MAX_TICKS = MAX_HITS+2*LIMIT
MAX_ROWS = 64
MAX_TRACE = 1<<24
U = ct.c_uint64
GATE = ct.CFUNCTYPE(U,U,U)
MASS = ct.CFUNCTYPE(U,U,U,U)
READ = np.ctypeslib.ndpointer(dtype=np.uint64,ndim=1,flags=('C_CONTIGUOUS','ALIGNED'))
WRITE = np.ctypeslib.ndpointer(dtype=np.uint64,ndim=1,flags=('C_CONTIGUOUS','ALIGNED','WRITEABLE'))
NATIVE = Lock()


def require(ok,label):
    if not ok:
        raise ValueError(label)


def word(x,top=(1<<64)-1):
    require(type(x) is int and 0<=x<=top,'integer range')
    return x


class DispatchError(RuntimeError):
    def __init__(self,code,counts):
        self.code,self.calls = int(code),tuple(map(int,counts))
        super().__init__('rejected C batch '+str(code))


def checked_load():
    root = HERE.parent/'hia_loop'
    raw = (root/'MANIFEST.json').read_bytes()
    require(sha256(raw).hexdigest()==PRIOR,'scalar manifest')
    for file,pin in json.loads(raw)['hashes'].items():
        if file.endswith('.py'):
            require(sha256((root/file).read_bytes()).hexdigest()==pin,'scalar implementation drift')
    from hia_loop import native_loop
    require(Path(native_loop.__file__).resolve()==root/'native_loop.py','wrong origin')
    # This checks platform, wrappers, receipt, Core and ELF before loading operators.
    operators = native_loop.load()
    require(operators._gate.__name__=='gate_q48' and operators._mass.__name__=='mass_q24','symbols')
    require(operators._gate.argtypes==[U,U] and operators._mass.argtypes==[U,U,U] and
            operators._gate.restype is U and operators._mass.restype is U,'ABI')
    return operators


def compile_driver():
    source = (HERE/'dispatch.c').read_bytes()
    require(sha256(source).hexdigest()==DRIVER,'dispatch source drift')
    with tempfile.TemporaryDirectory(dir=HERE,prefix='build-') as tmp:
        # Compile only the exact admitted bytes inside the private build directory.
        src,so = Path(tmp)/'dispatch.c',Path(tmp)/'dispatch.so'
        src.write_bytes(source)
        subprocess.run(['cc','-O3','-fPIC','-shared','-Wall','-Wextra','-Werror',
                        '-std=c11',str(src),'-o',str(so)],cwd=tmp,check=True,
                       env=dict(os.environ,TMPDIR=tmp,TMP=tmp,TEMP=tmp))
        lib = ct.CDLL(str(so))
        lib.hia_batch.argtypes = [GATE,MASS,U,READ,U,READ,U,WRITE,U,WRITE,WRITE,U,WRITE]
        lib.hia_batch.restype = ct.c_int
        lib.hia_probe.argtypes = [GATE,MASS,U,U,U,U,WRITE]
        lib.hia_probe.restype = ct.c_int
        return lib


def prepare(n,hits):
    from loop_field.network import tape
    # Validate every integer in the public schema before converting to unsigned.
    control = tape(n,hits).astype(np.uint64)
    control.flags.writeable = False
    return control


def state0(n):
    s = np.zeros(3*(n+1)+2,dtype=np.uint64)
    s[0],s[-2] = 1,n
    return s


@dataclass(frozen=True)
class Run:
    pulses: np.ndarray
    final: np.ndarray
    trace: object

    def ids(self):
        return tuple(int(i)-1 for i in self.pulses[::-1] if i)


class Batch:
    """The driver supplies no external function-pointer API."""
    def __init__(self):
        self._owner = checked_load()
        self._lib = compile_driver()
        # Keep the owner alive. Cast the loaded symbols, never a Python callback.
        self._g = ct.cast(self._owner._gate,GATE)
        self._m = ct.cast(self._owner._mass,MASS)
        self.successes = self.gates = self.masses = 0

    def _probe(self,kind,x,y,acc=0):
        out = np.zeros(2,dtype=np.uint64)
        with NATIVE:
            code = self._lib.hia_probe(self._g,self._m,word(kind,1),word(x),word(y),word(acc),out)
        return int(code),int(out[0]),int(out[1])

    def _dispatch(self,parts,*,collect=False,budget=None):
        require(type(collect) is bool,'trace flag')
        require(1<=len(parts)<=MAX_ROWS,'row capacity')
        if budget is None:
            budget = (1<<64)-1
        desc,controls,states = [],[],[]
        ticks = trace_size = addresses = 0
        for n,m,first,ready,events,state in parts:
            word(n,LIMIT)
            word(m,MAX_HITS)
            word(first,MAX_TICKS)
            word(ready,LIMIT)
            require(type(events) is np.ndarray and events.dtype==np.uint64 and events.ndim==2
                    and events.shape[1]==6,'control type')
            require(type(state) is np.ndarray and state.dtype==np.uint64
                    and state.shape==(3*(n+1)+2,),'state type')
            length = len(events)
            ticks += length
            addresses += (n+1)*length
            trace_size += length*state.size
            desc.extend((n,m,first,length,ready))
            controls.append(events.reshape(-1))
            states.append(state)
        require(ticks<=MAX_TICKS and (not collect or trace_size<=MAX_TRACE),'batch capacity')
        description = np.array(desc,dtype=np.uint64)
        tape = np.concatenate(controls)
        # A private trial state prevents publication after any rejected instruction.
        trial = np.concatenate(states)
        pulses = np.empty(ticks,dtype=np.uint64)
        trace = np.empty(trace_size if collect else 0,dtype=np.uint64)
        counts = np.zeros(2,dtype=np.uint64)
        with NATIVE:
            status = self._lib.hia_batch(self._g,self._m,len(parts),description,ticks,tape,
                    trial.size,trial,trace.size,trace,pulses,word(budget),counts)
            if status:
                raise DispatchError(status,counts)
            require(counts.tolist()==[9*addresses+5*ticks,11*addresses+8*ticks],'lost scalar calls')
            self.successes += 1
            self.gates += int(counts[0])
            self.masses += int(counts[1])
        runs = []
        p = q = r = 0
        for n,m,first,ready,events,state in parts:
            t,u = len(events),len(state)
            history = trace[r:r+t*u].reshape(t,u) if collect else None
            runs.append(Run(pulses[p:p+t],trial[q:q+u],history))
            p += t
            q += u
            r += t*u
        return runs

    def run(self,rows,*,collect=False,budget=None):
        require(1<=len(rows)<=MAX_ROWS,'row capacity')
        parts = []
        total = words = 0
        for n,hits in rows:
            word(n,LIMIT)
            length = 2*n+word(len(hits),MAX_HITS)
            total += length
            words += length*(3*(n+1)+2)
            require(total<=MAX_TICKS and (not collect or words<=MAX_TRACE),'batch capacity')
            parts.append((n,len(hits),0,0,prepare(n,hits),state0(n)))
        return self._dispatch(parts,collect=collect,budget=budget)

    def decode(self,rows):
        return [[h[i] for i in run.ids()] for (n,h),run in zip(rows,self.run(rows),strict=True)]

    def clock(self,n,hits):
        return Clock(self,n,hits)


class Clock:
    """One episode. The input plan is fixed before the first tick."""
    def __init__(self,engine,n,hits):
        self._control = prepare(n,hits)
        self._n,self._m,self._engine = n,len(hits),engine
        self._state = state0(n)
        self._past = []
        self._at = 0
        self._lock = Lock()

    @property
    def total(self):
        return len(self._control)

    def snapshot(self):
        with self._lock:
            return self._at,tuple(self._state.tolist()),tuple(self._past)

    def push(self,start,stop,*,events=None,collect=False,budget=None):
        with self._lock:
            word(start,self.total)
            word(stop,self.total)
            require(start==self._at and start<stop,'gap, duplicate or stale interval')
            segment = self._control[start:stop]
            if events is not None:
                require(type(events) is np.ndarray and events.dtype==np.uint64 and
                        events.shape==segment.shape and np.array_equal(events,segment),'wrong segment')
            ready = 0 if start==0 else (self._n if start>=self._n+self._m
                                        else int(self._control[start-1,1]))
            result, = self._engine._dispatch([(self._n,self._m,start,ready,segment,self._state)],
                                            collect=collect,budget=budget)
            state = result.final.copy()
            extra = result.pulses.tolist()
            self._past.extend(extra)
            self._state,self._at = state,stop
            return result

    def ids(self):
        with self._lock:
            require(self._at==self.total,'unfinished episode')
            return tuple(i-1 for i in reversed(self._past) if i)
