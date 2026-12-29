"""ctypes transport for actual HIA memory calls; no state update in Python."""
import ctypes
import hashlib
from pathlib import Path
import struct

SYMBOL = 'hmem_step_q12'
NATIVE_SHA256 = '9e81caf14af12cf3666e624ea54d3f936d8f065d1e88ba8cdc6ec18c032052aa'
REJECT = (1 << 64)-1
REQUEST = struct.Struct('<QQQq')
RETURN = struct.Struct('<Q')


class NativeMemory:
    def __init__(self, path, journal_dir=None):
        self.path = Path(path).resolve()
        self.sha256 = hashlib.sha256(self.path.read_bytes()).hexdigest()
        if self.sha256 != NATIVE_SHA256:
            raise ValueError('native artifact differs from the qualified target')
        self.library = ctypes.CDLL(str(self.path))
        self.function = getattr(self.library, SYMBOL)
        self.function.argtypes = [ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_int64]
        self.function.restype = ctypes.c_uint64
        self.attempted = self.returned = self.journaled = 0
        self.requests = self.returns = None
        self.closed = False
        if journal_dir is not None:
            directory = Path(journal_dir)
            directory.mkdir(parents=True, exist_ok=False)
            self.requests = (directory/'REQUESTS.bin').open('xb', buffering=0)
            self.returns = (directory/'RETURNS.bin').open('xb', buffering=0)

    def __call__(self, state, op, address, payload_q12):
        if self.closed:
            raise RuntimeError('native journal is closed')
        if any(type(value) is not int or not 0 <= value <= REJECT for value in (state,op,address)):
            raise ValueError('first three ABI words must be exact u64 integers')
        if type(payload_q12) is not int or not -(1 << 63) <= payload_q12 < (1 << 63):
            raise ValueError('payload ABI word must be an exact i64 integer')
        if self.requests is not None:
            if self.requests.write(REQUEST.pack(state,op,address,payload_q12)) != REQUEST.size:
                raise OSError('partial native request record')
        self.attempted += 1
        result = int(self.function(state,op,address,payload_q12))
        self.returned += 1
        if self.returns is not None:
            if self.returns.write(RETURN.pack(result)) != RETURN.size:
                raise OSError('partial native return record')
            self.journaled += 1
        return result

    def step(self, state, op, address, payload_q12):
        result = self(state,op,address,payload_q12)
        if result == REJECT:
            raise ValueError('native memory rejected state or operation arguments')
        return result

    def close(self):
        if not self.closed:
            for stream in (self.requests,self.returns):
                if stream is not None:
                    stream.close()
            self.closed = True
        return dict(attempted=self.attempted,returned=self.returned,journaled=self.journaled,
                    journal_scope='requests written before entry; returns after entry; unbuffered OS writes, no per-call fsync')
