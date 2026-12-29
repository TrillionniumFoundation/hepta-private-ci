"""Actual HIA gate/MEM ctypes transport with request/return journals."""
import ctypes
import hashlib
import importlib.util
from pathlib import Path
from codec import HERE, REQUEST, RETURN

spec=importlib.util.spec_from_file_location('qualified_native_memory_runtime',
    HERE.parent/'native_memory_hold_20261228/runtime.py')
memory_runtime=importlib.util.module_from_spec(spec)
spec.loader.exec_module(memory_runtime)
NativeMemory=memory_runtime.NativeMemory


class NativeGate:
    def __init__(self,path,expected_sha256,journal_dir):
        self.path=Path(path).resolve()
        if hashlib.sha256(self.path.read_bytes()).hexdigest()!=expected_sha256:
            raise ValueError('gate artifact differs from the recorded build')
        self.library=ctypes.CDLL(str(self.path))
        self.function=getattr(self.library,'hmem_learned_gate_q24')
        self.function.argtypes=[ctypes.c_int64]*3
        self.function.restype=ctypes.c_uint64
        directory=Path(journal_dir)
        directory.mkdir(parents=True,exist_ok=False)
        self.requests=(directory/'REQUESTS.bin').open('xb',buffering=0)
        self.returns=(directory/'RETURNS.bin').open('xb',buffering=0)
        self.attempted=self.returned=self.journaled=0
        self.closed=False

    def __call__(self,*words):
        if self.closed: raise RuntimeError('gate journal is closed')
        if len(words)!=3 or any(type(q) is not int or not -(1 << 63)<=q<(1 << 63) for q in words):
            raise ValueError('exact signed i64 ABI inputs required')
        if self.requests.write(REQUEST.pack(*words))!=REQUEST.size:
            raise OSError('partial gate request')
        self.attempted+=1
        result=int(self.function(*words))
        self.returned+=1
        if self.returns.write(RETURN.pack(result))!=RETURN.size:
            raise OSError('partial gate return')
        self.journaled+=1
        return result

    def close(self):
        if not self.closed:
            self.requests.close()
            self.returns.close()
            self.closed=True
        return dict(attempted=self.attempted,returned=self.returned,journaled=self.journaled,
            journal_scope='request before entry, return after entry; unbuffered writes, no per-call fsync')
